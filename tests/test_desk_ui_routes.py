"""Real HTTP tests for frontends/desk/serve.py (the deskops UI server).

Each /api/view/* must return exactly what `deskops view` returns for the same
temporary desk; only POST /api/desk/advance writes; the server binds loopback;
the shell loads no external URL.
"""
import json
from pathlib import Path
import re
import subprocess
import sys
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

_frontends_dir = str(Path(__file__).resolve().parent.parent / 'frontends')
if _frontends_dir not in sys.path:
    sys.path.insert(0, _frontends_dir)

pytest.importorskip('deskops.surfaces.cli.commands.view', reason='this deskops has no `deskops view` (deskops UI01)')

import deskops  # noqa: E402
from deskops.ops.bootstrap import SLDBBootstrap  # noqa: E402
from deskops.core.lifecycle import write_lifecycle_graph  # noqa: E402
from deskops.operations import DeskopsOperations  # noqa: E402
from deskops.ops.desk_seed import seed_desk  # noqa: E402
from desk import serve as desk_serve  # noqa: E402
from desk_receipts import accept_activation_receipts  # noqa: E402
from deskops_viewdocs import install_views  # noqa: E402

DESK_DIR = Path(desk_serve.__file__).resolve().parent
MISSING_HERDR = 'herdr-missing-for-tests'


def _git(root, *argv):
    subprocess.run(['git', *argv], cwd=root, check=True, capture_output=True)


def _make_desk(root, titles):
    root.mkdir(parents=True)
    _git(root, 'init', '-q')
    _git(root, 'config', 'user.name', 'test')
    _git(root, 'config', 'user.email', 'test@example.com')
    assert SLDBBootstrap().init_local_store(root) == 0
    seed_desk(root)
    write_lifecycle_graph(root, seeder=DeskopsOperations(root))
    ops = DeskopsOperations(root)
    ids = [ops.create_task_bundle({
        'title': title, 'goal': f'Objetivo de {title}', 'scope': 's', 'implementation_path': 'i',
        'validation': ['pytest'], 'done_when': 'd', 'task_type': 'code',
    }).task_id for title in titles]
    for ident in ids:
        accept_activation_receipts(root, ident)
    install_views(root)
    return ops, ids


@pytest.fixture
def desk_env(tmp_path, monkeypatch):
    monkeypatch.delenv('DESKOPS_ROOT', raising=False)
    root = tmp_path / 'repo'
    ops, ids = _make_desk(root, ['Primera tarea', 'Segunda tarea'])
    assert ops.advance_task(ids[1])[1].progressed
    other = tmp_path / 'other'
    _make_desk(other, ['Tarea del otro desk'])
    (tmp_path / 'nodesk').mkdir()
    # Registry entries are written by deskops (desk/registry/repo-<name>.md, id repo-<name>).
    for name, path in (('main', root), ('other', other), ('nodesk', tmp_path / 'nodesk')):
        ops.create_artifact('artifact.repository', {
            'name': name, 'path': str(path), 'status': 'active', 'description': 'd', 'tags': [],
        })
    return root, other, ids


@pytest.fixture
def server(desk_env):
    root, _, _ = desk_env
    instance = desk_serve.make_server(0, root, herdr=MISSING_HERDR)
    thread = threading.Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    yield instance, f'http://127.0.0.1:{instance.server_port}'
    instance.shutdown()
    instance.server_close()
    thread.join()


def _request(url, method='GET', body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    req = Request(url, data=data, method=method, headers={'Content-Type': 'application/json', **(headers or {})})
    try:
        resp = urlopen(req, timeout=60)
    except HTTPError as exc:
        resp = exc
    with resp:
        raw = resp.read()
        return resp.status, (json.loads(raw) if raw else None)


def _cli_view(root, *argv):
    env_path = str(Path(deskops.__file__).resolve().parent.parent)
    result = subprocess.run(
        [sys.executable, '-m', 'deskops', 'view', *argv, '--root', str(root), '--format', 'json'],
        capture_output=True, text=True, env={**__import__('os').environ, 'PYTHONPATH': env_path},
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_each_view_route_returns_exactly_what_deskops_view_returns(desk_env, server):
    root, _, ids = desk_env
    _, base = server
    for view in ('board', 'drawer', 'inbox'):
        status, data = _request(f'{base}/api/view/{view}')
        assert status == 200
        assert data == _cli_view(root, view)
    status, data = _request(f'{base}/api/view/task?id={ids[0]}')
    assert status == 200
    assert data == _cli_view(root, 'task', ids[0])
    status, data = _request(f'{base}/api/view/agents')
    assert status == 200
    assert data == _cli_view(root, 'agents', '--herdr', MISSING_HERDR)
    assert data['workers'] is None and data['workers_error']


def test_desk_selector_lists_registry_desks_with_a_desk_and_routes_views(desk_env, server):
    root, other, _ = desk_env
    _, base = server
    status, data = _request(f'{base}/api/desks')
    assert status == 200
    assert [(d['id'], d['path'], d['default']) for d in data['desks']] == [
        ('repo-main', str(root), True), ('repo-other', str(other), False)]
    status, board = _request(f'{base}/api/view/board?desk=repo-other')
    assert status == 200 and board == _cli_view(other, 'board')
    status, error = _request(f'{base}/api/view/board?desk=repo-nodesk')
    assert status == 404 and 'repo-nodesk' in error['error']


def test_view_errors_are_visible_with_cause(server):
    _, base = server
    status, data = _request(f'{base}/api/view/task?id=task-no-existe')
    assert status == 404 and 'task-no-existe' in data['error']
    status, data = _request(f'{base}/api/view/task')
    assert status == 400
    status, data = _request(f'{base}/api/view/nope')
    assert status == 404


def test_non_get_methods_are_rejected_except_advance(desk_env, server):
    root, _, ids = desk_env
    _, base = server
    before = (root / 'desk/tasks/Board.md').read_bytes()
    for method in ('POST', 'PUT', 'PATCH', 'DELETE'):
        status, data = _request(f'{base}/api/view/board', method=method, body={})
        assert status == 405, method
    status, _ = _request(f'{base}/api/desk/board', method='POST', body={})
    assert status == 405
    assert (root / 'desk/tasks/Board.md').read_bytes() == before


def test_advance_delegates_to_desk_routes_with_revision_guard(desk_env, server):
    root, _, ids = desk_env
    _, base = server
    _, view = _request(f'{base}/api/view/task?id={ids[0]}')
    status, data = _request(f'{base}/api/desk/advance', 'POST', {'id': ids[0], 'revision': 'stale'})
    assert status == 409 and 'cambió' in data['error']
    status, data = _request(f'{base}/api/desk/advance', 'POST', {'id': ids[0], 'revision': view['revision']})
    assert status == 200 and data['task']['current_node'] == 'ritual-testing'
    task, _ = DeskopsOperations(root).show_task(ids[0])
    assert task.current_node == 'ritual-testing'


def test_board_comes_from_sldb_serve_and_projects_to_deskops_view(desk_env, server):
    """c6: GET /views/board of the desk's sldb serve is run_view's result (`sldb views run`,
    in its own process like the CLI: the process that wrote the store keeps sldb caches that
    give another revision for the same rows), and deskops' projection of it is
    `deskops view board`."""
    from deskops.surfaces.cli.commands.view import project

    root, _, _ = desk_env
    instance, base = server
    url = instance.RequestHandlerClass.views.serves.url(root)
    with urlopen(f'{url}/views/board', timeout=60) as resp:
        etag = resp.headers.get('ETag')
        raw = json.loads(resp.read())
    run = subprocess.run([sys.executable, '-m', 'sldb', 'views', 'run', 'board', '--store', str(root / '.sldb'), '--format', 'json'],
                         capture_output=True, text=True, check=True)
    assert raw == json.loads(run.stdout)
    assert etag == f'"{raw["revision"]}"'
    assert project('board', raw, root) == _cli_view(root, 'board')
    status, data = _request(f'{base}/api/view/board')
    assert status == 200 and data == _cli_view(root, 'board')


def test_advance_with_the_etag_read_before_an_edit_is_409(desk_env, server):
    from deskops.surfaces.cli.main import main as deskops_main

    root, _, ids = desk_env
    _, base = server
    _, view = _request(f'{base}/api/view/task?id={ids[0]}')
    assert deskops_main(['edit', 'task', ids[0], 'goal', 'Objetivo cambiado', '--root', str(root)]) == 0
    status, data = _request(f'{base}/api/desk/advance', 'POST', {'id': ids[0], 'revision': view['revision']})
    assert status == 409 and 'cambió' in data['error']
    assert DeskopsOperations(root).show_task(ids[0])[0].current_node == 'ritual-execution'
    _, fresh = _request(f'{base}/api/view/task?id={ids[0]}')
    assert fresh['revision'] != view['revision'] and fresh['task']['goal'] == 'Objetivo cambiado'
    # With the fresh ETag the guard lets the advance through; the edit changed the task's
    # contract, so its activation receipts are no longer intact and the rule holds it back.
    status, data = _request(f'{base}/api/desk/advance', 'POST', {'id': ids[0], 'revision': fresh['revision']})
    assert status == 409 and 'cambió' not in data['error'] and 'rule-activation' in data['error']


def test_sldb_serve_down_is_a_502_with_its_cause(desk_env):
    import socket

    root, _, _ = desk_env
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    instance = desk_serve.make_server(0, root, herdr=MISSING_HERDR, sldb_url=f'http://127.0.0.1:{port}')
    thread = threading.Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    try:
        status, data = _request(f'http://127.0.0.1:{instance.server_port}/api/view/board')
        assert status == 502 and 'sldb serve' in data['error']
    finally:
        instance.shutdown()
        instance.server_close()
        thread.join()


def test_server_binds_loopback_only(server):
    instance, _ = server
    assert instance.server_address[0] == '127.0.0.1'


def test_vanilla_shell_files_are_gone_and_not_served(server, tmp_path, monkeypatch):
    """El shell vanilla (index.html/app.js/styles.css en frontends/desk) ya no existe:
    ni en disco ni servido; lo único estático es app/dist."""
    _, base = server
    for name in ('index.html', 'app.js', 'board.js', 'task.js', 'drawer.js',
                 'inbox.js', 'agents.js', 'main.js', 'styles.css'):
        assert not (DESK_DIR / name).exists(), name
    dist = tmp_path / 'dist'
    dist.mkdir()
    (dist / 'index.html').write_text('<!doctype html><div id="root">dist astryx</div>\n', encoding='utf-8')
    monkeypatch.setattr(desk_serve, 'DIST_DIR', dist)
    for name in ('app.js', 'board.js', 'task.js', 'drawer.js', 'inbox.js', 'agents.js', 'main.js', 'styles.css'):
        assert _get_text(f'{base}/{name}')[0] == 404, name
    status, _ = _request(f'{base}/serve.py')
    assert status == 404


def test_ui_config_serves_env_bases_with_current_defaults(server, monkeypatch):
    _, base = server
    monkeypatch.delenv('DESK_UI_WORKBENCH_URL', raising=False)
    monkeypatch.delenv('DESK_UI_INSPECT_URL', raising=False)
    status, data = _request(f'{base}/api/config')
    assert status == 200
    assert data == {'workbench_url': 'http://127.0.0.1:5174/', 'inspect_url': 'http://127.0.0.1:8090/'}
    monkeypatch.setenv('DESK_UI_WORKBENCH_URL', 'http://127.0.0.1:9999/wb')
    monkeypatch.setenv('DESK_UI_INSPECT_URL', 'http://127.0.0.1:8888/inspect/')
    status, data = _request(f'{base}/api/config')
    assert status == 200
    assert data == {'workbench_url': 'http://127.0.0.1:9999/wb/', 'inspect_url': 'http://127.0.0.1:8888/inspect/'}
    # Ningún archivo servido lleva las bases horneadas: el único HTML es el
    # de app/dist (fuente en app/index.html, sin URLs externas).
    app_index = (DESK_DIR / 'app' / 'index.html').read_text(encoding='utf-8')
    assert '127.0.0.1:5174' not in app_index and '127.0.0.1:8090' not in app_index
    assert not re.search(r'https?://(?!127\.0\.0\.1|localhost)', app_index)


# ---------------------------------------------------------------- inbox actions (UI05)
@pytest.fixture
def inbox_env(tmp_path, monkeypatch):
    """A desk without registry entries, so `message ack` resolves its identity from the desk."""
    monkeypatch.delenv('DESKOPS_ROOT', raising=False)
    root = tmp_path / 'inbox-desk'
    _make_desk(root, ['Una tarea'])
    instance = desk_serve.make_server(0, root, herdr=MISSING_HERDR)
    thread = threading.Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    yield root, f'http://127.0.0.1:{instance.server_port}'
    instance.shutdown()
    instance.server_close()
    thread.join()


def _send(root, title, body='Cuerpo de la nota.'):
    from deskops.surfaces.cli.main import main as deskops_main

    assert deskops_main(['message', 'send', '--root', str(root), '--title', title, '--kind', 'suggestion', body]) == 0
    return next(p for p in (root / 'desk/inbox').glob('*.md') if p.stem.endswith('-' + title.lower().replace(' ', '-')))


def _note(base, stem):
    _, inbox = _request(f'{base}/api/view/inbox')
    return next(note for note in inbox['notes'] if note['id'] == stem)


def test_inbox_ack_runs_message_ack_with_revision_guard(inbox_env):
    root, base = inbox_env
    path = _send(root, 'Nota para reconocer')
    note = _note(base, path.stem)
    status, data = _request(f'{base}/api/inbox/ack', 'POST', {'note': path.stem, 'revision': 'vieja'})
    assert status == 409 and 'cambió' in data['error']
    assert _note(base, path.stem)['acknowledged'] is False
    status, data = _request(f'{base}/api/inbox/ack', 'POST', {'note': path.stem, 'revision': note['revision']})
    assert status == 200 and data['ok'] is True
    listed = subprocess.run(
        [sys.executable, '-m', 'deskops', 'message', 'list', '--root', str(root), '--format', 'json'],
        capture_output=True, text=True, env={**__import__('os').environ, 'PYTHONPATH': str(Path(deskops.__file__).resolve().parent.parent)},
    )
    entry = next(n for n in json.loads(listed.stdout)['notes'] if n['id'] == path.stem)
    assert entry['status'] == 'closed'
    status, data = _request(f'{base}/api/inbox/ack', 'POST', {'note': path.stem, 'revision': _note(base, path.stem)['revision']})
    assert status == 409 and 'already acknowledged' in data['error']


def test_inbox_promote_runs_promote_inbox_to_drawer_task(inbox_env):
    root, base = inbox_env
    path = _send(root, 'Idea para el drawer')
    note = _note(base, path.stem)
    status, data = _request(f'{base}/api/inbox/promote', 'POST', {'note': path.stem, 'revision': note['revision']})
    assert status == 200, data
    assert not path.exists()
    assert (root / 'desk/drawer/tasks/task-idea-para-el-drawer.md').is_file()
    _, drawer = _request(f'{base}/api/view/drawer')
    assert any(entry['id'] == 'task-idea-para-el-drawer' for entry in drawer['tasks'])


def test_inbox_actions_validate_request(inbox_env):
    root, base = inbox_env
    path = _send(root, 'Nota protegida')
    note = _note(base, path.stem)
    status, _ = _request(f'{base}/api/inbox/ack', 'POST', {'note': 'no-existe', 'revision': 'x'})
    assert status == 404
    status, _ = _request(f'{base}/api/inbox/ack', 'POST', {'note': '../tasks/Board', 'revision': 'x'})
    assert status == 404
    status, _ = _request(f'{base}/api/inbox/ack', 'POST', {'note': path.stem, 'revision': note['revision'], 'extra': 'x'})
    assert status == 400
    status, _ = _request(f'{base}/api/inbox/ack', 'POST', {'note': path.stem, 'revision': note['revision']},
                         headers={'Origin': 'http://evil.example'})
    assert status == 403
    assert _note(base, path.stem)['acknowledged'] is False


def _get_text(url):
    try:
        resp = urlopen(url, timeout=10)
    except HTTPError as exc:
        resp = exc
    with resp:
        return resp.status, resp.read().decode('utf-8', 'replace'), resp.headers.get_content_type()


def test_serve_py_serves_app_dist_in_root_and_assets(server, tmp_path, monkeypatch):
    """Con ``app/dist`` presente, ``/`` y los assets son los de la maqueta Astryx compilada."""
    _, base = server
    dist = tmp_path / 'dist'
    (dist / 'assets').mkdir(parents=True)
    (dist / 'index.html').write_text('<!doctype html><div id="root">dist astryx</div>\n', encoding='utf-8')
    (dist / 'assets' / 'index-abc.js').write_text('console.log("dist");\n', encoding='utf-8')
    (dist / 'assets' / 'index-abc.css').write_text('body{}\n', encoding='utf-8')
    monkeypatch.setattr(desk_serve, 'DIST_DIR', dist)

    status, text, kind = _get_text(f'{base}/')
    assert status == 200 and 'dist astryx' in text and kind == 'text/html'
    status, text, kind = _get_text(f'{base}/assets/index-abc.js')
    assert status == 200 and 'console.log("dist")' in text
    status, text, kind = _get_text(f'{base}/assets/index-abc.css')
    assert status == 200 and kind == 'text/css'
    # Nada fuera de dist, ni el propio serve.py, ni un asset ausente.
    assert _get_text(f'{base}/serve.py')[0] == 404
    assert _get_text(f'{base}/assets/nope.js')[0] == 404
    assert _get_text(f'{base}/%2e%2e/serve.py')[0] == 404


def test_serve_py_without_dist_errors_with_how_to_build_the_app(server, tmp_path, monkeypatch):
    _, base = server
    monkeypatch.setattr(desk_serve, 'DIST_DIR', tmp_path / 'no-existe')
    status, data = _request(f'{base}/')
    assert status == 503
    assert 'npm run build' in data['error'] and 'frontends/desk/app' in data['error']
    status, data = _request(f'{base}/assets/index-abc.js')
    assert status == 503 and 'npm run build' in data['error']


def test_board_over_http_carries_tags_owner_host_for_the_filter(tmp_path, monkeypatch):
    """Desk sintético (init + tareas owner:x / owner:y): el board real que sirve
    serve.py trae tags, owner y host por tarjeta, listos para el FilterBar."""
    monkeypatch.delenv('DESKOPS_ROOT', raising=False)
    root = tmp_path / 'repo'
    root.mkdir()
    _git(root, 'init', '-q')
    _git(root, 'config', 'user.name', 'test')
    _git(root, 'config', 'user.email', 'test@example.com')
    assert SLDBBootstrap().init_local_store(root) == 0
    seed_desk(root)
    write_lifecycle_graph(root, seeder=DeskopsOperations(root))
    ops = DeskopsOperations(root)
    specs = [('De equis', ['owner:x', 'host:local']), ('De ygriega', ['owner:y', 'host:server'])]
    for title, tags in specs:
        task_id = ops.create_task_bundle({
            'title': title, 'goal': f'Objetivo de {title}', 'scope': 's', 'implementation_path': 'i',
            'validation': ['pytest'], 'done_when': 'd', 'task_type': 'code', 'tags': tags,
        }).task_id
        accept_activation_receipts(root, task_id)
    install_views(root)

    instance = desk_serve.make_server(0, root, herdr=MISSING_HERDR)
    thread = threading.Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    try:
        status, board = _request(f'http://127.0.0.1:{instance.server_port}/api/view/board')
    finally:
        instance.shutdown()
        instance.server_close()
        thread.join()
    assert status == 200, board
    cards = {card['title']: card for column in board['columns'] for card in column['tasks']}
    assert cards['De equis']['owner'] == 'x' and cards['De equis']['host'] == 'local'
    assert 'owner:x' in cards['De equis']['tags']
    assert cards['De ygriega']['owner'] == 'y' and cards['De ygriega']['host'] == 'server'
    # El criterio del FilterBar (owner:<n> / host:<m> sobre tags) separa las tarjetas.
    assert [t for t, c in cards.items() if 'owner:x' in (c.get('tags') or [])] == ['De equis']
    assert [t for t, c in cards.items() if 'host:server' in (c.get('tags') or [])] == ['De ygriega']


def test_screens_views_receipts_advance_and_inbox_ack_promote_on_synthetic_desk(inbox_env):
    """Las pantallas Astryx (Tarea/Drawer/Inbox/Fases/Revisión) leen /api/view/* reales:
    sobre un desk sintético (init + tarea con recibos + notas en el inbox) las vistas
    responden, task trae receipts con su contrato exacto, y advance/ack/promote —las
    escrituras que la UI habilita— funcionan con su guarda de revision."""
    root, base = inbox_env
    # Board (también alimenta Fases: counts + phases) y Drawer responden.
    status, board = _request(f'{base}/api/view/board')
    assert status == 200, board
    card = next(card for column in board['columns'] for card in column['tasks'])
    status, drawer = _request(f'{base}/api/view/drawer')
    assert status == 200 and drawer['count'] == len(drawer['tasks'])
    # Tarea/Revisión: receipts con exactamente id/kind/verdict/anchor_state/created_at.
    status, view = _request(f'{base}/api/view/task?id={card["id"]}')
    assert status == 200, view
    assert view['revision']
    receipts = view['task']['receipts']
    assert receipts, 'la tarea sintética debe traer recibos de activación'
    for receipt in receipts:
        assert set(receipt) == {'id', 'kind', 'verdict', 'anchor_state', 'created_at'}
    assert [r['created_at'] for r in receipts] == sorted(r['created_at'] for r in receipts)
    # Avanzar con la revision de la vista (la guarda que usa el botón Avanzar).
    status, stale = _request(f'{base}/api/desk/advance', 'POST', {'id': card['id'], 'revision': 'vieja'})
    assert status == 409 and 'cambió' in stale['error']
    status, advanced = _request(f'{base}/api/desk/advance', 'POST', {'id': card['id'], 'revision': view['revision']})
    assert status == 200, advanced
    assert advanced['task']['current_node'] == 'ritual-testing'
    # Inbox: ack con la revision de la nota; el error de deskops se muestra tal cual.
    path = _send(root, 'Nota de las pantallas')
    note = _note(base, path.stem)
    assert note['revision']
    status, wrong = _request(f'{base}/api/inbox/ack', 'POST', {'note': path.stem, 'revision': 'vieja'})
    assert status == 409 and 'cambió' in wrong['error']
    assert _note(base, path.stem)['acknowledged'] is False
    status, acked = _request(f'{base}/api/inbox/ack', 'POST', {'note': path.stem, 'revision': note['revision']})
    assert status == 200 and acked['ok'] is True and acked['action'] == 'ack'
    assert _note(base, path.stem)['acknowledged'] is True
    # Promote (Pasar al drawer) mueve otra nota y la vista drawer la muestra.
    path2 = _send(root, 'Idea de las pantallas')
    note2 = _note(base, path2.stem)
    status, promoted = _request(f'{base}/api/inbox/promote', 'POST', {'note': path2.stem, 'revision': note2['revision']})
    assert status == 200, promoted
    status, drawer_after = _request(f'{base}/api/view/drawer')
    assert status == 200
    assert any(entry['id'] == 'task-idea-de-las-pantallas' for entry in drawer_after['tasks'])
