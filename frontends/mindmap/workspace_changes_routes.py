"""Mixin de WorkspaceRoutes: workspace_changes_routes."""

from typing import Any
from mindmap.workspace_core import WorkspaceError


class ChangesMixin:
    def workspace_changes(self, ident: str | None = None) -> dict[str, Any]:
        """Cambios que sldb ya reporta, solo lectura: stale, data_mutation y anclas no intactas.

        graph_ui no guarda línea base ni calcula hashes propios: proyecta lo que dice
        sldb. El stale, la data_mutation y las aristas entrantes de cada stale salen de
        ``store_changes`` (``sldb.api``), de solo lectura: no refresca ni absorbe la
        edición ni depende del orden de llamadas respecto de abrir el store; los anclas,
        de ``anchor_status`` sobre la fuente leída tras las guardias
        (``_all_anchor_reports``), nunca de ``check_anchors``. Cada tarjeta lleva
        sus dependientes a 1-2 saltos del mismo índice de aristas, más las aristas
        entrantes recuperadas de los shards para un stale cuyo shard falta (el índice
        compuesto las descarta como colgantes mientras su documento no tiene nodo).
        Este endpoint no se sirve desde ``/node``: ``store_changes`` recorre el store
        entero, así que abrirlo en cada inspección abriría documentos ajenos a la petición.
        Con `ident`, solo las tarjetas de ese documento (y las de anclas que lo
        cubren, vía ``anchors_covering``) para la sección Integrity.
        """
        if not self.store_path or not self.store_path.exists():
            raise WorkspaceError('El store no está disponible.', 503)
        source_errors: list[dict[str, Any]] = []
        mutation_details, stale_from_changes, incoming_edges = self._changes_store_report(source_errors)
        idx, idx_error = self._load_index()
        edges = self._changes_edges(idx, incoming_edges)
        stale = stale_from_changes if stale_from_changes is not None else (
            list(getattr(idx, 'stale', []) or []) if idx is not None else [])
        state = self._relations_state(idx, idx_error)
        changes = self._changes_cards(stale, mutation_details, state, edges, source_errors)
        if ident:
            changes = self._changes_filter_ident(changes, ident)
        changes.sort(key=lambda c: (c['document'], c['source']))
        return {
            'ok': True, 'changes': changes, 'count': len(changes),
            'stale': stale, 'source_errors': source_errors, 'error': None,
        }

    def _changes_store_report(self, source_errors):
        mutation_details: list[tuple[str, dict[str, Any]]] = []
        stale_from_changes: list[str] | None = None
        incoming_edges: dict[str, Any] = {}
        try:
            from sldb.api import store_changes

            report = store_changes(self.store_path, project_root=self.repo_root, pythonpath=self._pythonpath())
            stale_from_changes = list(report.get('stale') or [])
            incoming_edges = report.get('incoming_edges') or {}
            for mutation in report.get('data_mutation') or []:
                mutation_details.append((mutation.get('export_id', ''), mutation))
        except Exception as exc:  # noqa: BLE001  (la fuente se nombra, no se oculta ni se inventa)
            source_errors.append({'source': 'store_changes', 'error': str(exc)})
        return mutation_details, stale_from_changes, incoming_edges

    def _changes_edges(self, idx, incoming_edges):
        edges: list[dict[str, Any]] = []
        if idx is not None:
            try:
                edges = self._document_edges(idx)
            except Exception:
                edges = []
        # Las entrantes de un stale sin shard no están en el índice compuesto; se suman
        # normalizadas al mismo formato documento-a-documento para que _dependents_of
        # las recorra igual (p. ej. el dependiente directo de un stale con shard borrado).
        _prefix = 'sldb://document/'
        _seen_edges = {(e.get('source'), e.get('target'), e.get('type')) for e in edges}
        for sid, incoming in incoming_edges.items():
            for edge in incoming or []:
                source = str(edge.get('source') or '')
                target = str(edge.get('target') or f'{_prefix}{sid}')
                if not (source.startswith(_prefix) and target.startswith(_prefix)):
                    continue
                normalized = (source[len(_prefix):], target[len(_prefix):], str(edge.get('relation') or ''))
                if normalized in _seen_edges:
                    continue
                _seen_edges.add(normalized)
                edges.append({'source': normalized[0], 'target': normalized[1], 'type': normalized[2]})
        return edges

    def _changes_cards(self, stale, mutation_details, state, edges, source_errors):
        changes: list[dict[str, Any]] = []
        for sid in stale:
            changes.append({
                'document': sid, 'source': 'stale',
                'detail': {'stale': sid, 'estado': state['estado'], 'error': state['error']},
                'dependents': self._dependents_of(sid, edges),
            })
        for subject, detail in mutation_details:
            changes.append({
                'document': subject, 'source': 'data_mutation', 'detail': detail,
                'dependents': self._dependents_of(subject, edges),
            })
        changes.extend(self._changes_anchor_cards(edges, source_errors))
        return changes

    def _changes_anchor_cards(self, edges, source_errors):
        changes: list[dict[str, Any]] = []
        try:
            entries = [e for e in self._indexed() if e['model'] == 'CodeAnchorDoc']
            for anchor in self._all_anchor_reports(entries):
                if anchor.get('state') == 'intact':
                    continue
                doc_id = f"CodeAnchorDoc:{anchor['document']}"
                changes.append({
                    'document': doc_id, 'source': 'anchor', 'detail': anchor,
                    'dependents': self._dependents_of(doc_id, edges),
                })
        except Exception as exc:  # noqa: BLE001
            source_errors.append({'source': 'anchor', 'error': str(exc)})
        return changes

    def _changes_filter_ident(self, changes, ident):
        covering: set[str] = set()
        try:
            from sldb.api.anchors import anchors_covering

            covering = {item['doc'] for item in anchors_covering(self.store_path, ident)}
        except Exception:
            covering = set()
        return [c for c in changes if c['document'] == ident or c['document'] in covering]

    def _anchor_report(self, name: str, ref: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Estado de un ancla ya leído con guardias, vía ``anchor_status`` de sldb.

        La fuente se lee aquí, solo tras comprobar repo y gitignore, y se pasa ya
        leída: ``anchor_status`` no abre nada. Fuente protegida = ``unavailable``
        sin abrirla. Una ref mal formada la resuelve ``anchor_status`` como
        ``invalid`` sin leer ninguna fuente.
        """
        from sldb.api.anchors import anchor_status

        def unavailable(detail: str) -> dict[str, Any]:
            return {'document': name, 'ref': ref, 'state': 'unavailable', 'level': 'error',
                    'changed': [], 'to': None, 'candidates': [], 'detail': detail}

        parsed = self._anchor_ref_parts(ref)
        if parsed is None:
            return anchor_status(payload, '', name).as_dict()
        if self.repo_root is None:
            return unavailable('sin raíz del repositorio')
        full = (self.repo_root / parsed[0]).resolve()
        if not full.is_relative_to(self.repo_root.resolve()):
            return unavailable('fuente fuera del repo')
        ignored, reason = self._is_gitignored(full)
        if ignored:
            return unavailable(reason or 'fuente ignorada por git')
        try:
            return anchor_status(payload, full.read_bytes(), name).as_dict()
        except Exception as exc:
            return unavailable(str(exc))
