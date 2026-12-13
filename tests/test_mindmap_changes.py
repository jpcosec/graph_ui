"""La pestaña Changes y la sección Integrity proyectan lo que sldb reporta.

Store temporal real (deskops): cadena base <- mid <- top por ``depends_on``
y un ``CodeAnchorDoc`` sobre ``watch`` en ``src/x.py``. Con el store limpio no
hay cambios. Tras editar a mano el título de ``base`` (data_mutation) y el
cuerpo de ``watch`` (ancla changed), Changes lista ambas tarjetas con el
detalle de sldb sin resumir y los dependientes a 1-2 saltos; un stale marcado
por ``mark_document_stale`` también aparece. ``?id=`` (Integrity) filtra al
documento inspeccionado. Solo lectura: ningún archivo del store cambia al
calcularlo (salvo la cache runtime y el wal de sqlite, que la lectura toca).
"""
import hashlib
import json
import subprocess
import sys
import threading
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

_frontends_dir = str(Path(__file__).resolve().parent.parent / 'frontends')
if _frontends_dir not in sys.path:
    sys.path.insert(0, _frontends_dir)
for _mod in list(sys.modules):
    if _mod == 'mindmap' or _mod.startswith('mindmap.'):
        del sys.modules[_mod]

import pytest

import sldb.api as api
from sldb.api.anchors import record_anchor, write_anchor
from sldb.code.runtime import available
from deskops.bootstrap import SLDBBootstrap
from deskops.ops.desk_seed import seed_desk
from deskops.lifecycle import write_lifecycle_graph
from deskops.operations import DeskopsOperations
from mindmap import serve

pytestmark = pytest.mark.skipif(not available(), reason="tree-sitter runtime not installed (extra [code])")

CODE = 'def watch(a):\n    """Watch."""\n    return a\n'


@pytest.fixture
def world(tmp_path):
    root = tmp_path / 'repo'
    root.mkdir()
    subprocess.run(['git', 'init', str(root)], check=True, capture_output=True)
    subprocess.run(['git', '-C', str(root), 'config', 'user.name', 'test'], check=True)
    subprocess.run(['git', '-C', str(root), 'config', 'user.email', 'test@example.com'], check=True)
    (root / '.gitignore').write_text('secrets.env\n', encoding='utf-8')
    assert SLDBBootstrap().init_local_store(root) == 0
    seed_desk(root)
    write_lifecycle_graph(root, seeder=DeskopsOperations(root))
    ops = DeskopsOperations(root)

    def new(title, **kw):
        return ops.create_task_bundle(dict(
            title=title, goal=f'{title} meta', scope='Desk temporal', implementation_path='x',
            validation=['pytest'], done_when='listo', **kw)).task_id

    base = new('Base Title')
    mid = new('Mid Title', depends_on=[base])
    top = new('Top Title', depends_on=[mid])

    (root / 'src').mkdir()
    (root / 'src' / 'x.py').write_text(CODE, encoding='utf-8')
    store = root / '.sldb'
    if not api.is_model_registered(store, 'CodeAnchorDoc'):
        api.add_model(store, 'sldb.models.code_anchor_doc:CodeAnchorDoc')
    block = record_anchor(root, 'code:src/x.py::watch')
    write_anchor(store, str(root), root / 'anchors' / 'watch.md', block, 'watch claim', 'watch')
    yield root, base, mid, top


@pytest.fixture
def server(world):
    root = world[0]
    instance = serve.make_server(0, root / '.sldb')
    thread = threading.Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    yield 'http://127.0.0.1:' + str(instance.server_port)
    instance.shutdown()
    instance.server_close()
    thread.join()


def http_get(server, path):
    try:
        with urlopen(Request(server + path), timeout=60) as response:
            return response.status, json.loads(response.read())
    except HTTPError as exc:
        with exc:
            return exc.code, json.loads(exc.read())


def _by_source(changes, document):
    return {c['source']: c for c in changes if c['document'] == document}


def _snapshot(root):
    state = {}
    for path in sorted(root.rglob('*')):
        rel = path.relative_to(root)
        if rel.parts[0] in ('.git', '.sldb_cache') or '__pycache__' in rel.parts or path.is_dir() or path.is_symlink():
            continue
        # La cache runtime de sldb y el wal/shm de sqlite se tocan al leer (como en
        # _is_cache de las pruebas del lector); el contenido del store no.
        if path.suffix == '.pyc' or path.name.endswith(('-wal', '-shm', '-journal')):
            continue
        state[str(rel)] = hashlib.sha256(path.read_bytes()).hexdigest()
    return state


def test_changes_clean_store_lists_nothing(world, server):
    status, data = http_get(server, '/api/workspace/changes')
    assert status == 200 and data['ok'] is True
    assert data['changes'] == [] and data['stale'] == []
    assert data['source_errors'] == []


def test_changes_after_manual_doc_edit_and_anchor_body_edit(world, server):
    root, base, mid, top = world
    base_id = f'TaskCodeDoc:{base}'
    mid_id = f'TaskCodeDoc:{mid}'
    top_id = f'TaskCodeDoc:{top}'

    base_path = root / 'desk' / 'tasks' / f'{base}.md'
    text = base_path.read_text(encoding='utf-8')
    assert 'Base Title' in text
    base_path.write_text(text.replace('Base Title', 'Base Title Edited', 1), encoding='utf-8')
    x_py = root / 'src' / 'x.py'
    x_py.write_text(CODE.replace('return a', 'return a + 1'), encoding='utf-8')

    # Integrity primero: `store_changes` lee sin abrir el store (no absorbe la edición
    # ni depende del orden de llamadas), así que la petición ve la data_mutation y no
    # escribe nada en el store.
    before = _snapshot(root)
    status, data = http_get(server, f'/api/workspace/changes?id={base_id}')
    assert status == 200 and data['ok'] is True, data
    assert _snapshot(root) == before, 'calcular Changes escribio en el store'
    assert {c['document'] for c in data['changes']} == {base_id}

    cards = _by_source(data['changes'], base_id)
    assert 'data_mutation' in cards, data['changes']
    mutation = cards['data_mutation']['detail']
    assert mutation['export_id'] == base_id and mutation['model'] == 'TaskCodeDoc'
    assert mutation['name'] == base and 'title' in mutation['changed_fields']  # detalle de sldb sin resumir
    dependents = {d['id']: d['depth'] for d in cards['data_mutation']['dependents']}
    assert dependents.get(mid_id) == 1, cards['data_mutation']['dependents']
    assert dependents.get(top_id) == 2, cards['data_mutation']['dependents']

    # Stale con el shard borrado (la puerta pública `mark_document_stale`): el índice
    # compuesto descarta las aristas hacia él como colgantes, pero `store_changes`
    # recupera sus aristas entrantes de los shards, así que la tarjeta lista
    # dependientes a 1 salto en vez de la lista vacía que salía del índice solo.
    # Ya no se espera al Board: deskops calcula las tareas del board desde el
    # store y `create_task_bundle` ya no escribe `Board.md` (campo `tasks`
    # legacy de BoardDoc), así que el shard del Board no tiene arista a `mid`.
    api.mark_document_stale(root / '.sldb', 'TaskCodeDoc', mid)
    status, data = http_get(server, '/api/workspace/changes')
    assert status == 200 and data['ok'] is True, data
    stale_card = _by_source(data['changes'], mid_id).get('stale')
    assert stale_card is not None, data['changes']
    assert stale_card['detail']['stale'] == mid_id
    stale_dependents = {d['id']: d['depth'] for d in stale_card['dependents']}
    assert 'BoardDoc:Board' not in stale_dependents, stale_card['dependents']
    # El TaskCodeDoc que depende de él llega aunque el campo nombre el modelo base
    # (TaskDoc): sldb 6d78b4aa7 reconoce el subtipo en allowed_models.
    assert stale_dependents.get(top_id) == 1, stale_card['dependents']

    anchor_card = _by_source(data['changes'], 'CodeAnchorDoc:watch').get('anchor')
    assert anchor_card is not None, data['changes']
    assert anchor_card['detail']['state'] == 'changed'
    assert anchor_card['detail']['changed'] == ['body']
    assert anchor_card['detail']['ref'] == 'code:src/x.py::watch'
