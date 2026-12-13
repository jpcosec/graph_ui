#!/usr/bin/env python3
"""Parallel standalone server for the Knowledge Workspace (KIMUN / SLDB UI).

Runs independently and in parallel to `frontends/mindmap/serve.py` (default port 8090).
Strictly read-only over the real `.sldb` store, `deskops`, and git repository.

El servicio vive en service.py (catalogo/detalle) con mixins por responsabilidad
(prose.py, changes_service.py, overview_service.py); este modulo es el servidor
HTTP y reexporta los nombres publicos del servicio.
"""
from __future__ import annotations

import errno
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
from typing import Any
from urllib.parse import parse_qs, urlparse

try:
    from .prose import PROSE_FIELD_ORDER, _strip_template_hint
    from .service import CATEGORY_BY_MODEL, WorkspaceService, classify_model_category
except ImportError:  # ejecucion como script: python3 frontends/workspace/serve.py
    from prose import PROSE_FIELD_ORDER, _strip_template_hint
    from service import CATEGORY_BY_MODEL, WorkspaceService, classify_model_category

BACKEND_MODE = os.environ.get('GRAPH_UI_BACKEND', 'local')
WORKSPACE_DIR = Path(__file__).resolve().parent

__all__ = [
    'BACKEND_MODE',
    'CATEGORY_BY_MODEL',
    'PROSE_FIELD_ORDER',
    'WORKSPACE_DIR',
    'WorkspaceHTTPHandler',
    'WorkspaceService',
    '_strip_template_hint',
    'classify_model_category',
    'main',
    'make_server',
]


class WorkspaceHTTPHandler(SimpleHTTPRequestHandler):
    backend_mode = BACKEND_MODE
    workspace_routes = None
    workspace_service = None
    desk_routes = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WORKSPACE_DIR), **kwargs)

    def end_headers(self) -> None:
        self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate, max-age=0')
        super().end_headers()

    def json_response(self, data: Any, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        route = parsed.path
        query = parse_qs(parsed.query)
        if route.startswith('/api/'):
            self._get_api(route, query)
            return
        static_path = Path(self.translate_path(route))
        if route != '/' and not static_path.exists() and '.' not in static_path.name:
            self.path = '/index.html'
        return super().do_GET()

    def _get_api(self, route, query) -> None:
        if self.backend_mode == 'remote':
            self.json_response(
                {'ok': False, 'error': 'Knowledge Workspace paralelo requiere un store local (.sldb).'},
                501,
            )
            return
        from mindmap.workspace_routes import WorkspaceError
        try:
            if route.startswith('/api/desk/'):
                self.desk_routes.dispatch(self, 'GET')
                return
            self.json_response(self._route_api_get(route, query))
        except WorkspaceError as exc:
            self.json_response({'ok': False, 'error': str(exc)}, exc.status)
        except Exception as exc:
            self.json_response({'ok': False, 'error': str(exc)}, 500)

    def _route_api_get(self, route, query):
        """Despacho GET /api/* del workspace paralelo por tabla; desconocida -> WorkspaceError 404."""
        from mindmap.workspace_routes import WorkspaceError
        routes = {
            '/api/workspace/overview': lambda q: self.workspace_service.overview(),
            '/api/workspace/nodes': lambda q: self.workspace_service.catalog(),
            '/api/workspace/node': self._api_node,
            '/api/workers': lambda q: self.workspace_service._read_workers(),
        }
        handler = routes.get(route)
        if handler is None:
            raise WorkspaceError(f'Ruta desconocida: {route}', 404)
        return handler(query)

    def _api_node(self, query):
        from mindmap.workspace_routes import WorkspaceError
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
        return self.workspace_service.node_detail(ident, depth)


def make_server(port: int = 8090, store: Path | str | None = None) -> ThreadingHTTPServer:
    from mindmap.deskops_routes import configured_routes
    from mindmap.workspace_routes import configured_workspace_routes

    selected_store = store or os.environ.get('SLDB_STORE', str(WORKSPACE_DIR.parent.parent / '.sldb'))
    if BACKEND_MODE == 'remote':
        handler = type('ParallelWorkspaceHandler', (WorkspaceHTTPHandler,), {'backend_mode': 'remote'})
        return ThreadingHTTPServer(('127.0.0.1', port), handler)

    from mindmap.persistence import EditorStore
    editor_store = EditorStore(selected_store)
    ws_routes = configured_workspace_routes(selected_store, editor_store)
    d_routes = configured_routes(selected_store, BACKEND_MODE, os.environ.get('DESKOPS_ROOT'))
    ws_service = WorkspaceService(selected_store, ws_routes, d_routes)

    handler = type(
        'ParallelWorkspaceHandler',
        (WorkspaceHTTPHandler,),
        {
            'backend_mode': 'local',
            'editor_store': editor_store,
            'workspace_routes': ws_routes,
            'desk_routes': d_routes,
            'workspace_service': ws_service,
        },
    )
    return ThreadingHTTPServer(('127.0.0.1', port), handler)


def main(argv: list[str] | None = None) -> None:
    from mindmap.serve import import_roots

    argv = sys.argv[1:] if argv is None else argv
    roots, argv = import_roots(argv)
    for root in reversed(roots):
        if root not in sys.path:
            sys.path.insert(0, root)
    port = int(argv[0]) if argv else 8090
    try:
        server = make_server(port)
    except OSError as exc:
        if exc.errno != errno.EADDRINUSE:
            raise
        print(
            f'El puerto {port} ya está en uso. Elige otro: python3 frontends/workspace/serve.py {port + 1}',
            file=sys.stderr,
        )
        raise SystemExit(2)
    store_info = getattr(server.RequestHandlerClass, 'editor_store', None)
    store_str = store_info.store if store_info else 'remote'
    print(f'Knowledge Workspace: http://127.0.0.1:{port}/ · store: {store_str}', flush=True)
    server.serve_forever()


if __name__ == '__main__':
    main()
