"""Board-scoped workflow projection; persistence and gates belong to Deskops/SLDB.

The task view (gates and its revision, the advance guard) is the deskops `task` ViewDoc
read from `sldb serve` (`GET /views/task?id=...`, with ETag) and projected to the
deskops contract by `deskops.surfaces.cli.commands.view.project` in process (deskops CC34);
the actions still go through deskops in process.
"""
import json
from pathlib import Path
from threading import RLock
from urllib.parse import parse_qs, urlparse


"""Board-scoped workflow projection; persistence and gates belong to Deskops/SLDB.

The board and the task (gates, next ritual and its revision, the advance guard) are deskops'
`board` and `task` views (`deskops.operations.interface.view`), and an advance is its
`advance_task` with that revision as `version`: graph_ui projects, deskops decides.
"""

COMPLETE = 'complete'
BOARD_FIELDS = ('id', 'path', 'title', 'status', 'current_node', 'goal')


class DeskError(Exception):
    def __init__(self, message, status=503):
        super().__init__(message)
        self.status = status


def _deskops():
    from deskops.operations import interface
    return interface


class DeskRoutes:
    def __init__(self, root=None, error=None):
        self.root = root
        self.error = error
        self.lock = RLock()

    def _checked_root(self):
        if self.error:
            raise DeskError(self.error)
        if not self.root or not (self.root / 'desk/tasks/Board.md').is_file():
            raise DeskError(f'No existe desk/tasks/Board.md en {self.root}. Configure DESKOPS_ROOT con un desk real.')
        return str(self.root)

    def _view(self, name, task=''):
        interface = _deskops()
        try:
            return interface.view(name, task, root=self._checked_root())
        except (interface.OperationError, LookupError) as exc:
            raise DeskError(str(exc), 404 if name == 'task' else 503) from exc

    def board(self):
        view = self._view('board')
        tasks = [{key: card.get(key, '') for key in BOARD_FIELDS} for column in view['columns'] for card in column['tasks']]
        return {'root': view['root'], 'board': view['board'], 'tasks': tasks, 'errors': view['errors']}

    def detail(self, ident):
        view = self._view('task', ident)
        card = view['task']
        gates, node = card['gates'], card.get('current_node')
        # The view lists no gate out of a non-final node the lifecycle does not cover: say why
        # instead of offering an advance with no condition.
        if not gates and node != COMPLETE:
            raise DeskError('La tarea no declara current_node; gates no disponibles.' if not node
                            else f'Gates no disponibles: el lifecycle no cubre {node}.')
        from deskops import read
        payload = read(self.root, f"{card['id']}")
        entry = {key: card.get(key, '') for key in BOARD_FIELDS}
        # The revision is the version of the deskops task view: the advance guard.
        return {'task': entry, 'payload': payload, 'gates': gates,
                'next': view['next'] or {'next_actions': [], 'advance_when': []}, 'revision': view['revision']}

    def dispatch(self, handler, method):
        route = urlparse(handler.path).path
        try:
            with self.lock:
                if method == 'GET' and route == '/api/desk/board':
                    return handler.json_response(self.board())
                if method == 'GET' and route == '/api/desk/task':
                    return handler.json_response(self.detail(self._task_id(handler)))
                if method != 'POST' or route != '/api/desk/advance':
                    raise DeskError('Ruta de Deskops desconocida.', 404)
                return self._advance(handler)
        except Exception as exc:
            return handler.json_response({'ok': False, 'error': str(exc)}, getattr(exc, 'status', 503))

    @staticmethod
    def _task_id(handler):
        ids = parse_qs(urlparse(handler.path).query).get('id', [])
        if len(ids) != 1 or not ids[0]:
            raise DeskError('Se requiere un id de tarea.', 400)
        return ids[0]

    def _advance(self, handler):
        body = self._read_advance_body(handler)
        interface = _deskops()
        try:
            result = interface.advance_task(body['id'], version=body['revision'], root=self._checked_root())
        except interface.StaleVersion as exc:
            raise DeskError('La tarea o el Board cambió. Actualiza antes de avanzar.', 409) from exc
        except interface.OperationError as exc:
            after = self.detail(body['id'])
            after.update(ok=False, error=str(exc), transition={'progressed': False, 'message': str(exc)})
            return handler.json_response(after, 409)
        after = self.detail(body['id'])
        after['transition'] = {'progressed': True, 'message': f"{body['id']} → {result['current_node']}", **result}
        return handler.json_response(after)

    @staticmethod
    def _read_advance_body(handler):
        origin = handler.headers.get('Origin')
        if origin is not None and origin != 'http://' + handler.headers.get('Host', ''):
            raise DeskError('Origen no permitido.', 403)
        try:
            length = int(handler.headers.get('Content-Length', '0'))
        except ValueError:
            raise DeskError('Content-Length inválido.', 400) from None
        if length <= 0 or length > 8192:
            raise DeskError('El cuerpo debe contener entre 1 y 8192 bytes.', 413)
        if handler.headers.get_content_type() != 'application/json':
            raise DeskError('Se requiere application/json.', 415)
        try:
            body = json.loads(handler.rfile.read(length))
        except (ValueError, UnicodeDecodeError):
            raise DeskError('JSON inválido.', 400) from None
        if not isinstance(body, dict) or set(body) != {'id', 'revision'} or not all(isinstance(body[k], str) and body[k] for k in body):
            raise DeskError('Se requieren únicamente id y revision de tipo texto.', 400)
        return body


def configured_routes(store, backend, configured_root):
    if configured_root:
        root = Path(configured_root).expanduser()
        if not root.is_absolute():
            return DeskRoutes(error='DESKOPS_ROOT debe ser una ruta absoluta.')
        return DeskRoutes(root.resolve())
    if backend == 'remote':
        return DeskRoutes(error='Modo remote: configure DESKOPS_ROOT absoluto para usar Deskops.')
    return DeskRoutes(Path(store).expanduser().resolve().parent)
