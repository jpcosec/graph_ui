"""Marcar sobre lo que se ve: seleccionar un tramo lo traduce al nodo del AST y ancla ahí.

Repo sintético (nunca un desk real): ``src/x.py`` con una función y un Markdown con
secciones. Resolver una selección de código da ``code:src/x.py::free`` con su cita y
su anotación W3C; marcarla escribe el ``CodeAnchorDoc`` (vía ``sldb.api``) y el
inspector lo muestra ``intact``. Editar la función lo deja ``changed`` y regrabar la
misma selección (mismo ``anchor_path``) lo deja ``intact`` con la cita nueva. Una
selección de texto (Markdown) ancla igual sobre su sección (``<ruta>#<sección>``,
vía sldb): queda ``intact`` en el inspector, editar el párrafo lo deja
``changed`` (también en la vista Changes) y regrabarlo lo deja ``intact``. Las
guardias del workspace corren antes de que sldb lea el archivo.
"""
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
from sldb.code.runtime import available
from mindmap import serve

pytestmark = pytest.mark.skipif(not available(), reason="tree-sitter runtime not installed (extra [code])")

MODULE = "anchor_mark_models"
MODELS = '''from pydantic import Field
from sldb import StructuredNLDoc


class Note(StructuredNLDoc):
    __template__ = "---\\ntags: \\u2e22optrev,list\\u2022tags\\u2e25\\n---\\n\\n# \\u2e22rev\\u2022title\\u2e25"
    title: str = Field(description="Title.")
    tags: list[str] = Field(default_factory=list, description="Pointers to categories.")
'''
CODE = 'def free(a):\n    """Free."""\n    return a\n\n\ndef other(b):\n    """Other."""\n    return b\n'
MARKDOWN = "# Título\n\nIntro.\n\n## Alpha\n\nTexto alpha aquí.\n\n## Gamma\n\nFin.\n"


@pytest.fixture
def world(tmp_path):
    sys.modules.pop(MODULE, None)
    root = tmp_path / 'repo'
    (root / 'src').mkdir(parents=True)
    (root / 'docs').mkdir()
    (root / 'src' / 'x.py').write_text(CODE, encoding='utf-8')
    (root / 'docs' / 'page.md').write_text(MARKDOWN, encoding='utf-8')
    subprocess.run(['git', 'init', '-q', str(root)], check=True)
    # .git/config real (git init) como ruta protegida: nunca se abre ni se devuelve.
    (root / f'{MODULE}.py').write_text(MODELS, encoding='utf-8')
    store = api.init_store(root).store_path
    api.add_model(store, "sldb.models.code_anchor_doc:CodeAnchorDoc")
    api.add_model(store, f"{MODULE}:Note", str(root))
    api.create_document(store, "Note", root / 'parent.md', {"title": "P", "tags": ["layer.interface"]}, "parent", str(root))
    yield root, store
    sys.modules.pop(MODULE, None)
    for name in [m for m in sys.modules if m.startswith("tmpdocs")]:
        del sys.modules[name]


@pytest.fixture
def server(world):
    _root, store = world
    instance = serve.make_server(0, store)
    thread = threading.Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    yield 'http://127.0.0.1:' + str(instance.server_port)
    instance.shutdown()
    instance.server_close()
    thread.join()


def http(method, server, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = Request(server + path, data=data, method=method, headers={'Content-Type': 'application/json'})
    try:
        response = urlopen(req, timeout=60)
    except HTTPError as exc:
        response = exc
    with response:
        return response.status, json.loads(response.read())


def get(server, path):
    return http('GET', server, path)


def post(server, path, body):
    return http('POST', server, path, body)


def _sel(text, needle):
    start = text.index(needle)
    return {"start_offset": start, "end_offset": start + len(needle)}


def test_selection_resolves_code_and_markdown_to_their_nodes(world, server):
    _root, _store = world
    status, data = post(server, '/api/workspace/selection', {'path': 'src/x.py', 'selection': _sel(CODE, 'return a')})
    assert status == 200, data
    assert data['ok'] is True and data['ref'] == 'code:src/x.py::free'
    assert data['kind'] == 'function' and data['quote'] == 'return a'
    assert [c['ref'] for c in data['containers']] == ['code:src/x.py::']
    selectors = data['annotation']['target']['selector']
    assert selectors[0]['type'] == 'TextQuoteSelector' and selectors[0]['exact'] == 'return a'
    assert selectors[1]['type'] == 'FragmentSelector'

    status, md = post(server, '/api/workspace/selection', {'path': 'docs/page.md', 'selection': _sel(MARKDOWN, 'Texto alpha')})
    assert status == 200, md
    assert md['ref'] == 'docs/page.md#Alpha' and md['kind'] == 'section' and md['quote'] == 'Texto alpha'


def test_mark_code_anchor_is_visible_intact_in_the_inspector(world, server):
    _root, _store = world
    status, data = post(server, '/api/workspace/mark', {
        'path': 'src/x.py', 'selection': _sel(CODE, 'return a'),
        'claim': 'free devuelve lo que recibe', 'name': 'free-a', 'tags': ['layer.interface.panel'],
    })
    assert status == 200, data
    assert data['name'] == 'free-a' and data['ref'] == 'code:src/x.py::free'
    assert data['state'] == 'intact' and data['quote'] == 'return a'
    assert data['annotation']['target']['source'] == 'src/x.py'

    # El propio CodeAnchorDoc lo ve directo e intacto en el inspector.
    status, node = get(server, '/api/workspace/node?id=CodeAnchorDoc:free-a&depth=1')
    assert status == 200, node
    anchors = node['projections']['anchors']['anchors']
    assert [(a['document'], a['ref'], a['state']) for a in anchors] == [('free-a', 'code:src/x.py::free', 'intact')]
    # Y un documento cubierto por su tag padre también.
    status, parent = get(server, '/api/workspace/node?id=Note:parent&depth=1')
    assert status == 200, parent
    assert [a['document'] for a in parent['projections']['anchors']['anchors']] == ['free-a']


def test_edit_marks_changed_and_rerecording_the_selection_restores_intact(world, server):
    root, _store = world
    body = {'path': 'src/x.py', 'selection': _sel(CODE, 'return a'), 'claim': 'free devuelve lo que recibe', 'name': 'free-a'}
    status, data = post(server, '/api/workspace/mark', body)
    assert status == 200, data
    anchor_path = data['path']

    edited = CODE.replace('return a', 'return a + 1')
    (root / 'src' / 'x.py').write_text(edited, encoding='utf-8')
    status, node = get(server, '/api/workspace/node?id=CodeAnchorDoc:free-a&depth=1')
    assert status == 200, node
    [anchor] = node['projections']['anchors']['anchors']
    assert anchor['state'] == 'changed' and anchor['changed'] == ['body']

    status, data = post(server, '/api/workspace/mark', {
        'path': 'src/x.py', 'selection': _sel(edited, 'return a + 1'),
        'claim': 'free devuelve lo que recibe', 'name': 'free-a', 'anchor_path': anchor_path,
    })
    assert status == 200, data
    assert data['state'] == 'intact' and data['quote'] == 'return a + 1'

    status, node = get(server, '/api/workspace/node?id=CodeAnchorDoc:free-a&depth=1')
    assert status == 200, node
    [anchor] = node['projections']['anchors']['anchors']
    assert anchor['state'] == 'intact'
    payload = node['projections']['document']['payload']
    assert payload['selection']['quote'] == 'return a + 1'
    assert payload['annotation']['target']['selector'][0]['exact'] == 'return a + 1'


def test_mark_markdown_anchors_its_section_intact_changed_and_rerecorded(world, server):
    root, _store = world
    status, data = post(server, '/api/workspace/mark', {
        'path': 'docs/page.md', 'selection': _sel(MARKDOWN, 'Texto alpha'),
        'claim': 'alpha dice algo', 'name': 'alpha-a', 'tags': ['layer.interface.panel'],
    })
    assert status == 200, data
    assert data['name'] == 'alpha-a' and data['ref'] == 'docs/page.md#Alpha'
    assert data['state'] == 'intact' and data['quote'] == 'Texto alpha'
    assert data['annotation']['target']['source'] == 'docs/page.md'
    anchor_path = data['path']

    # El inspector lo muestra intacto sobre su sección, directo y por el tag padre.
    status, node = get(server, '/api/workspace/node?id=CodeAnchorDoc:alpha-a&depth=1')
    assert status == 200, node
    anchors = node['projections']['anchors']['anchors']
    assert [(a['document'], a['ref'], a['source'], a['state'], a['via']) for a in anchors] == [
        ('alpha-a', 'docs/page.md#Alpha', 'docs/page.md', 'intact', 'direct')]
    assert node['projections']['anchors']['coverage'] == [
        {'source': 'docs/page.md', 'total': 1, 'by_state': {'intact': 1}}]
    status, parent = get(server, '/api/workspace/node?id=Note:parent&depth=1')
    assert status == 200, parent
    assert [(a['document'], a['state']) for a in parent['projections']['anchors']['anchors']] == [('alpha-a', 'intact')]

    # Editar el párrafo lo deja changed en el inspector y en la vista Changes.
    edited = MARKDOWN.replace('Texto alpha aquí.', 'Texto alpha editado.')
    (root / 'docs' / 'page.md').write_text(edited, encoding='utf-8')
    status, node = get(server, '/api/workspace/node?id=CodeAnchorDoc:alpha-a&depth=1')
    assert status == 200, node
    [anchor] = node['projections']['anchors']['anchors']
    assert anchor['state'] == 'changed' and anchor['changed'] == ['body']
    status, changes = get(server, '/api/workspace/changes?id=CodeAnchorDoc:alpha-a')
    assert status == 200, changes
    [card] = [c for c in changes['changes'] if c['source'] == 'anchor']
    assert card['document'] == 'CodeAnchorDoc:alpha-a'
    assert card['detail']['ref'] == 'docs/page.md#Alpha' and card['detail']['state'] == 'changed'

    # Regrabar la misma selección (mismo anchor_path) lo deja intact con la cita nueva.
    status, data = post(server, '/api/workspace/mark', {
        'path': 'docs/page.md', 'selection': _sel(edited, 'Texto alpha editado'),
        'claim': 'alpha dice algo', 'name': 'alpha-a', 'anchor_path': anchor_path,
    })
    assert status == 200, data
    assert data['state'] == 'intact' and data['quote'] == 'Texto alpha editado'
    status, node = get(server, '/api/workspace/node?id=CodeAnchorDoc:alpha-a&depth=1')
    assert status == 200, node
    [anchor] = node['projections']['anchors']['anchors']
    assert anchor['state'] == 'intact'
    payload = node['projections']['document']['payload']
    assert payload['selection']['quote'] == 'Texto alpha editado'


def test_guards_and_validation_run_before_anything(world, server):
    _root, _store = world
    sel = _sel(CODE, 'return a')
    # Fuera del repo y ruta protegida: la guardia del workspace responde, sin abrir.
    status, data = post(server, '/api/workspace/mark', {'path': '../fuera.py', 'selection': sel, 'claim': 'x'})
    assert status == 403 and data['estado'] == 'fuera_del_repo', data
    status, data = post(server, '/api/workspace/selection', {'path': '.git/config', 'selection': sel})
    assert status == 403 and data['estado'] == 'protegido', data
    assert 'secreto' not in json.dumps(data)
    # Inexistente, sin claim y selección inválida.
    assert post(server, '/api/workspace/selection', {'path': 'src/no.py', 'selection': sel})[0] == 404
    assert post(server, '/api/workspace/mark', {'path': 'src/x.py', 'selection': sel})[0] == 400
    status, data = post(server, '/api/workspace/selection', {'path': 'src/x.py', 'selection': {'start_offset': 99999, 'end_offset': 100000}})
    assert status == 400, data
