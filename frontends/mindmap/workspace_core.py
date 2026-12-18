"""Nucleo de las rutas del workspace: constantes, errores, dataclasses y despacho."""

from dataclasses import dataclass
import hashlib
import os
import re
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse
from http.server import BaseHTTPRequestHandler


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


def node_query_params(query: dict[str, Any]) -> tuple[Any, int]:
    """Parametros id/depth de /api/workspace/node: id obligatorio y depth 1 o 2 (default 1)."""
    ident = (query.get('id') or [None])[0]
    depth_str = (query.get('depth') or ['1'])[0]
    if not ident:
        raise WorkspaceError('Parámetro id es obligatorio.', 400)
    try:
        depth = int(depth_str)
        if depth not in (1, 2):
            raise ValueError()
    except ValueError:
        raise WorkspaceError('depth debe ser 1 o 2.', 400) from None
    return ident, depth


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
STORE_NO_ENCONTRADO = 'store_no_encontrado'


def store_error_503(exc: Exception) -> WorkspaceError | None:
    """Traduce el store no encontrado o no preparado de ``sldb.api`` a ``WorkspaceError`` 503.

    sldb los distingue por tipo (``SLDBStoreNotFoundError``, ``SLDBStoreNotPreparedError``,
    subclases de ``SLDBStoreError``). Cualquier otro error devuelve None y el llamador lo propaga.
    """
    from sldb.api import SLDBStoreNotFoundError, SLDBStoreNotPreparedError

    if isinstance(exc, SLDBStoreNotFoundError):
        return WorkspaceError(str(exc), 503, STORE_NO_ENCONTRADO)
    if isinstance(exc, SLDBStoreNotPreparedError):
        return WorkspaceError(str(exc), 503, STORE_NO_PREPARADO)
    return None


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


class CoreMixin:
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
            payload = self._route_get(route, query)
        except WorkspaceError as exc:
            body_out: dict[str, Any] = {'ok': False, 'error': str(exc)}
            if exc.estado:
                body_out['estado'] = exc.estado
            return handler.json_response(body_out, exc.status)
        except Exception as exc:
            return handler.json_response({'ok': False, 'error': str(exc)}, 500)
        return handler.json_response(payload)

    def _route_get(self, route: str, query: dict[str, Any]) -> dict[str, Any]:
        """Despacho GET por tabla ruta -> handler(query); misma validacion que el if/elif previo."""
        routes = {
            '/api/workspace/node': self._get_node,
            '/api/workspace/nodes': lambda q: self.workspace_nodes(),
            '/api/workspace/changes': lambda q: self.workspace_changes((q.get('id') or [None])[0]),
            '/api/workspace/explorer': lambda q: self.workspace_explorer(),
            '/api/workspace/relation-options': self._get_relation_options,
            '/api/workspace/source': self._get_source,
            '/api/workspace/annotations': self._get_annotations,
        }
        handler = routes.get(route)
        if handler is None:
            raise WorkspaceError(f'Ruta desconocida: {route}', 404)
        return handler(query)

    def _get_node(self, query: dict[str, Any]) -> dict[str, Any]:
        ident, depth = node_query_params(query)
        return self.workspace_node(ident, depth)

    def _get_relation_options(self, query: dict[str, Any]) -> dict[str, Any]:
        ident = (query.get('id') or [None])[0]
        if not ident:
            raise WorkspaceError('Parámetro id es obligatorio.', 400)
        return self.workspace_relation_options(ident)

    def _get_source(self, query: dict[str, Any]) -> dict[str, Any]:
        ident = (query.get('id') or [''])[0]
        path_param = (query.get('path') or [''])[0]
        if bool(ident) == bool(path_param):
            raise WorkspaceError('Se requiere exactamente uno de id o path.', 400, 'seleccion_invalida')
        return self.workspace_source(ident, path_param)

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
        routes = {
            '/api/workspace/field': self.workspace_edit_field,
            '/api/workspace/relation': self.workspace_edit_relation,
            '/api/workspace/selection': self.workspace_resolve_selection,
            '/api/workspace/mark': self.workspace_mark_selection,
            '/api/workspace/annotation': self.workspace_create_annotation,
        }
        handler = routes.get(route)
        if handler is None:
            return {'ok': False, 'error': f'Método POST no permitido en {route}.'}, 405
        if not isinstance(body, dict):
            return {'ok': False, 'error': 'Solicitud inválida.'}, 400
        try:
            return handler(body)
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

    def _refresh_editor_store(self) -> None:
        """Re-sweep de la cache runtime del adapter (escrituras de otros procesos)."""
        from sldb.api import SLDBStoreError
        adapter = getattr(self.editor_store, 'adapter', None) if self.editor_store else None
        refresh = getattr(adapter, 'refresh_for_concurrent_sessions', None) if adapter is not None else None
        if not callable(refresh):
            return
        try:
            refresh()
        except SLDBStoreError as exc:
            error = store_error_503(exc)
            if error is not None:
                raise error from exc
            raise

    def _apply_changes(self, changes: list[dict[str, Any]]) -> Any:
        """apply_batch bajo adapter.lock y tras refresh_for_concurrent_sessions, como el guardado."""
        from sldb.api import apply_batch
        adapter = getattr(self.editor_store, 'adapter', None) if self.editor_store else None
        lock = getattr(adapter, 'lock', None) if adapter is not None else None
        import contextlib
        ctx = lock if lock is not None else contextlib.nullcontext()
        with ctx:
            self._refresh_editor_store()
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

    def _pythonpath(self) -> str | None:
        return getattr(self.editor_store, 'pythonpath', None) if self.editor_store else None
