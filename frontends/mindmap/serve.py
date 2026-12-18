#!/usr/bin/env python3
"""Serve the KB editor, SLDB proxy and validated persistence bridge.

Dos modos, elegidos por GRAPH_UI_BACKEND (default 'local'):

- local (intacto): EditorStore en proceso sobre sldb.api y los módulos
  models_service/compilation.
- remote: TODAS las lecturas que sldb serve expone hoy se sirven desde
  ahí (SLDB_URL): /api/schema, /api/graph, /api/edges*, /api/graph/*,
  /api/models, /api/models/detail, /api/lint, /api/health,
  /api/semantic-export y lecturas futuras (/document, /document/ir) sin
  tocar código. Las ESCRITURAS con equivalente en sldb serve también se
  migran: /api/save (los 'changes' viajan a POST /save; la view, estado
  de presentación, se persiste LOCAL en runtime/mindmap-view.json solo si
  el guardado remoto fue exitoso) y /api/models/{fields-add, fields-remove,
  template-edit, validate, promote} → POST homólogo. Los POST
  /api/models/list y /api/models/detail (lecturas) se traducen al GET
  homólogo. La COMPILACIÓN (/api/validate, /api/plan, /api/compile,
  /api/export) NO tiene equivalente en sldb serve y sigue en el proceso
  local incluso en modo remote: responde 501 explícito. Las rutas /sldb/*
  son un proxy pasante en ambos modos.
"""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse
import errno
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

SLDB_UPSTREAM = os.environ.get('SLDB_URL', 'http://127.0.0.1:8787')
BACKEND_MODE = os.environ.get('GRAPH_UI_BACKEND', 'local')
MINDMAP_DIR = Path(__file__).resolve().parent
# Los módulos puros de notación viven en el paquete del editor (frontends/graph-editor/lib/notation/)
# y mindmap los importa por ruta: se sirven bajo /graph-editor/ igual que el resto de estáticos.
GRAPH_EDITOR_DIR = MINDMAP_DIR.parent / 'graph-editor'
VIEW_FILENAME = 'mindmap-view.json'


def view_file():
    """Archivo de vista del editor (presentación; NUNCA va a sldb).

    Misma ubicación que el modo local (SldbAdapter):
    <store>/runtime/mindmap-view.json. En modo remote el store local se
    toma de SLDB_STORE; default: el .sldb de graph_ui.
    """
    store = Path(os.environ.get('SLDB_STORE', str(MINDMAP_DIR.parent.parent / '.sldb')))
    return store / 'runtime' / VIEW_FILENAME


def local_view():
    """Vista local actual + su revision (sha256 del archivo), como en local."""
    path = view_file()
    raw = path.read_bytes() if path.exists() else b'{}'
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f'El archivo de vista está corrupto: {exc}') from exc
    if not isinstance(parsed, dict):
        raise ValueError('El archivo de vista no contiene un objeto JSON.')
    return {'view': parsed, 'revision': hashlib.sha256(raw).hexdigest()}


def write_local_view(view):
    """Persistencia atómica de la vista local (tmp + replace), como SldbAdapter."""
    path = view_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(view, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(path)


class ProxyHandler(SimpleHTTPRequestHandler):
    editor_store = None
    compilation = None
    workspace_routes = None
    backend_mode = BACKEND_MODE
    # Modo local: se reemplaza por persistence.SaveError al construir el handler.
    save_error = Exception

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(MINDMAP_DIR), **kwargs)

    def translate_path(self, path):
        route = urlparse(path).path
        if route.startswith('/graph-editor/'):
            candidate = (GRAPH_EDITOR_DIR / route.removeprefix('/graph-editor/')).resolve()
            if candidate.is_relative_to(GRAPH_EDITOR_DIR.resolve()):
                return str(candidate)
        return super().translate_path(path)

    def json_response(self, data, status=200):
        from mindmap.http_util import send_json_response
        send_json_response(self, data, status, (('Cache-Control', 'no-store'),))

    def _proxy_request(self, method):
        body = self.rfile.read(int(self.headers.get('Content-Length', 0))) if method == 'POST' else None
        req = urllib.request.Request(SLDB_UPSTREAM + self.path[len('/sldb'):], data=body,
            headers={'Content-Type': 'application/json'}, method=method)
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                self.json_response(json.loads(response.read()), response.status)
        except urllib.error.HTTPError as exc:
            self.json_response(json.loads(exc.read()), exc.code)
        except (urllib.error.URLError, TimeoutError) as exc:
            self.json_response({'ok': False, 'error': f'SLDB no responde: {exc}'}, 502)

    def _remote_request(self, req, timeout):
        """Peticion a sldb serve: (JSON, estado) tal cual, o 502 si no responde."""
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                return json.loads(response.read()), response.status
        except urllib.error.HTTPError as exc:
            return json.loads(exc.read()), exc.code
        except (urllib.error.URLError, TimeoutError) as exc:
            return {'ok': False, 'error': f'SLDB no responde: {exc}'}, 502

    def _remote_get(self, path):
        """GET a sldb serve y reenvía el JSON tal cual (proxy transparente)."""
        req = urllib.request.Request(SLDB_UPSTREAM + path, method='GET')
        return self._remote_request(req, 15)

    def _remote_post(self, route, body):
        """POST a sldb serve y reenvía el JSON tal cual (proxy transparente)."""
        data = json.dumps(body).encode()
        req = urllib.request.Request(SLDB_UPSTREAM + route, data=data,
            headers={'Content-Type': 'application/json'}, method='POST')
        return self._remote_request(req, 30)

    def _api_notation_view(self):
        """GET /api/notation/view?spec=<SpecDoc>: el spec dibujado según su notación.

        Lo resuelve sldb (``sldb.api.notations.resolve_view``) sobre el store local; sldb serve
        no tiene equivalente, así que en remote responde 501 explícito.
        """
        if self.backend_mode == 'remote':
            return self.json_response({'ok': False, 'error': 'La vista de notación solo existe en modo local: resolve_view necesita el store en disco.'}, 501)
        spec = (parse_qs(urlparse(self.path).query).get('spec') or [None])[0]
        if not spec:
            return self.json_response({'ok': False, 'error': 'spec es obligatorio'}, 400)
        try:
            self.json_response(self.editor_store.notation_view(spec))
        except self.save_error as exc:
            self.json_response({'ok': False, 'error': str(exc)}, getattr(exc, 'status', 500))

    def _api_notation_export(self):
        """GET /api/notation/export?spec=<SpecDoc>&format=svg|html[&skin=light|dark]: el modo lector
        autocontenido (notation-export.mjs corre exportSvg de G-B1 vía node, con el elkjs vendorizado;
        el HTML envuelve el SVG con zoom/arrastre inline y se abre como file://, sin servidor).
        Solo modo local, como /api/notation/view (resolve_view necesita el store en disco)."""
        if self.backend_mode == 'remote':
            return self.json_response({'ok': False, 'error': 'La exportación de notación solo existe en modo local: resolve_view necesita el store en disco.'}, 501)
        params = self._notation_export_params()
        if params is None:
            return None
        spec, fmt, skin = params
        try:
            view = self.editor_store.notation_view(spec)
        except self.save_error as exc:
            return self.json_response({'ok': False, 'error': str(exc)}, getattr(exc, 'status', 500))
        return self._send_notation_export(spec, fmt, skin, view)

    def _notation_export_params(self):
        """(spec, format, skin) validados; ante un error ya respondio y devuelve None."""
        query = parse_qs(urlparse(self.path).query)
        spec = (query.get('spec') or [None])[0]
        if not spec:
            self.json_response({'ok': False, 'error': 'spec es obligatorio'}, 400)
            return None
        fmt = (query.get('format') or ['html'])[0]
        if fmt not in ('svg', 'html'):
            self.json_response({'ok': False, 'error': 'format debe ser svg o html'}, 400)
            return None
        skin = (query.get('skin') or ['light'])[0]
        if skin not in ('light', 'dark'):
            self.json_response({'ok': False, 'error': 'skin debe ser light o dark'}, 400)
            return None
        return spec, fmt, skin

    def _send_notation_export(self, spec, fmt, skin, view):
        node = shutil.which('node')
        if not node:
            return self.json_response({'ok': False, 'error': 'node no está en el PATH: la exportación corre exportSvg vía node.'}, 501)
        script = GRAPH_EDITOR_DIR / 'lib' / 'notation' / 'notation-export.mjs'
        # El paquete no conoce esta ruta: el elkjs vendorizado se le pasa por
        # NOTATION_ELK_JS, como hace cualquier anfitriona sin node_modules.
        env = {**os.environ, 'NOTATION_ELK_JS': str(MINDMAP_DIR / 'vendor' / 'elk.bundled.js')}
        try:
            proc = subprocess.run([node, str(script), '--format', fmt, '--skin', skin, '--spec', spec],
                                  input=json.dumps(view).encode(), capture_output=True, timeout=60, env=env)
        except (subprocess.TimeoutExpired, OSError) as exc:
            return self.json_response({'ok': False, 'error': f'No se pudo exportar el spec: {exc}'}, 500)
        if proc.returncode != 0:
            detail = proc.stderr.decode(errors='replace').strip()
            return self.json_response({'ok': False, 'error': detail or f'exportSvg salió con {proc.returncode}'}, 500)
        filename = re.sub(r'[^A-Za-z0-9._-]+', '-', spec).strip('-') or 'notacion'
        self.send_response(200)
        self.send_header('Content-Type', 'image/svg+xml; charset=utf-8' if fmt == 'svg' else 'text/html; charset=utf-8')
        self.send_header('Content-Disposition', f'attachment; filename="{filename}.{fmt}"')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(proc.stdout)))
        self.end_headers()
        self.wfile.write(proc.stdout)
        return None

    def _api_views(self, method, body):
        """/api/views*: projection views (mindmap.views_routes), local mode only like notation."""
        if self.backend_mode == 'remote':
            return self.json_response({'ok': False, 'error': 'Las vistas solo existen en modo local: se evalúan sobre un store en disco.'}, 501)
        from mindmap.views_routes import dispatch
        url = urlparse(self.path)
        payload, status = dispatch(method, url.path, parse_qs(url.query), body, self.editor_store.store)
        self.json_response(payload, status)
        return None

    def _api_workers(self):
        """GET /api/workers: agentes vivos, via `deskops runtime workers`.

        El estado de workers NO vive en sldb, asi que esta ruta se resuelve
        siempre localmente, antes del proxy remote de /api/*.

        Se delega en deskops (no en `herdr` directo) porque ahi vive el
        contrato: HerdrProvider.list_agents() ya valida la respuesta de Herdr
        y trata un `agents` ausente como cambio de contrato, no como flota
        vacia. Este handler solo transporta ese JSON al navegador.

        Si deskops falta o falla, se responde 200 con lista vacia y error: la
        GUI debe seguir viva sin el runtime (nunca 500).
        """
        binary = shutil.which('deskops')
        if not binary:
            return self.json_response({'workers': [], 'error': 'deskops no esta instalado.'})
        command = [binary, 'runtime', 'workers', '--format', 'json']
        try:
            proc = subprocess.run(command, capture_output=True, timeout=10)
        except subprocess.TimeoutExpired:
            return self.json_response({'workers': [], 'error': 'deskops runtime workers excedio el timeout de 10s.'})
        except OSError as exc:
            return self.json_response({'workers': [], 'error': f'No se pudo ejecutar deskops: {exc}'})
        if proc.returncode != 0:
            # deskops imprime 'Error: <msg>' en stdout y sale con 1.
            detail = (proc.stdout or proc.stderr).decode(errors='replace').strip()
            return self.json_response({'workers': [], 'error': detail or f'deskops fallo (exit {proc.returncode}).'})
        try:
            payload = json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            return self.json_response({'workers': [], 'error': f'deskops devolvio JSON invalido: {exc}'})
        # Sin default: un 'workers' AUSENTE es un cambio de contrato de
        # deskops, no una flota vacia. Degradar en silencio dejaria la GUI
        # mostrando cero workers como si todo estuviera bien.
        workers = payload.get('workers') if isinstance(payload, dict) else None
        if not isinstance(workers, list):
            return self.json_response({'workers': [], 'error': 'deskops devolvio una estructura inesperada.'})
        # Se reenvia el payload completo, no solo 'workers': deskops tambien
        # emite 'spaces' (agrupado por space, con label y orden de Herdr) y
        # reconstruir el dict aqui lo descartaba, dejando al panel en su
        # fallback de agrupar por id crudo. Validamos 'workers' y dejamos
        # pasar el resto para no tener que editar este handler cada vez que
        # deskops agrega una clave.
        self.json_response(payload)
        return None

    def _remote_graph(self):
        """GET /api/graph en modo remote: documentos de sldb + vista local.

        La vista (positions/collapsed/viewRevision) es estado de presentación
        del editor: vive en runtime/mindmap-view.json del lado local (§3 del
        doc de migración), nunca en el store. La revision real del archivo se
        sirve para que el guard guard-guard de viewRevision funcione igual que
        en modo local.
        """
        payload, status = self._remote_get('/graph')
        if status != 200 or not isinstance(payload, dict):
            return self.json_response(payload, status)
        try:
            payload = {'documents': payload.get('documents', []), **local_view()}
        except (ValueError, OSError) as exc:
            return self.json_response({'ok': False, 'error': str(exc)}, 500)
        self.json_response(payload, 200)
        return None

    def _remote_graph_payload(self):
        """Grafo remoto + vista local, para el contrato {documents, view, revision}.

        Se mezcla en las respuestas de /api/save (éxito y error): el frontend
        usa documents/revision para refrescar la baseline tras guardar o
        tras un 409, igual que en modo local. None si sldb no responde.
        """
        documents, status = self._remote_get('/graph')
        if status != 200 or not isinstance(documents, dict):
            return None
        try:
            return {'documents': documents.get('documents', []), **local_view()}
        except (ValueError, OSError):
            return None

    def _remote_read(self, route):
        """GET /api/* en modo remote: traduce la ruta a la lectura homóloga de
        sldb serve y reenvía el JSON tal cual, incluido el status 404 cuando
        sldb no implementa la ruta.

        Mapeo 1:1: /api/schema -> /schema, /api/edges/node -> /edges/node,
        /api/graph/neighborhood -> /graph/neighborhood, /api/lint -> /lint, ...
        La query string se preserva. Cubre automáticamente cualquier lectura
        futura (/document, /document/ir) sin cambios aquí.
        """
        upstream = route[len('/api'):]
        if not upstream:
            return self.json_response({'ok': False, 'error': 'Ruta desconocida.'}, 404)
        query = urlparse(self.path).query
        payload, status = self._remote_get(upstream + (f'?{query}' if query else ''))
        self.json_response(payload, status)
        return None

    def _read_body_dict(self):
        """Body JSON dict del request: 413 si excede 5MB (devuelve None); ValueError si es invalido."""
        size = int(self.headers.get('Content-Length', 0))
        if size < 0:
            raise ValueError('Content-Length inválido.')
        if size > 5_000_000:
            self.json_response({'ok': False, 'error': 'Solicitud demasiado grande.'}, 413)
            return None
        request = json.loads(self.rfile.read(size))
        if not isinstance(request, dict):
            raise ValueError('Solicitud inválida.')
        return request

    def _read_remote_body(self):
        """Body JSON de un POST en modo remote; mismos guards que modo local.

        En error envía la respuesta (413/400) y devuelve None.
        """
        try:
            return self._read_body_dict()
        except (ValueError, json.JSONDecodeError) as exc:
            self.json_response({'ok': False, 'error': str(exc)}, 400)
            return None

    def _remote_save(self, request):
        """POST /api/save en modo remote: changes → sldb /save; vista → local.

        Se parte la transacción como en modo local (EditorStore.save): los
        'changes' (semántica) viajan al store en POST /save batch; la 'view'
        (presentación) se valida contra la revision local y se persiste en
        runtime/mindmap-view.json SOLO si el guardado remoto fue exitoso. Si
        POST /save falla, la vista NO se escribe.

        Los códigos de sldb se reenvían tal cual (409 conflicto por expected
        stale / doc existente, 422 payload inválido, 500 fallo parcial con
        completed) y el body lleva el grafo refrescado, igual que local.
        """
        changes = request.get('changes')
        view = request.get('view', {})
        if not isinstance(changes, list) or len(changes) > 500:
            return self.json_response({'ok': False, 'error': 'Lista de cambios inválida.'}, 400)
        if not isinstance(view, dict):
            return self.json_response({'ok': False, 'error': 'Vista inválida.'}, 400)
        try:
            current = local_view()
        except (ValueError, OSError) as exc:
            return self.json_response({'ok': False, 'error': str(exc)}, 500)
        if request.get('viewRevision') != current['revision']:
            # Conflicto de revisión de la vista (otra sesión la cambió):
            # igual que local, se responde 409 con el grafo refrescado.
            return self.json_response({'ok': False,
                'error': 'El mapa cambió en otra sesión. Recarga antes de guardar.',
                **(self._remote_graph_payload() or {})}, 409)
        payload, status = self._remote_post('/save', {'changes': changes})
        if status != 200:
            # El guardado remoto falló: NO se escribe la vista. Se reenvía el
            # error de sldb (409/422/500+) con grafo refrescado en el body.
            return self.json_response({**payload, **(self._remote_graph_payload() or {})}, status)
        try:
            write_local_view(view)
        except OSError as exc:
            return self.json_response({'ok': False, 'error': f'No se pudo guardar la vista: {exc}'}, 500)
        merged = self._remote_graph_payload()
        if merged:
            payload.update(merged)
        # {ok, saved, documents, view, revision}: contrato idéntico al local.
        self.json_response(payload, 200)
        return None

    def do_GET(self):
        route = urlparse(self.path).path
        if self._dispatch_get_prefix(route):
            return
        if self.backend_mode == 'remote' and route.startswith('/api/'):
            if route == '/api/graph':
                self._remote_graph()
            else:
                self._remote_read(route)
            return
        if self._get_local_api(route):
            return
        if route.startswith('/sldb/'):
            self._proxy_request('GET')
        else:
            # SPA fallback: a client-side route (/documents/map, /draft/tree,
            # /models/diagram, ...) has no file on disk and its last segment
            # has no extension, so serve the app shell and let router.js
            # resolve it from location.pathname.
            static_path = Path(self.translate_path(route))
            if route != '/' and not static_path.exists() and '.' not in static_path.name:
                self.path = '/index.html'
            super().do_GET()

    def _dispatch_get_prefix(self, route):
        """Rutas GET con prefijo propio (desk, workspace, workers, notación, vistas); True si respondió."""
        if route.startswith('/api/desk/'):
            self.desk_routes.dispatch(self, 'GET')
        elif route.startswith('/api/workspace/'):
            if self.backend_mode == 'remote':
                self.json_response({'ok': False, 'error': 'Workspace multi-proyección no disponible en modo remote.'}, 501)
            else:
                self.workspace_routes.dispatch(self, 'GET')
        elif route == '/api/workers':
            # Se resuelve ANTES del proxy remote: el estado de workers no
            # vive en sldb y no debe reenviarse.
            self._api_workers()
        elif route == '/api/notation/view':
            self._api_notation_view()
        elif route == '/api/notation/export':
            self._api_notation_export()
        elif route == '/api/views' or route.startswith('/api/views/'):
            self._api_views('GET', None)
        else:
            return False
        return True

    def _get_local_api(self, route):
        """Lecturas locales /api/* (schema, graph, document); True si respondió."""
        if route == '/api/schema':
            try:
                self.json_response(self.editor_store.schema())
            except Exception as exc:  # noqa: BLE001  never drop the connection: say what failed
                self.json_response({'ok': False, 'error': f'No se pudo leer el schema del store: {exc}'}, 500)
            return True
        if route == '/api/graph':
            try:
                self.json_response(self.editor_store.graph())
            except Exception as exc:
                self.json_response({'ok': False, 'error': str(exc)}, 500)
            return True
        if route in ('/api/document', '/api/document/ir'):
            self._get_local_document(route)
            return True
        if route.startswith('/api/'):
            self.json_response({'ok': False, 'error': 'Ruta desconocida.'}, 404)
            return True
        return False

    def _get_local_document(self, route):
        # Lectura con IR: misma forma que GET /document de sldb serve
        # ({id, model_name, path, payload, semantic_tags, ir}). En modo
        # remote lo sirve _remote_read; aquí es el equivalente local.
        name = (parse_qs(urlparse(self.path).query).get('id') or [None])[0]
        if not name:
            return self.json_response({'ok': False, 'error': 'id es obligatorio'}, 400)
        try:
            doc = self.editor_store.document_ir(name)
        except self.save_error as exc:
            return self.json_response({'ok': False, 'error': str(exc)}, exc.status)
        body = doc['ir'] if route == '/api/document/ir' else doc
        self.json_response(body)
        return None

    def _origin_allowed(self):
        origin = self.headers.get('Origin')
        return not origin or urlparse(origin).netloc == self.headers.get('Host')

    def _post_workspace(self, route):
        if self.backend_mode == 'remote':
            return self.json_response({'ok': False, 'error': 'La edición del workspace solo existe en modo local.'}, 501)
        if not self._origin_allowed():
            return self.json_response({'ok': False, 'error': 'Origen no permitido.'}, 403)
        if route not in ('/api/workspace/field', '/api/workspace/relation', '/api/workspace/selection', '/api/workspace/mark', '/api/workspace/annotation'):
            return self.json_response({'ok': False, 'error': f'Método POST no permitido en {route}.'}, 405)
        request = self._read_remote_body()
        if request is not None:
            payload, status = self.workspace_routes.handle_post(route, request)
            self.json_response(payload, status)
        return None

    def _post_views(self, route):
        if not self._origin_allowed():
            return self.json_response({'ok': False, 'error': 'Origen no permitido.'}, 403)
        request = self._read_remote_body()
        if request is not None:
            self._api_views('POST', request)
        return None


    def _post_remote(self, route):
        # ── /api/save: changes → POST /save de sldb; vista → local (§3) ──
        if route == '/api/save':
            request = self._read_remote_body()
            if request is not None:
                self._remote_save(request)
            return None
        # ── editor de clases: lecturas traducidas al GET homólogo ──
        if route in ('/api/models/list', '/api/models/detail'):
            return self._post_remote_models_read(route)
        # ── editor de clases: escrituras → POST homólogo de sldb ──
        if route.startswith('/api/models/'):
            return self._post_remote_models_write(route)
        # ── compilación: sin equivalente en sldb, sigue local-only ──
        # (compilation.py + compiler.py + contract.py; §2.3 del doc.)
        if route in ('/api/validate', '/api/plan', '/api/compile', '/api/export'):
            return self.json_response({'ok': False,
                'error': f'Modo remote: {route} no tiene equivalente en sldb serve y sigue en el proceso local (no migrado). Arranca en modo local para usarlo.'}, 501)
        return self.json_response({'ok': False, 'error': 'Ruta desconocida.'}, 404)

    def _post_remote_models_read(self, route):
        request = self._read_remote_body()
        if request is None:
            return None
        if route == '/api/models/list':
            payload, status = self._remote_get('/models')
        else:
            model = request.get('model')
            if not model:
                return self.json_response({'ok': False, 'error': 'model es obligatorio'}, 400)
            payload, status = self._remote_get('/models/detail?model=' + quote(str(model)))
        self.json_response(payload, status)
        return None

    def _post_remote_models_write(self, route):
        action = route.rsplit('/', 1)[-1]
        if action not in ('fields-add', 'fields-remove', 'template-edit', 'validate', 'promote'):
            return self.json_response({'ok': False, 'error': f'Acción desconocida: {action}'}, 400)
        request = self._read_remote_body()
        if request is not None:
            # El class-dialog.js manda las mismas claves que sldb
            # (model, field_name, field_type, description, default,
            # content): reenvío 1:1, respuesta tal cual.
            payload, status = self._remote_post('/models/' + action, request)
            self.json_response(payload, status)
        return None

    def _read_local_request(self):
        """Cuerpo JSON local; None si ya respondio 413. ValueError/TypeError -> 400 en el llamador."""
        return self._read_body_dict()

    def _post_local(self, route):
        # A local write endpoint must not accept cross-origin browser writes.
        if not self._origin_allowed():
            return self.json_response({'ok': False, 'error': 'Origen no permitido.'}, 403)
        try:
            request = self._read_local_request()
            if request is None:
                return None
            if route == '/api/save':
                self.json_response(self.editor_store.save(request))
                return None
            if route.startswith('/api/models/'):
                self._post_local_models(route, request)
                return None
            report, status = self.compilation.run(route.rsplit('/', 1)[1], request)
            self.json_response(report, status)
        except self.save_error as exc:
            if getattr(exc, 'estado', None):
                # store_no_preparado: save no escribió nada y no se vuelve a leer un store
                # sin preparar para adjuntar el grafo; la respuesta lleva el estado (como workspace).
                return self.json_response({'ok': False, 'error': str(exc), 'estado': exc.estado,
                    'completed': exc.completed}, exc.status)
            self.json_response({'ok': False, 'error': str(exc), 'completed': exc.completed,
                **self.editor_store.graph()}, exc.status)
        except (ValueError, KeyError, TypeError) as exc:
            self.json_response({'ok': False, 'error': str(exc)}, 400)
        except (Exception, SystemExit) as exc:
            self.json_response({'ok': False, 'error': str(exc)}, 500)

    def _post_local_models(self, route, request):
        from mindmap.models_service import (FieldAddParams,
            detail as _detail, list_models as _list_models,
            template_edit as _template_edit, fields_add as _fields_add,
            fields_remove as _fields_remove, validate as _validate, promote as _promote)
        action = route.rsplit('/', 1)[-1]
        store = self.editor_store.adapter
        handlers = {
            'detail': lambda: _detail(store, request['model']),
            'list': lambda: {'models': _list_models(store)},
            'template-edit': lambda: _template_edit(store, request['model'], request['content']),
            'fields-add': lambda: _fields_add(store, FieldAddParams(request['model'], request['field_name'],
                request.get('field_type', 'str'), request.get('description', ''), request.get('default', ''))),
            'fields-remove': lambda: _fields_remove(store, request['model'], request['field_name']),
            'validate': lambda: _validate(store, request['model']),
            'promote': lambda: _promote(store, request['model']),
        }
        if action in ('fields-add', 'fields-remove') and not str(request.get('field_name') or '').strip():
            return self.json_response({'ok': False, 'error': 'field_name es obligatorio'}, 400)
        handler = handlers.get(action)
        if handler is None:
            return self.json_response({'ok': False, 'error': f'Acción desconocida: {action}'}, 400)
        self.json_response(handler())
        return None

    def do_POST(self):
        route = urlparse(self.path).path
        if route.startswith('/api/workspace/'):
            return self._post_workspace(route)
        if route.startswith('/api/desk/'):
            return self.desk_routes.dispatch(self, 'POST')
        if route.startswith('/api/views/'):
            return self._post_views(route)
        if route in ('/api/save', '/api/validate', '/api/plan', '/api/compile', '/api/export') or route.startswith('/api/models/'):
            if self.backend_mode == 'remote':
                return self._post_remote(route)
            return self._post_local(route)
        if route.startswith('/sldb/'):
            self._proxy_request('POST')
        else:
            self.json_response({'ok': False, 'error': 'Ruta desconocida.'}, 404)
        return None


def _build_local_handler(store):
    """Arranque de siempre: EditorStore en proceso + compilador.

    Imports diferidos a propósito: solo deben cargarse en modo local; en modo
    remote el servidor arranca sin abrir ningún store.
    """
    from mindmap.persistence import EditorStore, SaveError
    from mindmap.compilation import CompilationService
    backend = EditorStore(store)
    return type('EditorHandler', (ProxyHandler,), {
        'editor_store': backend, 'compilation': CompilationService(backend.adapter),
        'backend_mode': 'local', 'save_error': SaveError})


def make_server(port=8088, store=None):
    from mindmap.deskops_routes import configured_routes
    selected_store = store or os.environ.get('SLDB_STORE', str(MINDMAP_DIR.parent.parent / '.sldb'))
    if BACKEND_MODE == 'remote':
        handler = type('EditorHandler', (ProxyHandler,), {'backend_mode': 'remote'})
    else:
        handler = _build_local_handler(
            store or os.environ.get('SLDB_STORE', str(MINDMAP_DIR.parent.parent / '.sldb')))
    handler.desk_routes = configured_routes(selected_store, BACKEND_MODE, os.environ.get('DESKOPS_ROOT'))
    if BACKEND_MODE != 'remote':  # remote answers /api/workspace/ with 501 and must start without sldb
        from mindmap.workspace_routes import configured_workspace_routes
        handler.workspace_routes = configured_workspace_routes(selected_store, getattr(handler, 'editor_store', None))
    return ThreadingHTTPServer(('127.0.0.1', port), handler)


def import_roots(argv, environ=os.environ):
    """(--pythonpath dirs + SLDB_PYTHONPATH entries, rest of argv): where the store's model
    modules import from when they do not live in an installed package (G1)."""
    roots, rest, args = [], [], list(argv)
    while args:
        arg = args.pop(0)
        if arg == '--pythonpath' and args:
            roots.append(args.pop(0))
        elif arg.startswith('--pythonpath='):
            roots.append(arg.split('=', 1)[1])
        else:
            rest.append(arg)
    roots += [p for p in environ.get('SLDB_PYTHONPATH', '').split(os.pathsep) if p]
    return [str(Path(r).expanduser().resolve()) for r in roots], rest


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    roots, argv = import_roots(argv)
    for root in reversed(roots):
        if root not in sys.path:
            sys.path.insert(0, root)
    if argv and argv[0] in ('-h', '--help'):
        print('uso: graph-ui [--pythonpath RUTA ...] [PUERTO]\n'
              'Sirve graph_ui en http://127.0.0.1:PUERTO/ (8088 por defecto).\n'
              'El store sale de SLDB_STORE.')
        return 0
    if argv and not argv[0].isdigit():
        print(f'graph-ui: puerto inválido {argv[0]!r}; uso: graph-ui [PUERTO] (o --help)', file=sys.stderr)
        raise SystemExit(2)
    port = int(argv[0]) if argv else 8088
    try:
        server = make_server(port)
    except OSError as exc:
        if exc.errno != errno.EADDRINUSE:
            raise
        print(f'El puerto {port} ya está en uso (¿otro serve.py corriendo?). '
              f'Elige otro: python3 frontends/mindmap/serve.py {port + 1}', file=sys.stderr)
        raise SystemExit(2) from None
    if BACKEND_MODE == 'remote':
        print(f'KB Mindmap (remote): http://127.0.0.1:{port}/ · sldb: {SLDB_UPSTREAM}', flush=True)
    else:
        print(f'KB Mindmap: http://127.0.0.1:{port}/ · store: {server.RequestHandlerClass.editor_store.store}', flush=True)
    server.serve_forever()
    return None


if __name__ == '__main__':
    main()
