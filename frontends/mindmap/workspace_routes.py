"""Multi-projection workspace routes: document IR, neighborhood graph, and referenced code.

Strictly read-only: ninguna ruta GET reconstruye indices (load_edge_index, nunca document_edges ni rebuild_edges;
un store desactualizado responde store_no_preparado). Los listados (/nodes, /explorer) inician operacion con
sldb.api.read_store, que no migra: un store con layout no canonico responde 503 store_no_preparado con el texto de
sldb ('store not prepared: run `sldb stores update`'). Adheres to SLDB contracts, safe repo-bounded file inspection,
and zero top-level SLDB imports to support remote/headless modes without regressions.
"""

from dataclasses import dataclass
import hashlib
from http.server import BaseHTTPRequestHandler
import os
from pathlib import Path
import re
import subprocess
from typing import Any
from urllib.parse import parse_qs, urlparse


MAX_CODE_BYTES = 256 * 1024  # 256 KB max for source previews
TEXT_EXTENSIONS = {
    '.py': 'python',
    '.js': 'javascript',
    '.mjs': 'javascript',
    '.ts': 'typescript',
    '.html': 'html',
    '.css': 'css',
    '.json': 'json',
    '.yaml': 'yaml',
    '.yml': 'yaml',
    '.md': 'markdown',
    '.txt': 'text',
    '.sh': 'shell',
    '.bash': 'shell',
    '.toml': 'toml',
    '.sql': 'sql',
    '.xml': 'xml',
}


class WorkspaceError(Exception):
    def __init__(self, message: str, status: int = 400, estado: str | None = None):
        super().__init__(message)
        self.status = status
        self.estado = estado


# Estado de guardia de lectura de archivo -> estado HTTP (navegacion §3.3, WS13.1).
SOURCE_STATE_HTTP = {
    'no_existe': 404,
    'fuera_del_repo': 403,
    'protegido': 403,
    'binario': 415,
    'directorio': 415,
    'no_markdown': 415,
    'demasiado_grande': 413,
    'sin_repo_root': 503,
    'error_lectura': 500,
    'ambiguous': 409,
}
STORE_NO_PREPARADO = 'store_no_preparado'
MODELO_NO_CARGA = 'modelo_no_carga'
EXPLORER_DEFAULT_ROOTS = ('desk', 'docs')
EXPLORER_MAX_FILES = 5000
EXPLORER_MAX_CANDIDATES = 20000
EXPLORER_SKIP_PARTS = ('__pycache__', 'node_modules')
ANCLA_INEXISTENTE = 'ancla_inexistente'
_EXTERNAL_PREFIXES = ('http://', 'https://')
_COLON_PREFIX = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]*:')


@dataclass
class ResolvedNodeDoc:
    """Representación canónica unificada de un nodo resuelto en el store."""

    model_name: str
    name: str
    path: str = ''
    payload: dict[str, Any] | None = None
    semantic_tags: list[str] | None = None
    is_degraded: bool = False
    degraded_reason: str | None = None
    # Lectura única del documento autorizado (None si no se leyó ninguna fuente).
    data: bytes | None = None
    text: str | None = None
    replaced: bool = False
    template: str | None = None
    extract_error: str | None = None
    store_path: Any = None  # para doc_version (hash de campos del índice)

    def __post_init__(self):
        self.payload = self.payload or {}
        self.semantic_tags = self.semantic_tags or []


@dataclass(frozen=True)
class _RelationEdit:
    """Parámetros que viajan juntos al editar una relación (fuente, destino, acción)."""

    body: dict[str, Any]
    doc: Any
    canon: str
    t_model: str
    t_name: str
    t_canon: str
    bases: dict[str, list[str]]
    action: str
    revision: str


@dataclass(frozen=True)
class _FieldRelationState:
    """Estado local al aplicar una relación de campo sobre el payload."""

    payload: dict[str, Any]
    field: str
    current: Any
    aliases: set[str]
    present: bool


@dataclass(frozen=True)
class _LinkContext:
    """Parámetros que viajan juntos al clasificar un enlace del documento propio."""

    doc_rel: str
    own_id: str | None
    own_path: str
    own_text: str = ''


class WorkspaceRoutes:
    def __init__(self, store_path: Path | str | None, repo_root: Path | str | None = None, editor_store: Any = None):
        self.store_path = Path(store_path).resolve() if store_path else None
        self.repo_root = Path(repo_root).resolve() if repo_root else (self.store_path.parent if self.store_path else None)
        self.editor_store = editor_store
        # Lista de permitidos del explorador (H-02): configuracion confiable del operador, leida una vez.
        raw = os.environ.get('WORKSPACE_EXPLORER_ROOTS')
        if raw is None:
            self.explorer_entries = list(EXPLORER_DEFAULT_ROOTS)
        else:
            self.explorer_entries = [e.strip() for e in raw.split(',') if e.strip()]

    def dispatch(self, handler: BaseHTTPRequestHandler, method: str, body: dict[str, Any] | None = None) -> None:
        if method == 'POST':
            payload, status = self.handle_post(urlparse(handler.path).path, body or {})
            return handler.json_response(payload, status)
        if method != 'GET':
            return handler.json_response({'ok': False, 'error': f'Método {method} no permitido.'}, 405)

        route = urlparse(handler.path).path
        query = parse_qs(urlparse(handler.path).query)

        try:
            if route == '/api/workspace/node':
                ident = (query.get('id') or [None])[0]
                depth_str = (query.get('depth') or ['1'])[0]
                if not ident:
                    raise WorkspaceError('Parámetro id es obligatorio.', 400)
                try:
                    depth = int(depth_str)
                    if depth not in (1, 2):
                        raise ValueError()
                except ValueError:
                    raise WorkspaceError('depth debe ser 1 o 2.', 400)
                return handler.json_response(self.workspace_node(ident, depth))
            elif route == '/api/workspace/nodes':
                return handler.json_response(self.workspace_nodes())
            elif route == '/api/workspace/changes':
                ident = (query.get('id') or [None])[0]
                return handler.json_response(self.workspace_changes(ident))
            elif route == '/api/workspace/explorer':
                return handler.json_response(self.workspace_explorer())
            elif route == '/api/workspace/relation-options':
                ident = (query.get('id') or [None])[0]
                if not ident:
                    raise WorkspaceError('Parámetro id es obligatorio.', 400)
                return handler.json_response(self.workspace_relation_options(ident))
            elif route == '/api/workspace/source':
                ident = (query.get('id') or [''])[0]
                path_param = (query.get('path') or [''])[0]
                if bool(ident) == bool(path_param):
                    raise WorkspaceError('Se requiere exactamente uno de id o path.', 400, 'seleccion_invalida')
                return handler.json_response(self.workspace_source(ident, path_param))
            else:
                raise WorkspaceError(f'Ruta desconocida: {route}', 404)
        except WorkspaceError as exc:
            body = {'ok': False, 'error': str(exc)}
            if exc.estado:
                body['estado'] = exc.estado
            return handler.json_response(body, exc.status)
        except Exception as exc:
            return handler.json_response({'ok': False, 'error': str(exc)}, 500)

    # ------------------------------------------------------------------
    # Edición contextual (solo local): campos y relaciones con control de concurrencia.
    # Escritura únicamente con sldb.api.apply_batch (guard atomico por cambio bajo el
    # store_lock entre procesos); payload por sldb.api (índice + extract).
    # La revision del cliente es el hash de los bytes que expone /source (revision);
    # tambien se acepta el doc_version (content_hash) que expone /node. Contrastada
    # esa revision contra el documento recien leido, la guarda atomica del lote es
    # `expected_version` de apply_batch: el doc_version de ese mismo documento,
    # importado de sldb.api como el resto de nombres de esta region.
    # ------------------------------------------------------------------

    def handle_post(self, route: str, body: dict[str, Any]) -> tuple[dict[str, Any], int]:
        if route not in ('/api/workspace/field', '/api/workspace/relation', '/api/workspace/selection', '/api/workspace/mark'):
            return {'ok': False, 'error': f'Método POST no permitido en {route}.'}, 405
        if not isinstance(body, dict):
            return {'ok': False, 'error': 'Solicitud inválida.'}, 400
        try:
            if route == '/api/workspace/field':
                return self.workspace_edit_field(body)
            if route == '/api/workspace/selection':
                return self.workspace_resolve_selection(body)
            if route == '/api/workspace/mark':
                return self.workspace_mark_selection(body)
            return self.workspace_edit_relation(body)
        except WorkspaceError as exc:
            payload: dict[str, Any] = {'ok': False, 'error': str(exc)}
            if exc.estado:
                payload['estado'] = exc.estado
            return payload, exc.status
        except Exception as exc:  # noqa: BLE001
            return {'ok': False, 'error': str(exc)}, 500

    def _require_store(self) -> Path:
        if not self.store_path or not self.store_path.exists() or not self.editor_store:
            raise WorkspaceError('El store no está disponible.', 503)
        return self.store_path

    def _indexed_row(self, model_name: str, name: str) -> dict[str, Any] | None:
        """Fila indexada (source_hash + payload) por la API pública; no abre el Markdown."""
        from sldb.api import StoreLocation
        return StoreLocation.at(self.store_path).indexed_payload(model_name, name)

    def _model_type(self, model_name: str, cache: dict[str, Any] | None = None) -> Any:
        from sldb.api import load_registered_model
        cache = cache if cache is not None else {}
        if model_name not in cache:
            cache[model_name] = load_registered_model(self.store_path, model_name, self._pythonpath()).model_type
        return cache[model_name]

    def _family_bases(self) -> dict[str, list[str]]:
        from sldb.api import indexed_model_bases
        try:
            return dict(indexed_model_bases(self.store_path) or {})
        except Exception:
            return {}

    @staticmethod
    def _model_allowed(allowed: list[str], actual_model: str, bases: dict[str, list[str]]) -> bool:
        if not allowed:
            return True
        return actual_model in allowed or any(b in allowed for b in bases.get(actual_model, []))

    def _resolve_entry(self, ident: str) -> dict[str, str]:
        if not ident or '..' in ident or ident.startswith(('/', '\\')):
            raise WorkspaceError('Identificador inválido o con intento de escape.', 400)
        try:
            entries = self._indexed()
        except Exception as exc:
            raise WorkspaceError(f'Error al cargar documentos del store: {exc}', 500) from exc
        entry = self._match_indexed(ident, entries)
        if entry is None:
            raise WorkspaceError(f'Documento no encontrado: {ident}', 404)
        return entry

    def _resolve_target(self, target: str) -> tuple[str, str]:
        """(modelo real, nombre) del target rastreado; un target no rastreado es 422."""
        if not isinstance(target, str) or not target.strip():
            raise WorkspaceError('target es obligatorio.', 400)
        try:
            entry = self._resolve_entry(target.strip())
        except WorkspaceError as exc:
            if exc.status == 404:
                raise WorkspaceError(f'Relación no válida: el destino {target!r} no está rastreado.', 422) from exc
            raise
        return entry['model'], entry['name']

    def _current_of(self, model_name: str, name: str) -> tuple[str, dict[str, Any]]:
        row = self._indexed_row(model_name, name)
        if row is None:
            raise WorkspaceError(f'Documento no encontrado: {model_name}:{name}', 404)
        return str(row.get('source_hash') or ''), dict(row.get('payload') or {})

    def _doc_version_of(self, doc: Any) -> str | None:
        from sldb.api import doc_version
        try:
            return doc_version(doc) or None
        except Exception:
            return None

    def _stale_conflict(self, doc: Any, revision: str) -> tuple[dict[str, Any], int] | None:
        """409 si la revision del cliente no es la del documento recien leido.

        La revision valida es el hash de los bytes leidos (el de /source) o el
        doc_version del documento (el content_hash de /node): si el cliente
        vio el documento tal cual esta ahora, una de las dos coincide."""
        if doc.data is not None:
            file_revision = hashlib.sha256(doc.data).hexdigest()
            if file_revision == revision:
                return None
            if self._doc_version_of(doc) == revision:
                return None
            return self._conflict_body(doc.model_name, doc.name, revision, file_revision), 409
        cur_revision, _payload = self._current_of(doc.model_name, doc.name)
        if cur_revision and cur_revision != revision:
            return self._conflict_body(doc.model_name, doc.name, revision, cur_revision), 409
        return None

    def _guarded_change(self, doc: Any, payload: dict[str, Any], original: dict[str, Any]) -> dict[str, Any]:
        """Cambio update de un documento con la guarda atomica de apply_batch.

        El id va con scope `Model/name`: un nombre pelado es ambiguo entre homonimos
        (un PillDoc con el mismo id resolveria la guarda contra el documento
        equivocado) y apply_batch lo rechaza. La guarda es `expected_version`
        (el doc_version del documento cuyo payload muto el llamador, ya
        contrastado contra la revision del cliente); solo si sldb no puede
        dar la version se cae al payload vigente como guarda."""
        change: dict[str, Any] = {'id': f'{doc.model_name}/{doc.name}', 'action': 'update', 'payload': payload}
        version = self._doc_version_of(doc)
        if version:
            change['expected_version'] = version
        else:
            change['expected'] = original
        return change

    def _conflict_body(self, model_name: str, name: str, expected: Any, actual: Any) -> dict[str, Any]:
        # El payload vigente se relee del documento ya autorizado (payload completo,
        # no el proyectado del indice) y la revision es el hash de sus bytes.
        revision, payload = None, None
        try:
            doc = self._resolve_document(f'{model_name}:{name}', markdown_only=False)
            if doc.data is not None:
                revision = hashlib.sha256(doc.data).hexdigest()
            payload = dict(doc.payload or {})
        except Exception:
            pass
        if revision is None:
            try:
                revision, payload = self._current_of(model_name, name)
            except WorkspaceError:
                revision, payload = str(actual or ''), {}
        return {
            'ok': False, 'estado': 'revision_obsoleta',
            'error': 'El documento cambió desde que se leyó; no se escribió nada.',
            # `actual` es la revision vigente en el protocolo del cliente (la de
            # `current`), aunque la guarda que salto sea el doc_version interno.
            'expected': expected, 'actual': revision,
            'current': {'revision': revision, 'payload': payload},
        }

    def _apply_changes(self, changes: list[dict[str, Any]]) -> Any:
        """apply_batch bajo adapter.lock y tras refresh_for_concurrent_sessions, como el guardado."""
        from sldb.api import SLDBStoreError, apply_batch
        adapter = getattr(self.editor_store, 'adapter', None) if self.editor_store else None
        lock = getattr(adapter, 'lock', None) if adapter is not None else None
        import contextlib
        ctx = lock if lock is not None else contextlib.nullcontext()
        with ctx:
            if adapter is not None:
                try:
                    adapter.refresh_for_concurrent_sessions()
                except SLDBStoreError as exc:
                    if 'store not prepared' in str(exc):
                        raise WorkspaceError(str(exc), 503, STORE_NO_PREPARADO) from exc
                    raise
            return apply_batch(self.store_path, changes, pythonpath=self._pythonpath())

    def _success_body(self, model_name: str, name: str) -> dict[str, Any]:
        # `revision` vuelve en el protocolo del cliente (hash de los bytes, el
        # de /source): primero los bytes recien leidos, despues el indice.
        revision = ''
        content_hash = None
        try:
            from sldb.api import doc_version
            doc = self._resolve_document(f'{model_name}:{name}', markdown_only=False)
            if doc.data is not None:
                revision = hashlib.sha256(doc.data).hexdigest()
            content_hash = doc_version(doc)
        except Exception:
            pass
        if not revision:
            row = self._indexed_row(model_name, name)
            if row is not None:
                revision = str(row.get('source_hash') or '')
        return {'ok': True, 'revision': revision, 'content_hash': content_hash}

    def _run_batch(self, changes: list[dict[str, Any]], model_name: str, name: str, expected: Any) -> tuple[dict[str, Any], int]:
        from sldb.api import ConflictError, SLDBValidationError
        try:
            self._apply_changes(changes)
        except ConflictError as exc:
            # La guarda atomica (expected_version) salto entre la lectura y el
            # lote: `expected` es la revision del cliente y el cuerpo relee la vigente.
            return self._conflict_body(model_name, name, expected, exc.actual), 409
        except SLDBValidationError as exc:
            raise WorkspaceError(str(exc), 422) from exc
        return self._success_body(model_name, name), 200

    def workspace_edit_field(self, body: dict[str, Any]) -> tuple[dict[str, Any], int]:
        self._require_store()
        ident, field_path = body.get('id'), body.get('field_path')
        op, revision = body.get('op') or 'set', body.get('revision')
        if not isinstance(ident, str) or not ident:
            raise WorkspaceError('id es obligatorio.', 400)
        if not isinstance(field_path, str) or not field_path.strip():
            raise WorkspaceError('field_path es obligatorio.', 400)
        if op not in ('set', 'remove'):
            raise WorkspaceError('op debe ser set o remove.', 400)
        if not isinstance(revision, str) or not revision:
            raise WorkspaceError('revision es obligatoria.', 400)
        entry = self._resolve_entry(ident)
        doc = self._resolve_document(f"{entry['model']}:{entry['name']}", markdown_only=False)
        if doc.extract_error is not None:
            raise WorkspaceError(f'Documento degradado: {doc.extract_error}', 422)
        import copy
        from sldb.api import deep_delete, deep_set
        # Control de concurrencia: la revision del cliente se contrasta contra
        # el documento recien leido (409 sin escribir si cambio) y la guarda
        # atomica del lote es su doc_version (`expected_version`), revisada por
        # apply_batch bajo el store_lock entre procesos.
        stale = self._stale_conflict(doc, revision)
        if stale is not None:
            return stale
        original = copy.deepcopy(doc.payload or {})
        payload = copy.deepcopy(doc.payload or {})
        try:
            if op == 'set':
                deep_set(payload, field_path, body.get('value'), create=True)
            else:
                deep_delete(payload, field_path)
        except Exception as exc:
            raise WorkspaceError(str(exc), 422) from exc
        change = self._guarded_change(doc, payload, original)
        return self._run_batch([change], doc.model_name, doc.name, revision)

    def _prose_link_target(self, text: str | None, canon: str, name: str, requested: str) -> bool:
        if not text:
            return False
        for inner in re.findall(r'\[\[([^\]]+)\]\]', text):
            base = inner.split('#', 1)[0].split('|', 1)[0].strip()
            if base.startswith('local:'):
                base = base[len('local:'):]
            stem = base.rsplit('/', 1)[-1]
            if stem.endswith('.md'):
                stem = stem[:-3]
            if base in (requested, canon, name) or stem == name:
                return True
        return False

    def _relation_ref_fields(self, model_type: Any) -> tuple[list[str], dict[str, list[str]], dict[str, list[str]]]:
        references = list(getattr(model_type, '__references__', []) or [])
        containment = {str(k): list(v or []) for k, v in dict(getattr(model_type, '__containment__', {}) or {}).items()}
        ref_models = {str(k): list(v or []) for k, v in dict(getattr(model_type, '__reference_models__', {}) or {}).items()}
        return references, containment, ref_models

    def workspace_edit_relation(self, body: dict[str, Any]) -> tuple[dict[str, Any], int]:
        self._require_store()
        ident, action, kind = body.get('id'), body.get('action'), body.get('kind')
        target = body.get('target')
        revision = body.get('revision')
        if not isinstance(ident, str) or not ident:
            raise WorkspaceError('id es obligatorio.', 400)
        if action not in ('add', 'remove'):
            raise WorkspaceError('action debe ser add o remove.', 400)
        if kind not in ('field', 'relation_doc'):
            raise WorkspaceError('kind debe ser field o relation_doc.', 400)
        if not isinstance(revision, str) or not revision:
            raise WorkspaceError('revision es obligatoria.', 400)
        entry = self._resolve_entry(ident)
        doc = self._resolve_document(f"{entry['model']}:{entry['name']}", markdown_only=False)
        if doc.extract_error is not None:
            raise WorkspaceError(f'Documento degradado: {doc.extract_error}', 422)
        canon = f'{doc.model_name}:{doc.name}'
        t_model, t_name = self._resolve_target(target)
        t_canon = f'{t_model}:{t_name}'
        bases = self._family_bases()
        edit = _RelationEdit(body, doc, canon, t_model, t_name, t_canon, bases, action, revision)
        if kind == 'field':
            return self._edit_field_relation(edit)
        return self._edit_relation_doc_relation(edit)

    def _edit_field_relation(self, edit):
        body, doc = edit.body, edit.doc
        t_name, t_canon, action, revision = edit.t_name, edit.t_canon, edit.action, edit.revision
        field = body.get('field') or body.get('field_path')
        if not isinstance(field, str) or not field.strip():
            raise WorkspaceError('field es obligatorio para kind=field.', 400)
        import copy
        stale = self._stale_conflict(doc, revision)
        if stale is not None:
            return stale
        original = copy.deepcopy(doc.payload or {})
        payload = copy.deepcopy(doc.payload or {})
        current = payload.get(field)
        aliases = {t_canon, t_name, str(body.get('target') or '')}
        present = isinstance(current, list) and any(v in aliases for v in current)
        # Una arista que solo viene de la prosa no se quita desde el panel: se edita el texto.
        if action == 'remove' and not present and self._prose_link_target(doc.text, t_canon, t_name, str(body.get('target') or '')):
            raise WorkspaceError('Esa relación viene de un enlace en la prosa ([[...]]): edita el texto.', 422)
        self._check_field_relation_allowed(edit, field)
        state = _FieldRelationState(payload, field, current, aliases, present)
        self._apply_field_relation(edit, state)
        change = self._guarded_change(doc, payload, original)
        return self._run_batch([change], doc.model_name, doc.name, revision)

    def _check_field_relation_allowed(self, edit, field):
        doc, t_model, t_canon, bases = edit.doc, edit.t_model, edit.t_canon, edit.bases
        try:
            model_type = self._model_type(doc.model_name)
        except Exception as exc:
            raise WorkspaceError(str(exc), 422) from exc
        references, containment, ref_models = self._relation_ref_fields(model_type)
        if field not in references and field not in containment and field not in ref_models:
            raise WorkspaceError(f'Relación no válida: {field!r} no es un campo de referencia de {doc.model_name}.', 422)
        allowed = ref_models.get(field) or containment.get(field) or []
        if allowed and not self._model_allowed(allowed, t_model, bases):
            raise WorkspaceError(f'Relación no válida: {t_canon} no está permitido en {field} de {doc.model_name} (permitidos: {allowed}).', 422)

    def _apply_field_relation(self, edit, state):
        payload, field, current = state.payload, state.field, state.current
        action, aliases, t_canon, present = edit.action, state.aliases, edit.t_canon, state.present
        if isinstance(current, list):
            if action == 'add':
                if not present:
                    current.append(t_canon)
            else:
                payload[field] = [v for v in current if v not in aliases]
        elif isinstance(current, str):
            if action == 'add':
                payload[field] = t_canon
            else:
                self._remove_simple_field_relation(payload, field, current, aliases)
        else:
            # Campo de referencia ausente/Ninguno: solo una lista admite el alta.
            if action == 'add':
                payload[field] = [t_canon]
            else:
                raise WorkspaceError('Esa relación no está en este documento.', 422)

    def _remove_simple_field_relation(self, payload, field, current, aliases):
        if current in aliases:
            payload[field] = ''
        elif current:
            raise WorkspaceError('Esa relación no está en este documento.', 422)

    def _payloads_of_model(self, model_name: str) -> list[dict[str, Any]]:
        """Payloads completos de un modelo, leidos uno a uno tras las guardias.

        El payload indexado de RelationDoc/RelationTypeDoc viene vacio (su proyeccion
        no incluye esos campos), asi que sus campos se leen del documento autorizado,
        nunca de un archivo sin pasar las guardias. Los no autorizados se omiten."""
        out = []
        models: dict[str, Any] = {}
        for entry in self._indexed():
            if entry['model'] != model_name:
                continue
            try:
                _, _rel, data = self._read_authorized(entry['path'], markdown_only=False)
                text, _ = self._decode(data)
                payload, _tpl = self._extract_payload(model_name, text, models)
            except Exception:
                continue
            out.append({'name': entry['name'], 'model': entry['model'], 'path': entry['path'], 'payload': dict(payload or {})})
        return out

    def _relation_types(self) -> list[dict[str, Any]]:
        return [r['payload'] for r in self._payloads_of_model('RelationTypeDoc')]

    def _relation_docs(self) -> list[dict[str, Any]]:
        return self._payloads_of_model('RelationDoc')

    def _edit_relation_doc_relation(self, edit):
        body, doc = edit.body, edit.doc
        action, revision = edit.action, edit.revision
        relation_type = body.get('relation_type') or body.get('field')
        if not isinstance(relation_type, str) or not relation_type.strip():
            raise WorkspaceError('relation_type es obligatorio para kind=relation_doc.', 400)
        # La revision es la del documento fuente: si cambio, 409 antes de tocar nada.
        # El alta/baja de un RelationDoc no lleva la guarda del fuente (apply_batch
        # guarda el documento de cada cambio: un create no chequea version y un
        # untrack guardaria el RelationDoc, no el fuente), asi que esta
        # contrastacion previa es su control de concurrencia.
        stale = self._stale_conflict(doc, revision)
        if stale is not None:
            return stale
        rtype = self._check_relation_doc_type(edit, relation_type)
        existing = self._relation_docs()
        matching = self._matching_relation_docs(edit, existing, relation_type)
        if action == 'remove':
            return self._remove_relation_doc(edit, matching)
        if matching:
            body_ok = self._success_body(doc.model_name, doc.name)
            body_ok['relation_doc'] = matching[0]['name']
            return body_ok, 200
        self._check_relation_cardinality(edit, rtype, relation_type, existing)
        return self._create_relation_doc(edit, relation_type, existing)

    def _check_relation_doc_type(self, edit, relation_type):
        doc, canon, t_model, t_canon, bases = edit.doc, edit.canon, edit.t_model, edit.t_canon, edit.bases
        types = {str(t.get('name') or ''): t for t in self._relation_types()}
        rtype = types.get(relation_type)
        if rtype is None:
            raise WorkspaceError(f'Relación no válida: no hay RelationTypeDoc {relation_type!r}.', 422)
        source_types = list(rtype.get('source_types') or [])
        target_types = list(rtype.get('target_types') or [])
        if not self._model_allowed(source_types, doc.model_name, bases):
            raise WorkspaceError(f'Relación no válida: {canon} no es un origen de {relation_type!r} (origenes: {source_types}).', 422)
        if not self._model_allowed(target_types, t_model, bases):
            raise WorkspaceError(f'Relación no válida: {t_canon} no es un destino de {relation_type!r} (destinos: {target_types}).', 422)
        return rtype

    def _matching_relation_docs(self, edit, existing, relation_type):
        canon, doc, t_canon, t_name = edit.canon, edit.doc, edit.t_canon, edit.t_name
        def _same(row):
            p = row['payload']
            return (str(p.get('relation_type') or '') == relation_type and str(p.get('source_id') or '') in (canon, doc.name)
                    and str(p.get('target_id') or '') in (t_canon, t_name))
        return [r for r in existing if _same(r)]

    def _remove_relation_doc(self, edit, matching):
        body, doc, t_canon, t_name, revision = edit.body, edit.doc, edit.t_canon, edit.t_name, edit.revision
        if not matching:
            if self._prose_link_target(doc.text, t_canon, t_name, str(body.get('target') or '')):
                raise WorkspaceError('Esa relación viene de un enlace en la prosa ([[...]]): edita el texto.', 422)
            raise WorkspaceError('Esa relación no está en este documento.', 422)
        change = {'id': f"RelationDoc/{matching[0]['name']}", 'action': 'untrack'}
        status_body, status = self._run_batch([change], doc.model_name, doc.name, revision)
        if status == 200:
            status_body['relation_doc'] = matching[0]['name']
        return status_body, status

    def _check_relation_cardinality(self, edit, rtype, relation_type, existing):
        canon, t_canon = edit.canon, edit.t_canon
        cardinality = str(rtype.get('cardinality') or 'many_to_many')
        same_type = [r for r in existing if str(r['payload'].get('relation_type') or '') == relation_type]
        def _uses(row, key, value):
            return str(row['payload'].get(key) or '') in (value, value.rsplit(':', 1)[-1])
        if cardinality == 'one_to_one' and (any(_uses(r, 'source_id', canon) for r in same_type) or any(_uses(r, 'target_id', t_canon) for r in same_type)):
            raise WorkspaceError(f'Relación no válida: {relation_type!r} es one_to_one y ya está en uso.', 422)
        if cardinality == 'one_to_many' and any(_uses(r, 'target_id', t_canon) for r in same_type):
            raise WorkspaceError(f'Relación no válida: {relation_type!r} es one_to_many y el destino ya tiene un origen.', 422)
        if cardinality == 'many_to_one' and any(_uses(r, 'source_id', canon) for r in same_type):
            raise WorkspaceError(f'Relación no válida: {relation_type!r} es many_to_one y el origen ya tiene un destino.', 422)

    def _create_relation_doc(self, edit, relation_type, existing):
        doc, canon, t_canon, t_name, revision = edit.doc, edit.canon, edit.t_canon, edit.t_name, edit.revision
        slug = re.sub(r'[^A-Za-z0-9_-]+', '-', f'{relation_type}-{doc.name}-{t_name}').strip('-') or 'relation'
        taken = {str(r.get('name') or '') for r in existing}
        rel_name, n = slug, 2
        while rel_name in taken:
            rel_name, n = f'{slug}-{n}', n + 1
        payload = {
            'title': f'{relation_type}: {canon} -> {t_canon}',
            'source_id': canon, 'target_id': t_canon, 'relation_type': relation_type,
            'condition': '', 'notes': '', 'attributes': {},
        }
        change = {'id': rel_name, 'action': 'create', 'model': 'RelationDoc', 'payload': payload}
        status_body, status = self._run_batch([change], doc.model_name, doc.name, revision)
        if status == 200:
            status_body['relation_doc'] = rel_name
        return status_body, status

    def workspace_relation_options(self, ident: str) -> dict[str, Any]:
        """Relaciones validas para un documento, sin abrir ningun Markdown (solo indices)."""
        self._require_store()
        entry = self._resolve_entry(ident)
        canon = f"{entry['model']}:{entry['name']}"
        try:
            model_type = self._model_type(entry['model'])
        except Exception as exc:
            raise WorkspaceError(str(exc), 422) from exc
        bases = self._family_bases()
        entries = self._indexed()
        def _targets(allowed):
            return [f"{e['model']}:{e['name']}" for e in entries if self._model_allowed(allowed, e['model'], bases)]
        references, containment, ref_models = self._relation_ref_fields(model_type)
        field_options = []
        for field in sorted(set(references) | set(containment) | set(ref_models)):
            allowed = ref_models.get(field) or containment.get(field) or []
            field_options.append({'kind': 'field', 'field': field, 'allowed_models': allowed, 'targets': _targets(allowed)})
        relation_options = []
        for rtype in self._relation_types():
            if not self._model_allowed(list(rtype.get('source_types') or []), entry['model'], bases):
                continue
            relation_options.append({
                'kind': 'relation_doc', 'relation_type': str(rtype.get('name') or ''),
                'cardinality': str(rtype.get('cardinality') or ''),
                'source_types': list(rtype.get('source_types') or []),
                'target_types': list(rtype.get('target_types') or []),
                'targets': _targets(list(rtype.get('target_types') or [])),
            })
        revision, _payload = self._current_of(entry['model'], entry['name'])
        return {
            'ok': True, 'id': canon, 'revision': revision,
            'options': [*field_options, *relation_options],
            'fields': field_options, 'relation_types': relation_options,
        }

    # ------------------------------------------------------------------
    # Marcar sobre lo que se ve: una selección (archivo y rango) se traduce al
    # nodo del AST que la contiene y la marca vive ahí (sldb.api.resolve_selection
    # / record_anchor_from_selection de sldb main 353beba31; la decisión es
    # docs/decisiones/2026-11-codigo-en-el-workspace.md). graph_ui no resuelve
    # AST ni calcula huellas ni inventa un formato de anclaje: solo pide la
    # operación pública a sldb y escribe el CodeAnchorDoc con write_anchor.
    # Ningún archivo se pasa a sldb antes de leerlo tras las guardias del
    # workspace (_read_authorized): un protegido o fuera del repo se rechaza con
    # el estado de la guardia, sin abrirlo. Regrabar tras editar el fragmento es
    # marcar de nuevo con el mismo anchor_path: write_anchor refresca las
    # huellas y la cita sobre el nodo nuevo y conserva la historia.
    # ------------------------------------------------------------------

    def _selection_source(self, body: dict[str, Any]) -> tuple[str, str, bytes, dict[str, Any]]:
        """(ruta rel, ruta rel, bytes, selección) tras validar y pasar las guardias.

        La lectura autorizada es la que abre el archivo por primera vez; sldb
        vuelve a leerlo solo si las guardias ya pasaron."""
        self._require_store()
        path = body.get('path') or body.get('source')
        selection = body.get('selection')
        if not isinstance(path, str) or not path.strip():
            raise WorkspaceError('path es obligatorio.', 400)
        if not isinstance(selection, dict) or not selection:
            raise WorkspaceError('selection es obligatoria (start_offset/end_offset o líneas).', 400)
        _resolved, rel, data = self._read_authorized(path, markdown_only=False)
        return rel, rel, data, selection

    def workspace_resolve_selection(self, body: dict[str, Any]) -> tuple[dict[str, Any], int]:
        """POST /api/workspace/selection {path, selection}: el nodo que contiene el tramo.

        Código y texto (Markdown) resuelven igual: ref del nodo, kind, cadena de
        contenedores, cita exacta y anotación W3C, tal como los da sldb."""
        _rel, rel, _data, selection = self._selection_source(body)
        from sldb.api import resolve_selection
        try:
            resolved = resolve_selection(self.repo_root, rel, selection)
        except (ValueError, FileNotFoundError) as exc:
            raise WorkspaceError(str(exc), 400) from exc
        return {'ok': True, **resolved}, 200

    def _anchor_target(self, rel: str, body: dict[str, Any], name: str) -> Path:
        """Ruta del CodeAnchorDoc a escribir dentro del repo (nunca fuera ni protegida)."""
        raw = body.get('anchor_path')
        if not raw:
            # Sin ruta explícita: si ya hay un CodeAnchorDoc con este nombre se
            # regraba sobre su archivo (recuperado del índice, sin abrirlo);
            # si no, se escribe en anchors/<name>.md.
            try:
                existing = next((e for e in self._indexed() if e['model'] == 'CodeAnchorDoc' and e['name'] == name), None)
            except Exception:  # noqa: BLE001 - sin índice usable se usa la ruta por defecto
                existing = None
            raw = existing['path'] if existing else f'anchors/{name}.md'
        if not isinstance(raw, str) or not raw.strip() or '\x00' in raw:
            raise WorkspaceError('anchor_path inválido.', 400)
        candidate = Path(raw)
        resolved = candidate.resolve() if candidate.is_absolute() else (self.repo_root / candidate).resolve()
        if not resolved.is_relative_to(self.repo_root):
            raise WorkspaceError('anchor_path fuera del repo.', 403, 'fuera_del_repo')
        if '.git' in resolved.relative_to(self.repo_root).parts:
            raise WorkspaceError('anchor_path protegido.', 403, 'protegido')
        if resolved.exists() and resolved.is_dir():
            raise WorkspaceError('anchor_path es un directorio.', 415, 'directorio')
        ignored, reason = self._is_gitignored(resolved)
        if ignored:
            raise WorkspaceError(reason or 'anchor_path ignorado por git.', 403, 'protegido')
        return resolved

    def workspace_mark_selection(self, body: dict[str, Any]) -> tuple[dict[str, Any], int]:
        """POST /api/workspace/mark {path, selection, claim, name?, anchor_path?, tags?}.

        Ancla la afirmación (`claim`) sobre el nodo que contiene la selección
        —un símbolo de código o una sección de texto/Markdown, según resuelva
        sldb (``record_anchor_from_selection``)— con su cita y su anotación
        W3C, y responde el CodeAnchorDoc escrito con su estado."""
        _rel, rel, data, selection = self._selection_source(body)
        claim, name, tags = self._validate_mark_body(body)
        block = self._record_mark_block(rel, selection, tags)
        anchor_name = (name or '').strip() or None
        target = self._anchor_target(rel, body, self._mark_target_name(block, rel, anchor_name))
        written = self._write_mark_anchor(target, block, claim, anchor_name)
        from sldb.api.anchors import anchor_status
        report = anchor_status({**block, 'claim': claim.strip()}, data, written.name)
        try:
            anchor_rel = target.relative_to(self.repo_root).as_posix()
        except ValueError:
            anchor_rel = str(written.path)
        return {
            'ok': True, 'name': written.name, 'path': anchor_rel, 'ref': block['ref'],
            'state': report.state.value if hasattr(report, 'state') else str(report.get('state', '')),
            'claim': claim.strip(), 'selection': block.get('selection'), 'quote': (block.get('selection') or {}).get('quote'),
            'annotation': block.get('annotation'),
        }, 200

    def _validate_mark_body(self, body):
        claim = body.get('claim')
        if not isinstance(claim, str) or not claim.strip():
            raise WorkspaceError('claim es obligatoria.', 400)
        name = body.get('name')
        if name is not None and (not isinstance(name, str) or not name.strip()):
            raise WorkspaceError('name inválido.', 400)
        tags = body.get('tags')
        if tags is not None and (not isinstance(tags, list) or not all(isinstance(t, str) and t for t in tags)):
            raise WorkspaceError('tags debe ser una lista de textos.', 400)
        return claim, name, tags

    def _record_mark_block(self, rel, selection, tags):
        from sldb.api import record_anchor_from_selection
        try:
            block = record_anchor_from_selection(self.repo_root, rel, selection)
        except (ValueError, FileNotFoundError) as exc:
            raise WorkspaceError(str(exc), 400) from exc
        if tags:
            block = {**block, 'tags': list(tags)}
        return block

    def _mark_target_name(self, block, rel, anchor_name):
        if anchor_name:
            return anchor_name
        _ref_tail = block['ref'].partition('::')[2] or block['ref'].partition('#')[2]
        return re.sub(r'[^A-Za-z0-9_-]+', '-', _ref_tail or rel).strip('-') or 'ancla'

    def _write_mark_anchor(self, target, block, claim, anchor_name):
        from sldb.api.anchors import write_anchor
        import contextlib
        adapter = getattr(self.editor_store, 'adapter', None) if self.editor_store else None
        lock = getattr(adapter, 'lock', None) if adapter is not None else None
        with lock if lock is not None else contextlib.nullcontext():
            if adapter is not None:
                try:
                    adapter.refresh_for_concurrent_sessions()
                except Exception as exc:
                    if 'store not prepared' in str(exc):
                        raise WorkspaceError(str(exc), 503, STORE_NO_PREPARADO) from exc
                    raise
            return write_anchor(self.store_path, self._pythonpath(), target, block, claim.strip(), anchor_name)

    # ------------------------------------------------------------------
    # Lectura sin mutación y guardias previas (WS13.1 corrección).
    # Identidad y ruta salen de indexed_documents (solo índices); ninguna fuente se abre
    # antes de pasar las guardias de §3.3, y solo se leen fuentes autorizadas, una a una.
    # ------------------------------------------------------------------

    def _indexed(self) -> list[dict[str, str]]:
        from sldb.api import StoreLocation
        return StoreLocation.at(self.store_path).indexed_documents()

    def _fresh_listing(self) -> None:
        """Inicio de operacion de un listado por la lectura publica sldb.api.read_store: el catalogo
        ve altas y bajas hechas por otros procesos. read_store no migra ni escribe el store; si su
        layout no es canonico lanza 'store not prepared: run `sldb stores update`', que aqui responde
        503 store_no_preparado con el mensaje de sldb. El store ya existe (lo comprueban los llamadores)."""
        from sldb.api import read_store
        from sldb.core.exceptions import SLDBStoreError
        try:
            read_store(self.store_path)
        except SLDBStoreError as exc:
            if 'store not prepared' in str(exc):
                raise WorkspaceError(str(exc), 503, STORE_NO_PREPARADO) from exc
            raise

    def _pythonpath(self) -> str | None:
        return getattr(self.editor_store, 'pythonpath', None) if self.editor_store else None

    @staticmethod
    def _decode(data: bytes) -> tuple[str, bool]:
        try:
            return data.decode('utf-8'), False
        except UnicodeDecodeError:
            return data.decode('utf-8', errors='replace'), True

    def _extract_payload(self, model_name: str, text: str, models: dict[str, Any] | None = None) -> tuple[dict[str, Any], str | None]:
        """Payload del texto ya leído con la API pública (modelo registrado + extract_payload).

        Devuelve (payload, plantilla del modelo). No abre ningún otro documento."""
        from sldb.api import extract_payload, load_registered_model

        cache = models if models is not None else {}
        model_type = cache.get(model_name)
        if model_type is None:
            model_type = load_registered_model(self.store_path, model_name, self._pythonpath()).model_type
            cache[model_name] = model_type
        return extract_payload(model_type, text), getattr(model_type, '__template__', None)

    def workspace_nodes(self) -> dict[str, Any]:
        """Index of all documents in the store with canonical id Model:name.

        Identidad y ruta salen de los índices. Cada documento pasa las guardias de ruta antes
        de leerse; uno no autorizado aparece con su estado de guardia y su name como título,
        y nunca se abre."""
        if not self.store_path or not self.store_path.exists() or not self.editor_store:
            raise WorkspaceError('El store no está disponible.', 503)
        self._fresh_listing()
        try:
            entries = self._indexed()
        except Exception as exc:
            raise WorkspaceError(f'Error al cargar documentos del store: {exc}', 500)

        nodes = []
        models: dict[str, Any] = {}
        for e in entries:
            model_name, name, path = e['model'], e['name'], e['path']
            node = {
                'id': f'{model_name}:{name}', 'name': name, 'model_name': model_name,
                'title': name, 'status': '', 'path': path, 'estado': 'ok',
            }
            try:
                _, _, data = self._read_authorized(path, markdown_only=False)
            except WorkspaceError as exc:
                node['estado'] = exc.estado or 'error_lectura'
                nodes.append(node)
                continue
            text, _ = self._decode(data)
            try:
                payload, _ = self._extract_payload(model_name, text, models)
            except Exception as exc:
                # El modelo de un documento autorizado no carga (load_registered_model o
                # extract_payload, sin distinguirlos): conserva identidad y ruta, causa = str(exc).
                node['estado'] = MODELO_NO_CARGA
                node['causa'] = str(exc)
                nodes.append(node)
                continue
            node['title'] = payload.get('title') or payload.get('name') or name
            node['status'] = payload.get('status', '')
            nodes.append(node)
        return {'ok': True, 'nodes': nodes}

    # ------------------------------------------------------------------
    # WS13.2: explorador (GET /api/workspace/explorer). Solo lectura, sin cache, sin parametros
    # de ruta del cliente, sin abrir archivos para listar.
    # ------------------------------------------------------------------

    def _explorer_roots(self) -> tuple[list[str], list[dict[str, str]]]:
        """(raices validas y existentes, raices invalidas) de la configuracion del operador.

        Invalida: absoluta, con .., con un componente prohibido (empieza por punto, __pycache__,
        node_modules), con un componente symlink o que no resuelve dentro de la raiz. Valida pero inexistente: se omite sin error."""
        valid: list[str] = []
        invalid: list[dict[str, str]] = []
        for entry in self.explorer_entries:
            def bad(reason: str, entry: str = entry) -> None:
                invalid.append({'entry': entry, 'reason': reason})
            if entry.startswith(('/', '\\')) or Path(entry).is_absolute() or re.match(r'^[A-Za-z]:', entry):
                bad('ruta_absoluta')
                continue
            parts = [p for p in re.split(r'[\\/]+', entry) if p not in ('', '.')]
            if not parts:
                bad('vacia')
                continue
            if '..' in parts or '\x00' in entry:
                bad('contiene_..')
                continue
            if any(p.startswith('.') or p in EXPLORER_SKIP_PARTS for p in parts):
                # Mismo criterio que la poda bajo la raiz: un componente con punto, __pycache__ o
                # node_modules prohibe el arbol entero, directo o anidado, antes de enumerarlo.
                bad('componente_prohibido')
                continue
            cur = self.repo_root
            symlink = False
            for part in parts:
                cur = cur / part
                if cur.is_symlink():
                    symlink = True
                    break
            if symlink:
                bad('symlink')
                continue
            if not cur.resolve().is_relative_to(self.repo_root):
                bad('fuera_del_repo')
                continue
            rel = '/'.join(parts)
            if cur.is_dir() and rel not in valid:
                valid.append(rel)
        return valid, invalid

    def _check_ignore_batch(self, rels: list[str]) -> tuple[set[str], str | None]:
        """Una sola invocacion `git check-ignore --stdin -z` (argv fijo, sin shell, cwd en la raiz).

        Devuelve (ignorados, error). Con error, el llamador falla cerrado. Sin repo git no hay
        comprobacion: (vacio, None)."""
        if not rels:
            return set(), None
        try:
            res = subprocess.run(
                ['git', 'check-ignore', '--stdin', '-z'],
                input=b'\x00'.join(r.encode('utf-8') for r in rels) + b'\x00',
                capture_output=True, timeout=30, cwd=str(self.repo_root),
            )
        except Exception as exc:
            return set(), f'error al ejecutar git check-ignore ({exc})'
        if res.returncode not in (0, 1):
            return set(), f'verificacion git fallo (codigo {res.returncode})'
        return {p.decode('utf-8', errors='replace') for p in res.stdout.split(b'\x00') if p}, None

    def _walk_candidates(self, roots: list[str]) -> tuple[list[tuple[str, str]], bool]:
        """(ruta, ruta resuelta) de los .md que pasan los filtros estaticos; tope duro de candidatos."""
        out: list[tuple[str, str]] = []
        seen: set[str] = set()
        capped = False
        for root_rel in roots:
            for dirpath, dirnames, filenames in os.walk(self.repo_root / root_rel, followlinks=False):
                dirnames[:] = sorted(
                    d for d in dirnames
                    if not d.startswith('.') and d not in EXPLORER_SKIP_PARTS and not (Path(dirpath) / d).is_symlink()
                )
                for fname in sorted(filenames):
                    if fname.startswith('.') or not fname.lower().endswith('.md'):
                        continue
                    full = Path(dirpath) / fname
                    rel = full.relative_to(self.repo_root).as_posix()
                    if rel in seen:
                        continue
                    if full.is_symlink():
                        # Un archivo symlink daria una segunda identidad al mismo archivo (§2.2):
                        # solo se lista el destino real, por su propia ruta.
                        continue
                    seen.add(rel)
                    out.append((rel, rel))
                    if len(out) >= EXPLORER_MAX_CANDIDATES:
                        return out, True
        return out, capped

    def workspace_explorer(self) -> dict[str, Any]:
        """Catalogo de documentos modelados (todos, desde los indices) y Markdown no modelado de
        las rutas permitidas. Sin parametros del cliente, sin cache, sin abrir ningun archivo."""
        if not self.store_path or not self.store_path.exists():
            raise WorkspaceError('El store no está disponible.', 503)
        if not self.repo_root:
            raise WorkspaceError('No se configuró repo_root.', 503, 'sin_repo_root')
        self._fresh_listing()
        try:
            entries = self._indexed()
        except Exception as exc:
            raise WorkspaceError(f'Error al cargar documentos del store: {exc}', 500)

        sin_git = not (self.repo_root / '.git').exists()
        roots, roots_invalid = self._explorer_roots()
        candidates, capped = self._walk_candidates(roots)

        # Rutas resueltas de los modelados: un archivo rastreado no se repite como no modelado (§2.2).
        tracked: set[str] = set()
        modeled_rels: list[tuple[dict[str, str], str]] = []
        for e in entries:
            resolved = (self.repo_root / e['path']).resolve()
            tracked.add(resolved.as_posix())
            rel = resolved.relative_to(self.repo_root).as_posix() if resolved.is_relative_to(self.repo_root) else ''
            modeled_rels.append((e, rel))
        candidates = [(r, rr) for r, rr in candidates if (self.repo_root / rr).resolve().as_posix() not in tracked]

        ignored_set: set[str] = set()
        ignore_error: str | None = None
        if not sin_git:
            to_check = sorted({rr for _, rr in candidates} | {rel for _, rel in modeled_rels if rel})
            ignored_set, ignore_error = self._check_ignore_batch(to_check)
        batch = (ignored_set, ignore_error) if not sin_git else (set(), None)

        modeled = []
        for e, _ in sorted(modeled_rels, key=lambda item: (item[0]['model'], item[0]['name'])):
            estado = 'ok'
            try:
                self._guard_path(e['path'], markdown_only=False, ignored=batch)
            except WorkspaceError as exc:
                estado = exc.estado or 'error_lectura'
            modeled.append({
                'id': f"{e['model']}:{e['name']}", 'name': e['name'], 'model_name': e['model'],
                'title': e['name'], 'path': e['path'], 'estado': estado,
            })

        unmodeled = []
        truncado = capped
        if ignore_error is None:
            for rel, rr in sorted(candidates, key=lambda c: c[0]):
                if rr in ignored_set:
                    continue
                if len(unmodeled) >= EXPLORER_MAX_FILES:
                    truncado = True
                    break
                unmodeled.append({'path': rel, 'name': rel.rsplit('/', 1)[-1]})

        return {
            'ok': True,
            'repo': 'local',
            'roots': roots,
            'roots_invalid': roots_invalid,
            'sin_git': sin_git,
            'truncado': truncado,
            'limite': EXPLORER_MAX_FILES,
            'ignorados_error': ignore_error,
            'modeled': modeled,
            'unmodeled': unmodeled,
        }

    def workspace_node(self, ident: str, depth: int = 1) -> dict[str, Any]:
        """Multi-projection data for a selected node."""
        if not self.store_path or not self.store_path.exists() or not self.editor_store:
            raise WorkspaceError('El store no está disponible.', 503)

        if not ident or '..' in ident or ident.startswith(('/', '\\')):
            raise WorkspaceError('Identificador inválido o con intento de escape.', 400)

        from sldb.api.documents.document_serialization import doc_version

        doc = self._resolve_document(ident, markdown_only=False)
        canon_id = f"{doc.model_name}:{doc.name}"
        payload = getattr(doc, 'payload', {}) or {}

        # 1. Proyección Document (IR estructurado) desde la lectura única del documento autorizado
        doc_proj = {'ok': True, 'ir': None, 'payload': payload, 'semantic_tags': getattr(doc, 'semantic_tags', []), 'error': None}
        if doc.extract_error is not None:
            doc_proj['ok'] = False
            doc_proj['error'] = doc.extract_error
        else:
            try:
                doc_proj['ir'] = self._build_ir(doc)
            except Exception as exc:
                doc_proj['ok'] = False
                doc_proj['error'] = str(exc)

        # 2. Proyección Graph: load_edge_index sin reconstruir; store no preparado => ok false
        idx, idx_error = self._load_index()
        graph_proj = self._build_graph_neighborhood(canon_id, idx, idx_error, depth)

        # 3. Proyección Code (archivos y fragmentos referenciados de forma segura)
        code_proj = self._build_code_projection(payload, doc)

        # 3b. Anclajes de código del documento: estado y cobertura, solo lectura.
        anchors_proj = self._build_anchors_projection(canon_id, payload, doc)

        # 4. Contexto lateral
        content_hash = None
        content_hash_error = None
        try:
            content_hash = doc_version(doc)
        except Exception as exc:
            content_hash_error = str(exc)

        file_revision = hashlib.sha256(doc.data).hexdigest() if doc.data is not None else ''

        relations, edges_all = self._document_relations_state(canon_id, idx, idx_error)
        if relations['ok']:
            # Del índice, no del grafo: el grafo puede bloquearse por un stale a dos saltos
            # que no toca las relaciones directas.
            incoming = [e for e in edges_all if e['target'] == canon_id]
            outgoing = [e for e in edges_all if e['source'] == canon_id]
        else:
            incoming = outgoing = None

        problems_report = self._check_problems_for_node(canon_id, idx, idx_error)

        context = {
            'id': canon_id,
            'name': doc.name,
            'model_name': doc.model_name,
            'path': str(getattr(doc, 'path', '')),
            'status': payload.get('status', ''),
            'current_node': payload.get('current_node', ''),
            'content_hash': content_hash,
            'content_hash_error': content_hash_error,
            'file_revision': file_revision,
            'file_revision_error': None,
            'documents_error': None,
            'is_degraded': getattr(doc, 'is_degraded', False),
            'degraded_reason': getattr(doc, 'degraded_reason', None),
            'summary': payload.get('summary') or payload.get('rationale') or payload.get('goal') or '',
            'incoming_relations': incoming,
            'outgoing_relations': outgoing,
            'relations_state': relations,
            'problems_report': problems_report,
            'metadata': {
                'tags': getattr(doc, 'semantic_tags', []),
                'pills': payload.get('pills', []),
                'atoms': payload.get('atoms', []),
                'depends_on': payload.get('depends_on', [])
            }
        }

        return {
            'ok': True,
            'node': {
                'id': canon_id,
                'name': doc.name,
                'model_name': doc.model_name,
                'path': str(getattr(doc, 'path', '')),
                'content_hash': content_hash,
                'file_revision': file_revision,
                'is_degraded': getattr(doc, 'is_degraded', False),
            },
            'documents_error': None,
            'projections': {
                'document': doc_proj,
                'graph': graph_proj,
                'code': code_proj,
                'anchors': anchors_proj,
            },
            'context': context
        }

    def _build_ir(self, doc: Any) -> dict[str, Any]:
        """IR del builder público sobre el texto ya leído de un documento autorizado."""
        from sldb.api import build_document_ir_json

        runtime = {
            'store': 'local', 'model': doc.model_name, 'name': doc.name, 'path': doc.path,
            'payload': doc.payload, 'semantic_tags': doc.semantic_tags,
        }
        return build_document_ir_json(runtime, doc.text, doc.template)

    @staticmethod
    def _frontmatter_payload(text: str, name: str) -> tuple[dict[str, Any], bool]:
        """(payload del frontmatter, degradado). Sano si el frontmatter lleva id == name."""
        extracted: dict[str, Any] = {}
        degraded = True
        if text.startswith('---'):
            parts = text.split('---', 2)
            if len(parts) >= 3:
                try:
                    import yaml
                    extracted = yaml.safe_load(parts[1]) or {}
                    if isinstance(extracted, dict) and extracted.get('id') == name:
                        degraded = False
                except Exception:
                    extracted = {}
        return (extracted if isinstance(extracted, dict) else {}), degraded

    def _materialize(self, model_name: str, name: str, rel: str, data: bytes, models: dict[str, Any] | None = None) -> ResolvedNodeDoc:
        """Documento indexado a partir de sus bytes ya leídos (autorizados)."""
        text, replaced = self._decode(data)
        doc = ResolvedNodeDoc(model_name=model_name, name=name, path=rel)
        doc.store_path = self.store_path
        doc.data, doc.text, doc.replaced = data, text, replaced
        try:
            doc.payload, doc.template = self._extract_payload(model_name, text, models)
        except Exception as exc:
            doc.extract_error = str(exc)
            doc.payload, fm_degraded = self._frontmatter_payload(text, name)
            # El modelo no carga o no valida: el documento esta degradado aunque el frontmatter
            # rescate un payload. La causa es la recibida (str de la excepcion), sin renombrarla.
            doc.is_degraded = True
            doc.degraded_reason = f'Fallo al validar documento en disco ({exc})'
        return doc

    def _match_indexed(self, ident: str, entries: list[dict[str, str]]) -> dict[str, str] | None:
        if ':' in ident or '/' in ident:
            # Model:name también encuentra la instancia de un submodelo (TaskDoc:x → TaskCodeDoc:x);
            # la familia la resuelve sldb, no esta capa.
            from sldb.api import AmbiguousDocument, resolve_indexed_document
            model_name, name = re.split(r'[:/]', ident, maxsplit=1)
            try:
                return resolve_indexed_document(self.store_path, model_name, name)
            except AmbiguousDocument as exc:
                raise WorkspaceError(str(exc), 400) from exc
        matches = [e for e in entries if e['name'] == ident]
        if len(matches) > 1:
            models = [e['model'] for e in matches]
            raise WorkspaceError(f'Identidad ambigua: {ident} existe en múltiples modelos ({", ".join(models)}). Use Model:name.', 400)
        return matches[0] if matches else None

    def _resolve_document(self, ident: str, markdown_only: bool = False) -> ResolvedNodeDoc:
        """Resuelve la identidad por índices y lee solo el documento pedido, tras las guardias."""
        try:
            entries = self._indexed()
        except Exception:
            entries = []
        entry = self._match_indexed(ident, entries)
        if entry is not None:
            _, rel, data = self._read_authorized(entry['path'], markdown_only)
            return self._materialize(entry['model'], entry['name'], rel, data)
        return self._resolve_document_fallback(ident, markdown_only)

    def _resolve_document_fallback(self, ident: str, markdown_only: bool) -> ResolvedNodeDoc:
        """Documento que los índices no listan: lo busca en el índice de aristas y rescata el
        frontmatter de los candidatos fijos, cada uno tras las guardias de ruta."""
        try:
            from sldb.api.edges.edge_reading import load_edge_index
            idx = load_edge_index(self.store_path, include_linked=False)
            target_key = f"sldb://document/{ident}" if ':' in ident else None
            m_name, d_name = ident.split(':', 1) if ':' in ident else (None, ident)

            resolved_target = None
            if target_key and target_key in idx.nodes:
                resolved_target = (m_name, d_name)
            elif not m_name:
                candidates = [k for k in idx.nodes if k.startswith('sldb://document/') and k.endswith(f":{d_name}")]
                if len(candidates) > 1:
                    models = [c.replace('sldb://document/', '').split(':', 1)[0] for c in candidates]
                    raise WorkspaceError(f'Identidad ambigua: {ident} existe en múltiples modelos ({", ".join(models)}). Use Model:name.', 400)
                elif len(candidates) == 1:
                    resolved_target = candidates[0].replace('sldb://document/', '').split(':', 1)

            if resolved_target:
                found_model, found_name = resolved_target
                doc = ResolvedNodeDoc(
                    model_name=found_model, name=found_name, path='', payload={},
                    is_degraded=True, degraded_reason='Documento no listado en los índices del store.',
                )
                doc.extract_error = doc.degraded_reason
                doc.store_path = self.store_path
                for rel in (
                    f"desk/tasks/{found_name}.md",
                    f"desk/contexts/{found_name}.md",
                    f"desk/rituals/{found_name}.md",
                    f"desk/roles/{found_name}.md",
                    f"desk/runs/{found_name}.md",
                    f"desk/relations/{found_name}.yaml",
                    f"desk/relations/{found_name}.md",
                ):
                    try:
                        _, crel, data = self._read_authorized(rel, markdown_only=False)
                    except WorkspaceError as exc:
                        if exc.estado == 'no_existe':
                            continue
                        raise
                    text, replaced = self._decode(data)
                    doc.path, doc.data, doc.text, doc.replaced = crel, data, text, replaced
                    doc.payload, doc.is_degraded = self._frontmatter_payload(text, found_name)
                    doc.degraded_reason = None if not doc.is_degraded else doc.degraded_reason
                    if markdown_only and not crel.endswith('.md'):
                        raise WorkspaceError('Solo se abren documentos Markdown (.md).', SOURCE_STATE_HTTP['no_markdown'], 'no_markdown')
                    return doc
                return doc
        except WorkspaceError:
            raise
        except Exception:
            pass
        raise WorkspaceError(f'Documento no encontrado: {ident}', 404)

    def _load_index(self) -> tuple[Any, str | None]:
        """Índice de aristas sin reconstruir (load_edge_index, include_linked=False)."""
        try:
            from sldb.api.edges.edge_reading import load_edge_index
            return load_edge_index(self.store_path, include_linked=False), None
        except Exception as exc:
            return None, str(exc)

    @staticmethod
    def _relations_state(idx: Any, idx_error: str | None) -> dict[str, Any]:
        """Estado de las relaciones: ok, o store_no_preparado con la lista stale, o error."""
        if idx is None:
            return {'ok': False, 'estado': 'error_indice', 'stale': [], 'error': idx_error}
        stale = list(getattr(idx, 'stale', []) or [])
        if stale:
            return {
                'ok': False, 'estado': STORE_NO_PREPARADO, 'stale': stale,
                'error': 'El store no está preparado: el índice de aristas está desactualizado. '
                         'La preparación (rebuild_edges) es explícita y externa a la petición.',
            }
        return {'ok': True, 'estado': 'ok', 'stale': [], 'error': None}

    @staticmethod
    def _blocking_stale(stale: list[str], idx: Any, nodes: Any) -> list[str]:
        """Los stale que bloquean un recorte del índice que cubre `nodes`.

        Bloquea un stale dentro del recorte (sus aristas no son confiables ahí) o uno cuyo nodo
        falta del índice: sin shard, sldb descarta como colgantes las aristas hacia él, así que
        no se puede probar que esté fuera. Ante la duda, se bloquea.
        """
        unplaced = [sid for sid in stale if f'sldb://document/{sid}' not in idx.nodes]
        touched = [sid for sid in stale if sid in nodes]
        return touched + [sid for sid in unplaced if sid not in touched]

    def _document_relations_state(self, canon_id: str, idx: Any, idx_error: str | None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """Estado de las relaciones directas de un documento y las aristas del índice.

        Mismo criterio que el grafo de la vecindad: un stale bloquea si toca al documento o a
        sus vecinos directos, o si su nodo falta del índice. Si queda fuera, las relaciones
        salen ok con `stale` como aviso. Un stale ajeno ya no tumba las relaciones de los sanos.
        """
        state = self._relations_state(idx, idx_error)
        if idx is None:
            return state, []
        try:
            edges = self._document_edges(idx)
        except Exception as exc:
            return {'ok': False, 'estado': 'error_indice', 'stale': state['stale'], 'error': str(exc)}, []
        if state['ok']:
            return state, edges
        nodes = {canon_id}
        for edge in edges:
            if edge['source'] == canon_id:
                nodes.add(edge['target'])
            elif edge['target'] == canon_id:
                nodes.add(edge['source'])
        if self._blocking_stale(state['stale'], idx, nodes):
            return state, []
        return {'ok': True, 'estado': 'ok', 'stale': state['stale'], 'error': None}, edges

    @staticmethod
    def _document_edges(idx: Any) -> list[dict[str, Any]]:
        """Aristas documento-a-documento del índice, sin reconstruir.

        La deduplicación por (source, target, type, relation_doc) no descarta procedencias:
        cada arista conserva en `provenance` la metadata de todos los registros del índice
        que la originan. Cada procedencia lleva `owner`: el documento cuyo campo la declara
        (el source del registro, para origen schema); relation_doc y structural no tienen
        campo ni dueño (`owner` None).
        """
        prefix = 'sldb://document/'
        merged: dict[tuple, dict[str, Any]] = {}
        for rec in idx.edges:
            if not (rec.source.startswith(prefix) and rec.target.startswith(prefix)):
                continue
            meta = dict(rec.metadata or {})
            relation_doc = meta.get('relation_doc')
            source, target = rec.source[len(prefix):], rec.target[len(prefix):]
            key = (source, target, rec.relation, relation_doc)
            edge = merged.get(key)
            if edge is None:
                edge = {
                    'source': source,
                    'target': target,
                    'type': rec.relation,
                    'origin': str(meta.get('origin', '')),
                    'relationDoc': relation_doc,
                    'provenance': [],
                }
                merged[key] = edge
            prov = {k: v for k, v in meta.items() if k != 'relation_doc'}
            prov['owner'] = source if (meta.get('origin') == 'schema' and meta.get('field')) else None
            if prov not in edge['provenance']:
                edge['provenance'].append(prov)
        return list(merged.values())

    def _node_label(self, entry: dict[str, str] | None, fallback_name: str, models: dict[str, Any]) -> tuple[str, str, str]:
        """(título, status, estado) de un vecino; lee solo si pasa las guardias de ruta."""
        if entry is None:
            return fallback_name, '', 'no_listado'
        try:
            _, _, data = self._read_authorized(entry['path'], markdown_only=False)
        except WorkspaceError as exc:
            return fallback_name, '', exc.estado or 'error_lectura'
        text, _ = self._decode(data)
        try:
            payload, _ = self._extract_payload(entry['model'], text, models)
        except Exception:
            return fallback_name, '', 'error_lectura'
        return payload.get('title') or payload.get('name') or fallback_name, payload.get('status', ''), 'ok'

    def _build_graph_neighborhood(self, root_id: str, idx: Any, idx_error: str | None, depth: int) -> dict[str, Any]:
        """Vecindad del nodo a `depth` saltos, leída del índice sin reconstruirlo.

        Un documento atrasado (stale) bloquea el grafo si cae dentro de la vecindad (sus
        aristas no son confiables ahí) o si su nodo falta del índice (sin shard no se puede
        probar que esté fuera). Si está fuera, la vecindad se entrega con `stale`
        como aviso, porque las aristas que declaran esos documentos (por ejemplo, una nueva
        hacia este nodo) pueden faltar. Desde sldb GO04 (d7eefdeb), cualquier edición
        externa deja stale su documento, y un documento roto no se prepara; bloquear todo el
        grafo por uno ajeno tumbaba el de los sanos.
        """
        state = self._relations_state(idx, idx_error)
        if idx is None:
            return {
                'ok': False, 'depth': depth, 'nodes': [], 'edges': [],
                'estado': state['estado'], 'stale': state['stale'], 'error': state['error'],
            }
        stale = state['stale']
        try:
            edges = self._document_edges(idx)
            adj: dict[str, list[Any]] = {}
            for edge in edges:
                adj.setdefault(edge['source'], []).append(edge)
                adj.setdefault(edge['target'], []).append(edge)

            visited_nodes: dict[str, int] = {root_id: 0}
            current_level = {root_id}

            for current_depth in range(1, depth + 1):
                next_level = set()
                for nid in current_level:
                    for edge in adj.get(nid, []):
                        neighbor = edge['target'] if edge['source'] == nid else edge['source']
                        if neighbor not in visited_nodes:
                            visited_nodes[neighbor] = current_depth
                            next_level.add(neighbor)
                current_level = next_level

            # Un stale sin nodo en el índice (su shard falta) no se puede ubicar: se bloquea,
            # como antes de a1 (ver _blocking_stale).
            if self._blocking_stale(stale, idx, visited_nodes):
                return {
                    'ok': False, 'depth': depth, 'nodes': [], 'edges': [],
                    'estado': state['estado'], 'stale': stale, 'error': state['error'],
                }

            # Filtrar aristas cuyos dos extremos estén en visited_nodes
            seen_edges = set()
            neighborhood_edges = []
            for nid in visited_nodes:
                for edge in adj.get(nid, []):
                    if edge['source'] in visited_nodes and edge['target'] in visited_nodes:
                        edge_key = (edge['source'], edge['target'], edge['type'], edge['relationDoc'])
                        if edge_key not in seen_edges:
                            seen_edges.add(edge_key)
                            neighborhood_edges.append(edge)

            by_id = {f"{e['model']}:{e['name']}": e for e in self._indexed()}
            models: dict[str, Any] = {}
            nodes = []
            for nid, hop in visited_nodes.items():
                m_name, n_name = nid.split(':', 1) if ':' in nid else ('', nid)
                title, status, estado = self._node_label(by_id.get(nid), n_name, models)
                nodes.append({
                    'id': nid,
                    'name': n_name,
                    'model_name': m_name,
                    'title': title,
                    'status': status,
                    'estado': estado,
                    'depth': hop
                })

            return {
                'ok': True,
                'depth': depth,
                'nodes': nodes,
                'edges': neighborhood_edges,
                'estado': 'ok',
                'stale': stale,
                'error': None
            }
        except Exception as exc:
            return {
                'ok': False,
                'depth': depth,
                'nodes': [],
                'edges': [],
                'error': str(exc)
            }

    def _build_code_projection(self, payload: dict[str, Any], doc: Any = None) -> dict[str, Any]:
        if getattr(doc, 'is_degraded', False):
            reason = getattr(doc, 'degraded_reason', None) or 'Documento corrupto en disco (payload no disponible).'
            return {
                'ok': False,
                'files': [],
                'total': 0,
                'error': f'Código no disponible: {reason}'
            }

        # Cada referencia conserva campo y posición 0-based en la lista original del campo
        # (contando los elementos omitidos) antes de concatenar files y references.
        doc_id = f"{getattr(doc, 'model_name', '')}:{getattr(doc, 'name', '')}" if doc is not None else ''
        inspected = []
        for field in ('files', 'references'):
            values = payload.get(field)
            if not isinstance(values, list):
                continue
            for position, ref in enumerate(values):
                if not isinstance(ref, str) or not ref.strip():
                    continue
                item = self._inspect_file_reference(ref.strip())
                item.update({'doc': doc_id, 'field': field, 'position': position, 'value': ref})
                inspected.append(item)

        return {
            'ok': True,
            'files': inspected,
            'total': len(inspected),
            'error': None
        }

    def _build_anchors_projection(self, canon_id: str, payload: dict[str, Any], doc: Any) -> dict[str, Any]:
        """Anclajes (de código o de texto) que cubren el documento, con estado y cobertura por fuente.

        Solo lectura, por la API pública de anclajes de sldb (``sldb.api.anchors``):
        ``anchors_covering`` dice qué ``CodeAnchorDoc`` cubren el documento leyendo
        solo el índice del store —sin abrir cuerpos ni cargar el runtime, así que
        ningún documento prohibido por las guardias se abre para decidir la cobertura—
        y ``anchor_status`` da el estado de cada ancla desde su payload y el texto de
        la fuente que este backend ya leyó tras las guardias de abajo (dentro del repo
        y fuera del gitignore); cada ``CodeAnchorDoc`` se lee solo tras
        ``_read_authorized``. La cobertura por fuente se agrupa como
        ``GET /anchors/coverage`` sobre las fuentes de las anclas que cubren.
        Un ``changed`` es una alerta (``level: alert``), no un error: la proyección
        responde ``ok: true`` igual. Nunca escribe anclajes.
        """
        try:
            entries = [e for e in self._indexed() if e['model'] == 'CodeAnchorDoc']
            if not entries:
                return {'ok': True, 'anchors': [], 'coverage': [], 'error': None}
            from sldb.api.anchors import anchors_covering

            covering: dict[str, str] = {}
            for item in anchors_covering(self.store_path, canon_id):
                name = item['doc'].partition(':')[2]
                # `anchors_covering` viene ordenado por (doc, via): la primera vía
                # de cada ancla es la que el inspector mostró siempre.
                covering.setdefault(name, item['via'])
            all_anchors = self._all_anchor_reports(entries)
            anchors = [
                anchor | {'via': covering[anchor['document']]}
                for anchor in all_anchors
                if anchor['document'] in covering
            ]
            sources = {a['source'] for a in anchors}
            grouped: dict[str, dict[str, Any]] = {}
            for anchor in all_anchors:
                if anchor['source'] not in sources:
                    continue
                slot = grouped.setdefault(anchor['source'], {'source': anchor['source'], 'total': 0, 'by_state': {}})
                slot['total'] += 1
                slot['by_state'][anchor['state']] = slot['by_state'].get(anchor['state'], 0) + 1
            coverage = [grouped[s] for s in sorted(grouped)]
            return {'ok': True, 'anchors': anchors, 'coverage': coverage, 'error': None}
        except Exception as exc:
            return {'ok': False, 'anchors': [], 'coverage': [], 'error': str(exc)}

    @staticmethod
    def _anchor_ref_parts(ref: str) -> tuple[str, str] | None:
        """`(fuente, nodo)` de una ref de ancla de código o de texto, con `sldb.api.parse_anchor_ref`."""
        from sldb.api import parse_anchor_ref

        parsed = parse_anchor_ref(ref) if isinstance(ref, str) else None
        return (parsed['source'], parsed['node']) if parsed else None

    def _all_anchor_reports(self, entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Todos los ``CodeAnchorDoc`` indexados con su estado, leídos tras las guardias.

        Cada ancla se lee solo tras ``_read_authorized`` y su fuente solo tras las
        guardias de ``_anchor_report``; un ancla no autorizada se omite, nunca se abre.
        """
        models: dict[str, Any] = {}
        all_anchors: list[dict[str, Any]] = []
        for entry in entries:
            try:
                _, _, data = self._read_authorized(entry['path'], markdown_only=False)
                text, _ = self._decode(data)
                anchor_payload, _ = self._extract_payload('CodeAnchorDoc', text, models)
            except Exception:
                continue
            ref = str(anchor_payload.get('ref', ''))
            parsed = self._anchor_ref_parts(ref)
            source, symbol = parsed if parsed is not None else (ref, '')
            report = self._anchor_report(entry['name'], ref, anchor_payload)
            all_anchors.append({**report, 'source': source, 'symbol': symbol})
        return all_anchors

    @staticmethod
    def _dependents_of(document_id: str, edges: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Documentos que dependen de `document_id` a 1-2 saltos (aristas entrantes del índice)."""
        incoming: dict[str, list[dict[str, Any]]] = {}
        for edge in edges:
            incoming.setdefault(edge['target'], []).append(edge)
        found: list[dict[str, Any]] = []
        seen = {document_id}
        frontier = {document_id}
        for depth in (1, 2):
            next_frontier: set[str] = set()
            for current in sorted(frontier):
                for edge in incoming.get(current, []):
                    dependent = edge['source']
                    if dependent in seen:
                        continue
                    seen.add(dependent)
                    next_frontier.add(dependent)
                    found.append({
                        'id': dependent, 'depth': depth, 'relation': edge.get('type', ''),
                        'edge': {'source': edge['source'], 'target': edge['target'], 'type': edge.get('type', '')},
                    })
            frontier = next_frontier
            if not frontier:
                break
        return sorted(found, key=lambda d: (d['depth'], d['id'], d['relation']))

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

    def _is_gitignored(self, resolved: Path) -> tuple[bool, str]:
        """Verifica si un archivo está ignorado por git, distinguiendo repositorios válidos y fallando cerrado."""
        if not self.repo_root:
            return False, ""
        dot_git = self.repo_root / '.git'
        if not dot_git.exists():
            return False, ""  # No es un repo git: no hay .gitignore que evaluar
        try:
            res = subprocess.run(
                ['git', '-C', str(self.repo_root), 'check-ignore', '-q', str(resolved)],
                capture_output=True,
                timeout=2
            )
            if res.returncode == 0:
                return True, "Archivo ignorado por .gitignore."
            if res.returncode == 1:
                return False, ""
            return True, f"Acceso restringido: verificación git falló (código {res.returncode})."
        except Exception as exc:
            return True, f"Acceso restringido: error al ejecutar git check-ignore ({exc})."

    def _inspect_file_reference(self, ref: str) -> dict[str, Any]:
        """Clasifica una referencia a archivo sin filtrar en silencio y protegiendo fronteras."""
        # Detectar URLs externas o identificadores de modelo/lógicos explícitos
        if ref.startswith(('http://', 'https://')):
            return {'reference': ref, 'status': 'no_es_ruta', 'message': 'URL externa.'}

        # Desglosar posible fragmento de línea `:123`
        fragment_line = None
        path_str = ref
        m = re.match(r'^(.*):(\d+)$', ref)
        if m:
            path_str = m.group(1)
            fragment_line = int(m.group(2))

        candidate = Path(path_str)

        # Si no parece ruta y no existe en disco, clasificar como no_es_ruta
        if not self.repo_root:
            return {'reference': ref, 'status': 'sin_repo_root', 'message': 'No se configuró repo_root.'}

        if candidate.is_absolute():
            resolved = candidate.resolve()
        else:
            resolved = (self.repo_root / candidate).resolve()

        # Si no existe en disco ni como ruta relativa ni absoluta, verificar si parece ruta
        if not resolved.exists():
            # Si contiene / o tiene extension comun, es una ruta inexistente
            if '/' in path_str or candidate.suffix in TEXT_EXTENSIONS or '.' in candidate.name:
                # Comprobar seguridad de frontera aun si no existe
                if not resolved.is_relative_to(self.repo_root):
                    return {'reference': ref, 'path': str(candidate), 'status': 'fuera_del_repo', 'message': 'La ruta escapa del repositorio.'}
                return {'reference': ref, 'path': str(candidate), 'status': 'no_existe', 'message': 'El archivo o directorio no existe.'}
            return {'reference': ref, 'status': 'no_es_ruta', 'message': 'Referencia lógica o de modelo.'}

        # Comprobar si escapa del repositorio (symlink hacia afuera o ruta absoluta externa)
        if not resolved.is_relative_to(self.repo_root):
            return {'reference': ref, 'path': str(candidate), 'status': 'fuera_del_repo', 'message': 'La ruta o enlace simbólico escapa del repositorio.'}

        # Comprobar archivos protegidos (.git o gitignored)
        rel_path = resolved.relative_to(self.repo_root)
        rel_parts = rel_path.parts
        if '.git' in rel_parts:
            return {'reference': ref, 'path': str(rel_path), 'status': 'protegido', 'message': 'Ruta interna de control de versiones .git.'}

        # Comprobar git check-ignore con política segura
        is_ignored, ignore_msg = self._is_gitignored(resolved)
        if is_ignored:
            return {'reference': ref, 'path': str(rel_path), 'status': 'protegido', 'message': ignore_msg}

        if resolved.is_dir():
            return {'reference': ref, 'path': str(rel_path), 'status': 'directorio', 'message': 'Es un directorio, no un archivo de código.'}

        try:
            stat = resolved.stat()
            if stat.st_size > MAX_CODE_BYTES:
                return {'reference': ref, 'path': str(rel_path), 'size': stat.st_size, 'status': 'demasiado_grande', 'message': f'Excede el límite de {MAX_CODE_BYTES // 1024} KB.'}

            content_bytes = resolved.read_bytes()
            if b'\x00' in content_bytes:
                return {'reference': ref, 'path': str(rel_path), 'status': 'binario', 'message': 'Archivo binario no visualizable como texto.'}

            # Detección de encoding limpio
            has_replacement = False
            try:
                text = content_bytes.decode('utf-8')
            except UnicodeDecodeError:
                text = content_bytes.decode('utf-8', errors='replace')
                has_replacement = True

            lines = text.splitlines()
            suffix = resolved.suffix.lower()
            language = TEXT_EXTENSIONS.get(suffix, 'text')

            res_dict = {
                'reference': ref,
                'path': str(rel_path),
                'status': 'ok',
                'language': language,
                'content': text,
                'line_count': len(lines),
                'size': stat.st_size,
                'encoding': 'utf-8' if not has_replacement else 'utf-8-replaced'
            }
            if fragment_line is not None:
                res_dict['fragment_line'] = fragment_line
                # Extraer fragmento alrededor de la línea solicitada (+/- 5 líneas)
                start_l = max(1, fragment_line - 5)
                end_l = min(len(lines), fragment_line + 5)
                res_dict['fragment_content'] = '\n'.join(lines[start_l - 1:end_l])
                res_dict['fragment_span'] = [start_l, end_l]

            return res_dict
        except Exception as exc:
            return {'reference': ref, 'status': 'error_lectura', 'message': str(exc)}

    # ------------------------------------------------------------------
    # WS13.1: lector de fuente (GET /api/workspace/source). Solo lectura.
    # ------------------------------------------------------------------

    def _guard_path(self, path_str: str, markdown_only: bool = True, ignored: tuple[set[str], str | None] | None = None) -> tuple[Path, str]:
        """Guardias generales de lectura de archivo (navegacion §3.3), mismos estados que
        _inspect_file_reference. Devuelve (ruta resuelta, ruta relativa con /) o lanza
        WorkspaceError con `estado`. No abre el archivo. `markdown_only` es el criterio de
        /source y de los destinos de enlace; no se aplica a la identidad de /node ni /nodes."""
        def fail(estado: str, message: str):
            raise WorkspaceError(message, SOURCE_STATE_HTTP[estado], estado)

        if not self.repo_root:
            fail('sin_repo_root', 'No se configuró repo_root.')
        if not path_str or '\x00' in path_str:
            raise WorkspaceError('Ruta inválida.', 400, 'ruta_invalida')
        candidate = Path(path_str)
        resolved = candidate.resolve() if candidate.is_absolute() else (self.repo_root / candidate).resolve()
        if not resolved.is_relative_to(self.repo_root):
            fail('fuera_del_repo', 'La ruta o enlace simbólico escapa del repositorio.')
        rel = resolved.relative_to(self.repo_root)
        rel_str = rel.as_posix()
        if '.git' in rel.parts:
            fail('protegido', 'Ruta interna de control de versiones .git.')
        if not resolved.exists():
            fail('no_existe', 'El archivo no existe.')
        if ignored is None:
            is_ignored, ignore_msg = self._is_gitignored(resolved)
        else:
            # Resultado de la unica invocacion de check-ignore del listado (fallo cerrado).
            ignored_set, ignore_error = ignored
            is_ignored = ignore_error is not None or rel_str in ignored_set
            ignore_msg = f'Acceso restringido: {ignore_error}' if ignore_error else 'Archivo ignorado por .gitignore.'
        if is_ignored:
            fail('protegido', ignore_msg)
        if resolved.is_dir():
            fail('directorio', 'Es un directorio, no un documento.')
        if markdown_only and resolved.suffix.lower() != '.md':
            fail('no_markdown', 'Solo se abren documentos Markdown (.md).')
        return resolved, rel_str

    def _guard_markdown_file(self, path_str: str) -> tuple[Path, str]:
        return self._guard_path(path_str, True)

    def _read_authorized(self, path_str: str, markdown_only: bool = True) -> tuple[Path, str, bytes]:
        """Guardias de ruta y solo después la lectura única de los bytes."""
        resolved, rel = self._guard_path(path_str, markdown_only)
        data, _ = self._read_markdown_bytes(resolved)
        return resolved, rel, data

    def _read_markdown_bytes(self, resolved: Path) -> tuple[bytes, int]:
        """Lee los bytes una sola vez, con tope y rechazo de binarios."""
        try:
            size = resolved.stat().st_size
            if size > MAX_CODE_BYTES:
                raise WorkspaceError(f'Excede el límite de {MAX_CODE_BYTES // 1024} KB.', 413, 'demasiado_grande')
            data = resolved.read_bytes()
        except WorkspaceError:
            raise
        except OSError as exc:
            raise WorkspaceError(f'Fallo de lectura: {exc}', 500, 'error_lectura')
        if len(data) > MAX_CODE_BYTES:
            raise WorkspaceError(f'Excede el límite de {MAX_CODE_BYTES // 1024} KB.', 413, 'demasiado_grande')
        if b'\x00' in data:
            raise WorkspaceError('Archivo binario no visualizable como texto.', 415, 'binario')
        return data, len(data)

    def _tracked_status(self, rel_or_ref: str):
        """doc_status del store para 'local:'+ref. None si la consulta falla (no rastreado)."""
        from sldb.api.stores.doc_status import doc_status
        try:
            return doc_status(self.store_path, 'local:' + rel_or_ref)
        except Exception:
            return None

    def workspace_source(self, ident: str, path_param: str) -> dict[str, Any]:
        """Render y fuente cruda del mismo origen para un Markdown modelado o no modelado.

        Orden: identidad desde índices, guardias de ruta, y solo entonces la lectura única de
        los bytes del documento autorizado. No se abre ningún otro documento indexado."""
        if not self.store_path or not self.store_path.exists():
            raise WorkspaceError('El store no está disponible.', 503)
        if not self.repo_root:
            raise WorkspaceError('No se configuró repo_root.', 503, 'sin_repo_root')
        requested, doc, model_name, name, rel_str, data = self._source_resolve(ident, path_param)
        modeled = model_name is not None
        revision = hashlib.sha256(data).hexdigest()
        text, replaced = self._decode(data)
        ir, ir_error, fields, sections = self._source_ir(doc, modeled, text)
        canon_id = f'{model_name}:{name}' if modeled else None
        links = self._resolve_links(text, rel_str, canon_id, rel_str)
        context = self._source_context(canon_id, model_name, name, rel_str, revision)
        extracted = doc is not None and doc.extract_error is None
        descriptor = None
        if extracted:
            descriptor = {'payload': doc.payload or {}, 'semantic_tags': doc.semantic_tags or []}
        return {
            'ok': True,
            'identity': {
                'kind': 'modeled' if modeled else 'unmodeled',
                'id': canon_id,
                'model_name': model_name,
                'name': name,
                'repo': 'local',
                'path': rel_str,
                'requested': requested,
            },
            'revision': revision,
            'size': len(data),
            'encoding': 'utf-8-replaced' if replaced else 'utf-8',
            'line_count': len(text.splitlines()),
            'text': text,
            'sections': sections,
            'fields': fields,
            'ir': ir,
            'ir_error': ir_error,
            'descriptor': descriptor,
            'degraded': bool(modeled and not extracted),
            'degraded_reason': doc.extract_error if (modeled and not extracted) else None,
            'links': links,
            'context': context,
        }

    def _source_resolve(self, ident, path_param):
        requested: dict[str, str] = {}
        doc: ResolvedNodeDoc | None = None
        model_name = name = None
        if ident:
            if '..' in ident or ident.startswith(('/', '\\')):
                raise WorkspaceError('Identificador inválido o con intento de escape.', 400)
            if not self.editor_store:
                raise WorkspaceError('El store no está disponible.', 503)
            requested['id'] = ident
            doc = self._resolve_document(ident, markdown_only=True)
            if doc.data is None or not doc.path:
                raise WorkspaceError('El documento no tiene archivo en disco.', 404, 'no_existe')
            model_name, name = doc.model_name, doc.name
            rel_str, data = doc.path, doc.data
        else:
            requested['path'] = path_param
            resolved, rel_str = self._guard_markdown_file(path_param)
            status = self._tracked_status(rel_str)
            if status is not None and status.status == 'ambiguous':
                raise WorkspaceError(f'La ruta {rel_str} es ambigua en el store; use Model:name.', 409, 'ambiguous')
            data, _ = self._read_markdown_bytes(resolved)
            if status is not None and status.status == 'ok':
                model_name, name = status.model, status.name
                doc = self._materialize(model_name, name, rel_str, data)
        return requested, doc, model_name, name, rel_str, data

    def _source_ir(self, doc, modeled, text):
        ir = None
        ir_error = None
        fields: list[dict[str, Any]] = []
        sections: list[dict[str, Any]] = []
        extracted = doc is not None and doc.extract_error is None
        if extracted:
            try:
                ir = self._build_ir(doc)
            except Exception as exc:
                ir_error = str(exc)
        elif modeled:
            ir_error = f'Documento degradado: {doc.extract_error}'
        if ir is not None:
            sections = self._sections_from_ir(ir.get('structure') or [])
            fields = self._source_fields(ir)
        else:
            sections = self._sections_from_text(text)
        return ir, ir_error, fields, sections

    def _source_fields(self, ir):
        fields: list[dict[str, Any]] = []
        for node in ir.get('nodes') or []:
            if node.get('kind') == 'field':
                span = node.get('span') or {}
                has_span = span.get('line_start') is not None or span.get('line_end') is not None
                fields.append({
                    'field_path': node.get('field_path') or node.get('name'),
                    'value': node.get('value'),
                    'span': {'line_start': span.get('line_start'), 'line_end': span.get('line_end')} if has_span else None,
                })
        return fields

    @staticmethod
    def _sections_from_ir(structure: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []

        def walk(items: list[dict[str, Any]]) -> None:
            for item in items:
                meta = item.get('metadata') or {}
                span = item.get('span') or {}
                out.append({
                    'title': item.get('title') or item.get('name') or '',
                    'slug': meta.get('slug') or '',
                    'level': meta.get('level'),
                    'path': item.get('name') or '',
                    'line_start': span.get('line_start'),
                    'line_end': span.get('line_end'),
                })
                walk(item.get('children') or [])
        walk(structure)
        return out

    @staticmethod
    def _sections_from_text(text: str) -> list[dict[str, Any]]:
        """Secciones de un Markdown no modelado con extract_sections de sldb, sobre la misma lectura."""
        from sldb.api.records.extract import extract_sections
        return [
            {'title': s.title, 'slug': s.slug, 'level': s.level, 'path': s.path,
             'line_start': s.line_start, 'line_end': s.line_end}
            for s in extract_sections(text)
        ]

    def _source_context(self, canon_id: str | None, model_name: str | None, name: str | None, rel: str, revision: str) -> dict[str, Any]:
        context: dict[str, Any] = {
            'id': canon_id, 'name': name, 'model_name': model_name, 'repo': 'local',
            'path': rel, 'revision': revision,
            'incoming_relations': None, 'outgoing_relations': None, 'relations_error': None,
            'relations_absent': None, 'relations_state': None,
        }
        if canon_id is None:
            context['relations_absent'] = 'Documento no modelado: no está en el store, sin relaciones.'
            return context
        idx, idx_error = self._load_index()
        state, edges = self._document_relations_state(canon_id, idx, idx_error)
        context['relations_state'] = state
        if not state['ok']:
            context['relations_error'] = state['error']
            return context
        context['incoming_relations'] = [e for e in edges if e['target'] == canon_id]
        context['outgoing_relations'] = [e for e in edges if e['source'] == canon_id]
        return context

    def _resolve_links(self, text: str, doc_rel: str, own_id: str | None, own_path: str) -> list[dict[str, Any]]:
        """Resuelve los enlaces [[...]] del texto contra el desk propio.

        Orden: parse_links, split_anchor, clasificar prefijo. `local:` se retira una vez. Un
        destino con ancla se lee solo tras las guardias de su ruta (lectura autorizada) para
        comprobar la sección con extract_section; el propio documento usa el texto ya leído.
        """
        from sldb.links import parse_links
        from sldb.links.sections import split_anchor

        lines = text.splitlines()
        results: list[dict[str, Any]] = []
        seen: set[str] = set()
        for pl in parse_links(text):
            if pl.raw in seen:
                continue
            seen.add(pl.raw)
            line = next((i + 1 for i, text_line in enumerate(lines) if pl.raw in text_line), None)
            entry = {
                'raw': pl.raw, 'target': pl.target, 'kind': pl.kind, 'predicate': pl.predicate,
                'line': line, 'anchor': None, 'status': 'roto', 'cause': '', 'open': None,
                'origin': {'doc': own_id or own_path, 'path': doc_rel, 'line': line},
            }
            base, anchor = split_anchor(pl.target)
            entry['anchor'] = anchor
            self._classify_link(entry, base, _LinkContext(doc_rel, own_id, own_path, text))
            results.append(entry)
        return results

    def _check_anchor(self, entry: dict[str, Any], markdown: str | None, where: str) -> bool:
        """Falso (y marca la referencia rota) si la sección no existe en el destino."""
        from sldb.links.sections import extract_section

        anchor = entry.get('anchor')
        if anchor is None:
            return True
        if markdown is not None and extract_section(markdown, anchor) is not None:
            return True
        entry.update(
            status='roto', estado=ANCLA_INEXISTENTE, open=None,
            cause=f'La sección «{anchor}» no existe en {where}.',
        )
        return False

    def _classify_link(self, entry: dict[str, Any], base: str, context: _LinkContext) -> None:
        doc_rel, own_id, own_path, own_text = context.doc_rel, context.own_id, context.own_path, context.own_text
        if base.startswith(_EXTERNAL_PREFIXES):
            entry.update(status='externo', cause='Enlace externo: se muestra, no se abre ni se lee.')
            return
        if base.startswith('local:'):
            base = base[len('local:'):]
        if base == '':
            # ancla del propio documento: se comprueba sobre el texto ya leído
            if not self._check_anchor(entry, own_text, 'el propio documento'):
                return
            entry['status'] = 'ok'
            entry['open'] = {'id': own_id} if own_id else {'path': own_path}
            return
        tracked = self._tracked_status(base)
        if tracked is not None and tracked.status == 'ambiguous':
            entry.update(status='roto', cause='Destino ambiguo en el store; use Model/name.', estado='ambiguous')
            return
        if tracked is not None and tracked.status == 'ok':
            tpath = tracked.path or ''
            try:
                _, _, tdata = self._read_destination(tpath, entry)
            except WorkspaceError as exc:
                entry.update(status='roto', cause=str(exc), estado=exc.estado)
                return
            if not self._check_anchor(entry, tdata, tpath):
                return
            entry['status'] = 'ok'
            entry['open'] = {'id': f'{tracked.model}:{tracked.name}'}
            entry['path'] = tpath
            return
        # No modelado: relativo al directorio del documento y luego al root del repo.
        doc_dir = Path(doc_rel).parent.as_posix()
        candidates = []
        if doc_dir not in ('', '.'):
            candidates.append(f'{doc_dir}/{base}')
        candidates.append(base)
        last_exc: WorkspaceError | None = None
        for cand in candidates:
            try:
                _, rel, tdata = self._read_destination(cand, entry)
            except WorkspaceError as exc:
                if exc.estado == 'no_existe':
                    last_exc = last_exc or exc
                    continue
                entry.update(status='no_markdown' if exc.estado == 'no_markdown' else 'roto', cause=str(exc), estado=exc.estado, path=cand)
                return
            if not self._check_anchor(entry, tdata, rel):
                entry['path'] = rel
                return
            again = self._tracked_status(rel)
            if again is not None and again.status == 'ok':
                entry['open'] = {'id': f'{again.model}:{again.name}'}
            else:
                entry['open'] = {'path': rel}
            entry['status'] = 'ok'
            entry['path'] = rel
            return
        entry.update(status='roto', cause='El destino no existe en el desk.', estado='no_existe')

    def _read_destination(self, path_str: str, entry: dict[str, Any]) -> tuple[Path, str, str | None]:
        """Guardias del destino y, solo si el enlace lleva ancla, su lectura autorizada.

        Sin ancla no se abre el destino (devuelve texto None). Con ancla, el texto decodificado
        de la lectura protegida."""
        resolved, rel = self._guard_markdown_file(path_str)
        if entry.get('anchor') is None:
            return resolved, rel, None
        data, _ = self._read_markdown_bytes(resolved)
        text, _ = self._decode(data)
        return resolved, rel, text

    def _check_problems_for_node(self, canon_id: str, idx: Any = None, idx_error: str | None = None) -> dict[str, Any]:
        """Comprueba problemas reportados por el índice de aristas de SLDB para este nodo."""
        if not self.store_path or not self.store_path.exists():
            return {'ok': False, 'problems': [], 'store_problems_count': 0, 'error': 'Store no disponible'}
        if idx is None:
            return {'ok': False, 'problems': [], 'store_problems_count': 0, 'error': idx_error or 'Índice de aristas no disponible'}
        try:
            raw_problems = list(getattr(idx, 'problems', []) or [])
            node_name = canon_id.split(':', 1)[1] if ':' in canon_id else canon_id

            matched_problems = []
            for prob in raw_problems:
                if not isinstance(prob, str):
                    continue
                # El formato de sldb para aristas rechazadas es:
                # relation '<rel>': <source|target> '<Model:name>' is not a tracked document
                if (
                    f"'{canon_id}'" in prob
                    or f"'{node_name}'" in prob
                    or prob.startswith(f"relation '{node_name}':")
                    or prob.startswith(f"relation '{canon_id}':")
                ):
                    matched_problems.append(prob)

            return {
                'ok': len(matched_problems) == 0,
                'problems': matched_problems,
                'store_problems_count': len(raw_problems),
                'error': None
            }
        except Exception as exc:
            return {'ok': False, 'problems': [], 'store_problems_count': 0, 'error': str(exc)}


def configured_workspace_routes(store_path: Path | str | None, editor_store: Any = None) -> WorkspaceRoutes:
    if not store_path:
        return WorkspaceRoutes(None, None, editor_store)
    store = Path(store_path).resolve()
    repo_root = store.parent
    return WorkspaceRoutes(store, repo_root, editor_store)
