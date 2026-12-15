"""Real temporary desks and HTTP servers: no service replacements."""
import json
import threading
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
from deskops.core import doc_access
from deskops.ops.bootstrap import SLDBBootstrap
from deskops.core.lifecycle import write_lifecycle_graph
from deskops.core.models import BoardDoc, TaskDoc
from deskops.operations import DeskopsOperations
from deskops.ops.desk_seed import seed_desk
from desk_receipts import accept_activation_receipts
from deskops_viewdocs import install_views
from mindmap import serve
from mindmap.deskops_routes import configured_routes


def make_desk(tmp_path, monkeypatch, *, lifecycle=True):
    monkeypatch.delenv('DESKOPS_ROOT', raising=False)
    root = tmp_path / 'repo'
    root.mkdir(parents=True)
    assert SLDBBootstrap().init_local_store(root) == 0
    seed_desk(root)
    if lifecycle:
        write_lifecycle_graph(root, seeder=DeskopsOperations(root))
    ops = DeskopsOperations(root)
    task = ops.create_task_bundle({'title': 'Revisar contrato real', 'goal': 'Comprobar rutas', 'scope': 'Desk temporal', 'implementation_path': 'Operaciones reales', 'validation': ['pytest'], 'done_when': 'Rutas verificadas'}).task_id
    if lifecycle:
        accept_activation_receipts(root, task)
    install_views(root)
    return root, ops, task


@contextmanager
def serving(root):
    instance = serve.make_server(0, root / '.sldb')
    thread = threading.Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    try:
        yield 'http://127.0.0.1:' + str(instance.server_port)
    finally:
        instance.shutdown()
        instance.server_close()
        thread.join()


@pytest.fixture
def desk(tmp_path, monkeypatch):
    return make_desk(tmp_path, monkeypatch)


@pytest.fixture
def server(desk):
    with serving(desk[0]) as address:
        yield address


def advance_to(ops, ident, node):
    """Move the task along the lifecycle with deskops itself until it reaches ``node``.

    The lifecycle fields (current_node, history, status) are deskops' to write: the
    TaskDoc validator rejects a current_node without the history that leads to it."""
    while ops.show_task(ident)[0].current_node != node:
        _, transition = ops.advance_task(ident)
        assert transition.progressed, transition


def http(server, path, body=None, origin=None):
    headers = {'Content-Type': 'application/json'}
    if origin is not None:
        headers['Origin'] = origin
    request = Request(server+path, data=None if body is None else json.dumps(body).encode(), headers=headers)
    try:
        response = urlopen(request, timeout=30)
    except HTTPError as exc:
        response = exc
    with response:
        return response.status, json.loads(response.read())


def edit_board(root, ops, refs):
    path = root / 'desk/tasks/Board.md'
    payload = doc_access.read_doc(path, BoardDoc)
    payload['tasks'] = refs
    doc_access.write_doc(ops.root, path, BoardDoc, payload)


def test_board_routing_errors_empty_and_orphans(desk, server):
    root, ops, ident = desk
    status, board = http(server, '/api/desk/board')
    assert status == 200 and board['root'] == str(root)
    assert [t['id'] for t in board['tasks']] == [ident]
    # Deskops computa el Board desde los archivos task-*.md (board_task_refs): la
    # lista legacy del BoardDoc ya no enruta; una referencia muerta se descarta.
    edit_board(root, ops, ['desk/tasks/missing.md', '../outside.md'])
    status, board = http(server, '/api/desk/board')
    assert status == 200 and [t['id'] for t in board['tasks']] == [ident] and board['errors'] == []
    assert http(server, '/api/desk/task?id='+ident)[0] == 200
    # El error real es un archivo computable que no lee como TaskDoc.
    broken = root / 'desk/tasks/task-roto.md'
    broken.write_text('# Roto\n\nsin frontmatter\n')
    status, board = http(server, '/api/desk/board')
    assert [t['id'] for t in board['tasks']] == [ident]
    assert len(board['errors']) == 1 and 'task-roto.md' in board['errors'][0]['reference']
    broken.unlink()
    # Vacío real: sin archivos task-*.md no hay tareas ruteadas.
    (root / f'desk/tasks/{ident}.md').rename(root / f'desk/tasks/{ident}.md.hidden')
    assert http(server, '/api/desk/board')[1]['errors'] == []
    assert http(server, '/api/desk/board')[1]['tasks'] == []
    assert http(server, '/api/desk/task?id='+ident)[0] == 404


def test_real_advance_stale_origin_and_types(desk, server):
    root, ops, ident = desk
    status, detail = http(server, '/api/desk/task?id='+ident)
    assert status == 200 and detail['gates'] and detail['next']['next_actions']
    body = {'id': ident, 'revision': detail['revision']}
    for origin in ('https://evil.example', server.replace('http:', 'https:'), 'null'):
        assert http(server, '/api/desk/advance', body, origin)[0] == 403
    assert http(server, '/api/desk/advance', {**body, 'target': 'complete'})[0] == 400
    assert http(server, '/api/desk/advance', {'id': [], 'revision': 'x'})[0] == 400
    assert http(server, '/api/desk/advance', {'id': ident, 'revision': 'x'})[0] == 409
    status, advanced = http(server, '/api/desk/advance', body, server)
    assert status == 200 and advanced['transition']['progressed']
    assert advanced['task']['current_node'] != detail['task']['current_node']
    assert ops.show_task(ident)[0].current_node == advanced['task']['current_node']
    assert http(server, '/api/desk/advance', body)[0] == 409


def test_serialized_advances_and_board_revision(desk, server):
    root, ops, ident = desk
    detail = http(server, '/api/desk/task?id='+ident)[1]
    body = {'id': ident, 'revision': detail['revision']}
    with ThreadPoolExecutor(2) as pool:
        statuses = list(pool.map(lambda _: http(server, '/api/desk/advance', body)[0], range(2)))
    assert sorted(statuses) == [200, 409]
    detail = http(server, '/api/desk/task?id='+ident)[1]
    path = root / 'desk/tasks/Board.md'
    payload = doc_access.read_doc(path, BoardDoc)
    payload['notes'] = 'Cambio concurrente del Board'
    doc_access.write_doc(ops.root, path, BoardDoc, payload)
    assert http(server, '/api/desk/advance', {'id': ident, 'revision': detail['revision']})[0] == 409


def test_blocked_and_missing_lifecycle(desk, server, tmp_path, monkeypatch):
    root, ops, ident = desk
    path = root / f'desk/tasks/{ident}.md'
    advance_to(ops, ident, 'ritual-testing')
    payload = doc_access.read_doc(path, TaskDoc)
    payload['validation'] = []
    doc_access.write_doc(ops.root, path, TaskDoc, payload)
    detail = http(server, '/api/desk/task?id='+ident)[1]
    assert not any(g['holds'] for g in detail['gates'])
    status, blocked = http(server, '/api/desk/advance', {'id':ident,'revision':detail['revision']})
    assert status == 409 and blocked['transition']['blocked']
    # A desk whose store holds no lifecycle graph (seeded, never written): the task sits
    # at the entry node, a valid state, and no transition leaves it.
    bare_root, _, bare = make_desk(tmp_path / 'bare', monkeypatch, lifecycle=False)
    with serving(bare_root) as bare_server:
        status, error = http(bare_server, '/api/desk/task?id='+bare)
    assert status == 503 and error['error']


def test_duplicate_routes_and_configuration(desk, server):
    root, ops, ident = desk
    # La lista legacy duplicada ya no manda: el Board computado deduplica por archivo.
    edit_board(root, ops, [f'desk/tasks/{ident}.md'] * 2)
    assert [t['id'] for t in http(server, '/api/desk/board')[1]['tasks']] == [ident]
    assert http(server, '/api/desk/task?id='+ident)[0] == 200
    assert configured_routes(root / '.sldb', 'local', None).root == root
    assert 'remote' in configured_routes(None, 'remote', None).error
    assert 'absoluta' in configured_routes(None, 'remote', 'relative').error
    assert configured_routes(None, 'remote', str(root)).root == root


def test_terminal_cannot_close_and_path_escape(desk, server, tmp_path):
    root, ops, ident = desk
    path = root / f'desk/tasks/{ident}.md'
    advance_to(ops, ident, 'ritual-closeout')
    detail = http(server, '/api/desk/task?id='+ident)[1]
    status, result = http(server, '/api/desk/advance', {'id': ident, 'revision': detail['revision']})
    assert status == 409
    assert ops.show_task(ident)[0].current_node == 'ritual-closeout'
    external = tmp_path / 'external.md'
    external.write_bytes(path.read_bytes())
    # Un task-* que es un enlace fuera del desk no se enruta: el Board computado
    # resuelve el destino y lo descarta, y la tarea real sigue ruteada.
    link = root / 'desk/tasks/task-escape.md'
    link.symlink_to(external)
    edit_board(root, ops, ['desk/tasks/task-escape.md'])
    board = http(server, '/api/desk/board')[1]
    assert [t['id'] for t in board['tasks']] == [ident] and board['errors'] == []


def test_remote_without_root_is_explicit_http_error(monkeypatch):
    monkeypatch.delenv('DESKOPS_ROOT', raising=False)
    monkeypatch.setattr(serve, 'BACKEND_MODE', 'remote')
    instance = serve.make_server(0)
    thread = threading.Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    try:
        address = 'http://127.0.0.1:' + str(instance.server_port)
        status, payload = http(address, '/api/desk/board')
        assert status == 503 and 'DESKOPS_ROOT' in payload['error']
        assert http(address, '/api/desk/unknown')[0] == 404
    finally:
        instance.shutdown()
        instance.server_close()
        thread.join()
