"""SLDB-backed editor writes. Thin batch logic over the shared SldbAdapter.

All store operations, validation and index updates live in ``sldb_adapter``;
this module only orchestrates a batch: prevalidates everything, rejects stale
concurrent edits and writes in create→update→delete order.

ESTE MÓDULO ES EL MOTOR LOCAL. En modo remote (GRAPH_UI_BACKEND=remote) no se
importa: las escrituras van por HTTP a sldb serve (``serve.py``, ``_remote_save``)
y no debe quedar ningún camino que escriba semántica en el proceso local.
La ``view`` (positions/collapsed) sí es local en ambos modos: es presentación.
"""
from __future__ import annotations

import os
import re

from mindmap.sldb_adapter import AdapterError, SLDBStoreError, SldbAdapter
from mindmap.workspace_core import store_error_503

SaveError = AdapterError


class EditorStore:
    def __init__(self, store):
        if os.environ.get('GRAPH_UI_BACKEND') == 'remote':
            raise RuntimeError(
                'EditorStore es el motor LOCAL; en modo remote las escrituras de '
                'semántica van por HTTP a sldb serve (POST /save, /models/*). '
                'Úsalo solo con GRAPH_UI_BACKEND=local.')
        self.adapter = SldbAdapter(store)
        # Una KB recién creada (sin store declarado) se inicializa vacía:
        # la UI la muestra como 'Tu KB está vacía' y permite importar un mapa.
        self.adapter.init_store()
        self.view_path = self.adapter.view_path
        self.store = self.adapter.store
        self.root = self.adapter.root
        self.pythonpath = self.adapter.pythonpath

    def schema(self):
        return {'models': self.adapter.schema()}

    def documents(self):
        return self.adapter.documents()

    def view(self):
        return self.adapter.view()

    def graph(self):
        return self.adapter.graph()

    def document_ir(self, name):
        """Lectura con IR (secciones, field_path, spans) del store local.
        Mismo shape que ``GET /document`` de sldb serve (ver sldb_adapter)."""
        return self.adapter.document_ir(name)

    def notation_view(self, spec_ref):
        """Vista de notación de un SpecDoc, resuelta por sldb.api.notations (ver sldb_adapter)."""
        return self.adapter.notation_view(spec_ref)

    def save(self, request):
        """Prevalidate the entire batch; never acknowledge partial writes as success.

        A mid-write failure returns the refreshed graph so clients can retry only
        the outstanding changes. Optimistic comparisons reject stale documents.
        Deletions untrack documents, preserving their Markdown on disk.
        """
        adapter = self.adapter
        with adapter.lock:
            # Sesiones concurrentes: el proceso lleva cacheado el store desde el
            # arranque; una escritura de otro proceso (otra sesión, otro server)
            # NO se ve hasta que forzamos el re-sweep de hojas (sldb PLAN 15
            # capa 6, ``sldb.api.read_store`` — expuesto por el adaptador). Sin esto,
            # el compare contra ``expected`` compararía contra un payload viejo
            # y pisotearía el cambio ajeno (ver MIGRACION §2.6).
            # read_store no migra: un store des-preparado (o ya inexistente) con el servidor
            # arrancado lanza su SLDBStoreError antes de escribir nada, y aquí responde 503
            # con el codigo que da store_error_503 (store_no_preparado / store_no_encontrado).
            try:
                adapter.refresh_for_concurrent_sessions()
            except SLDBStoreError as exc:
                error = store_error_503(exc)
                if error is not None:
                    raise SaveError(str(error), error.status, estado=error.estado) from exc
                raise
            changes = request.get('changes', [])
            if not isinstance(changes, list) or len(changes) > 500:
                raise SaveError('Lista de cambios inválida.')
            view = request.get('view', {})
            if not isinstance(view, dict):
                raise SaveError('Vista inválida.')
            if request.get('viewRevision') != adapter.view()['revision']:
                raise SaveError('El mapa cambió en otra sesión. Recarga antes de guardar.', 409)
            existing = {d.name: d for d in adapter.documents()}
            prepared = self._prepare_changes(adapter, changes, existing)
            completed = self._write_prepared(adapter, prepared, view)
            return {'ok': True, 'saved': completed, **adapter.graph()}

    def _prepare_changes(self, adapter, changes, existing):
        seen, prepared = set(), []
        for change in changes:
            prepared.append(self._prepare_change(adapter, change, existing, seen))
        return prepared

    def _prepare_change(self, adapter, change, existing, seen):
        name, action = change.get('id'), change.get('action')
        if not isinstance(name, str) or name in seen:
            raise SaveError('Identificador duplicado o inválido.')
        seen.add(name)
        current = existing.get(name)
        self._check_change_identity(change, action, name, current)
        if action == 'delete':
            return (change, current, None)
        return (change, current, self._prepare_payload_path(adapter, change, action, name, current))

    def _check_change_identity(self, change, action, name, current):
        if action not in ('create', 'update', 'delete'):
            raise SaveError('Operación inválida.')
        if action == 'create':
            if current:
                raise SaveError(f'Ya existe el documento {name}.', 409)
            if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,159}', name):
                raise SaveError('El ID nuevo solo admite letras, números, guiones y guiones bajos.')
        elif not current or current.payload != change.get('expected'):
            raise SaveError(f'{name} cambió en SLDB. Recarga para evitar sobrescribirlo.', 409)

    def _prepare_payload_path(self, adapter, change, action, name, current):
        model_name = change.get('model')
        if current and model_name != current.model_name:
            raise SaveError('No se puede cambiar la clase de un documento existente.')
        payload = change.get('payload')
        if not isinstance(payload, dict):
            raise SaveError(f'Contenido inválido: {name}.')
        try:
            valid, details = adapter.validate_payload(model_name, payload)
            if not valid:
                raise ValueError(str(details))
        except (Exception, SystemExit) as exc:
            raise SaveError(f'{name}: {exc}', 422) from exc
        path = adapter.default_document_path(model_name, name)
        if action == 'create' and path.exists():
            raise SaveError(f'El archivo de {name} ya existe; elige otro ID.', 409)
        return path

    def _write_prepared(self, adapter, prepared, view):
        completed = []
        try:
            # ── semántica → store (create → update → delete; untrack al final) ──
            order = {'create': 0, 'update': 1, 'delete': 2}
            for change, current, path in sorted(prepared, key=lambda item: order[item[0]['action']]):
                name, action = change['id'], change['action']
                if action == 'create':
                    adapter.create_document(name, change['model'], change['payload'], path)
                elif action == 'update':
                    adapter.update_document(current, change['payload'])
                else:
                    adapter.delete_document(name)
                completed.append(name)
            # ── presentación → archivo local de vista (nunca al store) ──
            adapter.write_view(view)
        except (Exception, SystemExit) as exc:
            raise SaveError(f'No se completó el guardado: {exc}', 500, completed) from exc
        return completed