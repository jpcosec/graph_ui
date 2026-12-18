"""Real temporary desks and HTTP servers: no service replacements.

The routes project deskops' public operations (`interface.view`, `advance_task`); what the
board lists or when a gate holds is deskops' to test, here only that the routes carry it."""
import json
import subprocess
import threading
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
from deskops import create, init_desk, read
from desk_receipts import accept_activation_receipts
from mindmap import serve
from mindmap.deskops_routes import configured_routes

TASK = {'id': 'task-revisar-contrato-real', 'title': 'Revisar contrato real', 'goal': 'Comprobar rutas',
        'scope': 'Desk temporal', 'implementation_path': 'Operaciones reales', 'validation': ['pytest'],
        'done_when': 'Rutas verificadas', 'task_type': 'task.docs'}


def make_desk(tmp_path, monkeypatch, *, receipts=True):
    monkeypatch.delenv('DESKOPS_ROOT', raising=False)
    monkeypatch.setenv('HOME', str(tmp_path / 'home'))
    root = tmp_path / 'repo'
    root.mkdir(parents=True)
    subprocess.run(['git', 'init', '-q'], cwd=root, check=True)
    init_desk(root)
    create(root, 'TaskDocsDoc', TASK)
    if receipts:
        accept_activation_receipts(root, TASK['id'], 'docs')
    return root, TASK['id']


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


def node_of(root, ident):
    return read(root, ident)['current_node']


def test_board_and_task_carry_the_deskops_views(desk, server):
    root, ident = desk
    status, board = http(server, '/api/desk/board')
    assert status == 200 and board['root'] == str(root) and board['errors'] == []
    assert [t['id'] for t in board['tasks']] == [ident] and board['tasks'][0]['current_node'] == 'ritual-execution'
    status, detail = http(server, '/api/desk/task?id='+ident)
    assert status == 200 and detail['payload']['goal'] == TASK['goal'] and detail['revision']
    assert [g['target'] for g in detail['gates']] == ['ritual-testing'] and detail['next']['next_actions']
    assert http(server, '/api/desk/task?id=task-que-no-existe')[0] == 404
    assert http(server, '/api/desk/task')[0] == 400


def test_real_advance_stale_origin_and_types(desk, server):
    root, ident = desk
    detail = http(server, '/api/desk/task?id='+ident)[1]
    body = {'id': ident, 'revision': detail['revision']}
    for origin in ('https://evil.example', server.replace('http:', 'https:'), 'null'):
        assert http(server, '/api/desk/advance', body, origin)[0] == 403
    assert http(server, '/api/desk/advance', {**body, 'target': 'complete'})[0] == 400
    assert http(server, '/api/desk/advance', {'id': [], 'revision': 'x'})[0] == 400
    assert http(server, '/api/desk/advance', {'id': ident, 'revision': 'x'})[0] == 409
    status, advanced = http(server, '/api/desk/advance', body, server)
    assert status == 200 and advanced['transition']['progressed']
    assert advanced['task']['current_node'] == node_of(root, ident) == 'ritual-testing'
    assert http(server, '/api/desk/advance', body)[0] == 409


def test_serialized_advances_take_one(desk, server):
    root, ident = desk
    body = {'id': ident, 'revision': http(server, '/api/desk/task?id='+ident)[1]['revision']}
    with ThreadPoolExecutor(2) as pool:
        statuses = list(pool.map(lambda _: http(server, '/api/desk/advance', body)[0], range(2)))
    assert sorted(statuses) == [200, 409] and node_of(root, ident) == 'ritual-testing'


def test_a_blocked_advance_is_409_with_the_reason_and_moves_nothing(tmp_path, monkeypatch):
    root, ident = make_desk(tmp_path, monkeypatch, receipts=False)
    with serving(root) as server:
        detail = http(server, '/api/desk/task?id='+ident)[1]
        assert not any(g['holds'] for g in detail['gates'])
        status, blocked = http(server, '/api/desk/advance', {'id': ident, 'revision': detail['revision']})
    assert status == 409 and not blocked['transition']['progressed'] and 'preflight' in blocked['error']
    assert node_of(root, ident) == 'ritual-execution'


def test_configuration(desk):
    root, _ident = desk
    assert configured_routes(root / '.sldb', 'local', None).root == root
    assert 'remote' in configured_routes(None, 'remote', None).error
    assert 'absoluta' in configured_routes(None, 'remote', 'relative').error
    assert configured_routes(None, 'remote', str(root)).root == root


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
