"""El inspector del workspace lista los anclajes de código del documento seleccionado.

Store sintético (nunca un desk real): dos ``CodeAnchorDoc`` sobre dos funciones de
``src/x.py``, ambos con el tag ``layer.interface.panel``; el documento ``Note:parent``
lleva el tag padre ``layer.interface`` y por eso los cubre (``anchors_resolve``).
Tras editar el cuerpo de ``other``, su ancla queda ``changed`` —una alerta visible,
no un error— y la de ``free`` sigue ``intact``. ``Note:stray`` no cubre ninguno.
Solo lectura: ni se escriben anclajes ni se toca POST /anchors.
"""
import json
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
from mindmap import serve

pytestmark = pytest.mark.skipif(not available(), reason="tree-sitter runtime not installed (extra [code])")

MODULE = "anchor_inspect_models"
MODELS = '''from pydantic import Field
from sldb import StructuredNLDoc


class Note(StructuredNLDoc):
    __template__ = "---\\ntags: \\u2e22optrev,list\\u2022tags\\u2e25\\n---\\n\\n# \\u2e22rev\\u2022title\\u2e25"
    title: str = Field(description="Title.")
    tags: list[str] = Field(default_factory=list, description="Pointers to categories.")
'''
CODE = 'def free(a):\n    """Free."""\n    return a\n\n\ndef other(b):\n    """Other."""\n    return b\n'


@pytest.fixture
def world(tmp_path):
    sys.modules.pop(MODULE, None)
    root = tmp_path / 'repo'
    (root / 'src').mkdir(parents=True)
    (root / 'src' / 'x.py').write_text(CODE, encoding='utf-8')
    # El pythonpath del servidor es la raíz del repo: el módulo del modelo vive ahí.
    (root / f'{MODULE}.py').write_text(MODELS, encoding='utf-8')
    store = api.init_store(root).store_path
    api.add_model(store, "sldb.models.code_anchor_doc:CodeAnchorDoc")
    api.add_model(store, f"{MODULE}:Note", str(root))
    for symbol in ("free", "other"):
        block = {**record_anchor(root, f"code:src/x.py::{symbol}"), "tags": ["layer.interface.panel"]}
        write_anchor(store, str(root), root / 'anchors' / f'{symbol}.md', block, f'{symbol} claim', symbol)
    api.create_document(store, "Note", root / 'parent.md', {"title": "P", "tags": ["layer.interface"]}, "parent", str(root))
    api.create_document(store, "Note", root / 'stray.md', {"title": "S", "tags": ["layer.other"]}, "stray", str(root))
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


def test_anchors_projection_uses_only_the_public_sldb_api():
    """La proyección de anclajes no importa internos de sldb: ni el paquete de store,
    ni el modelo de la ref de código, ni submódulos de ``sldb.api.anchors`` (solo el
    paquete público). Los nombres prohibidos se arman por partes para que esta prueba
    no los contenga literales."""
    import ast
    src = '\n'.join(f.read_text(encoding='utf-8') for f in sorted((Path(_frontends_dir) / 'mindmap').glob('workspace_*.py')))
    mods = []
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.ImportFrom) and node.module:
            mods.append(node.module)
        elif isinstance(node, ast.Import):
            mods += [a.name for a in node.names]
    banned = [
        '.'.join(('sldb', 'store')),
        '.'.join(('sldb', 'models', 'code_ref')),
        '.'.join(('sldb', 'api', 'anchors')) + '.',
    ]
    offenders = [m for m in mods if any(m == b or m.startswith(b) for b in banned)]
    assert not offenders, (offenders, mods)
    assert 'sldb.api.anchors' in mods


def http_get(server, path):
    try:
        with urlopen(Request(server + path), timeout=30) as response:
            return response.status, json.loads(response.read())
    except HTTPError as exc:
        with exc:
            return exc.code, json.loads(exc.read())


def test_workspace_node_lists_document_code_anchors_with_state_and_coverage(world, server):
    root, _store = world
    # `other` se mueve respecto de lo anclado: changed (alerta). `free` no: intact.
    x_py = root / 'src' / 'x.py'
    x_py.write_text(CODE.replace('return b', 'return b + 1'), encoding='utf-8')

    status, data = http_get(server, '/api/workspace/node?id=Note:parent&depth=1')
    assert status == 200
    assert data['ok'] is True
    anchors_proj = data['projections']['anchors']
    assert anchors_proj['ok'] is True
    by_symbol = {a['symbol']: a for a in anchors_proj['anchors']}
    assert set(by_symbol) == {'free', 'other'}
    assert by_symbol['free']['state'] == 'intact' and by_symbol['free']['level'] == 'ok'
    assert by_symbol['other']['state'] == 'changed' and by_symbol['other']['level'] == 'alert'
    assert by_symbol['other']['changed'] == ['body']
    for anchor in anchors_proj['anchors']:
        assert anchor['source'] == 'src/x.py'
        assert anchor['ref'] == f"code:src/x.py::{anchor['symbol']}"
        assert anchor['document'] == anchor['symbol']
        assert anchor['via'] == 'tag:layer.interface'
    assert anchors_proj['coverage'] == [
        {"source": 'src/x.py', "total": 2, "by_state": {"intact": 1, "changed": 1}}
    ]

    # El propio CodeAnchorDoc se ve a sí mismo directo y, por su tag, el otro ancla.
    status, data = http_get(server, '/api/workspace/node?id=CodeAnchorDoc:free&depth=1')
    assert status == 200
    direct = data['projections']['anchors']['anchors']
    assert [(a['document'], a['state'], a['via']) for a in direct] == [
        ('free', 'intact', 'direct'),
        ('other', 'changed', 'tag:layer.interface.panel'),
    ]

    # Sin anclajes que lo cubran: lista vacía y cobertura vacía, no un error.
    status, data = http_get(server, '/api/workspace/node?id=Note:stray&depth=1')
    assert status == 200
    empty = data['projections']['anchors']
    assert empty['ok'] is True and empty['anchors'] == [] and empty['coverage'] == []
