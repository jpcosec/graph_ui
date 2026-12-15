"""Edición contextual de campos y relaciones del workspace, con control de concurrencia.

Sin mocks: store sldb real (fixtures de deskops), servidor HTTP real y Chromium no hace
falta aquí (el e2e vive en tests/e2e_mindmap_workspace.py).
"""
import hashlib
import json
import subprocess
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
from deskops.core import doc_access
from deskops.ops.bootstrap import SLDBBootstrap
from deskops.ops.desk_seed import seed_desk
from deskops.core.lifecycle import write_lifecycle_graph
from deskops.core.models import PillDoc, TaskCodeDoc
from deskops.operations import DeskopsOperations
from mindmap import serve


@pytest.fixture
def test_env(tmp_path, monkeypatch):
    monkeypatch.delenv('DESKOPS_ROOT', raising=False)
    root = tmp_path / 'repo'
    root.mkdir()
    subprocess.run(['git', 'init', str(root)], check=True, capture_output=True)
    subprocess.run(['git', '-C', str(root), 'config', 'user.name', 'test'], check=True)
    subprocess.run(['git', '-C', str(root), 'config', 'user.email', 'test@example.com'], check=True)
    assert SLDBBootstrap().init_local_store(root) == 0
    seed_desk(root)
    write_lifecycle_graph(root, seeder=DeskopsOperations(root))
    ops = DeskopsOperations(root)
    task_c = ops.create_task_bundle({
        'title': 'Tarea C', 'goal': 'Tercero', 'scope': 'Desk temporal', 'implementation_path': 'C',
        'validation': ['pytest'], 'done_when': 'C listo'}).task_id
    task_b = ops.create_task_bundle({
        'title': 'Tarea B', 'goal': 'Segundo', 'scope': 'Desk temporal', 'implementation_path': 'B',
        'validation': ['pytest'], 'done_when': 'B listo', 'depends_on': [task_c]}).task_id
    task_a = ops.create_task_bundle({
        'title': 'Tarea A', 'goal': 'Primero', 'scope': 'Desk temporal', 'implementation_path': 'A',
        'validation': ['pytest'], 'done_when': 'A listo', 'depends_on': [task_b]}).task_id
    # homónimo PillDoc con el mismo id que task_a (no debe cruzarse)
    pill_path = root / 'desk' / 'contexts' / f'{task_a}.md'
    doc_access.write_new_doc(ops.root, pill_path, PillDoc, {
        'id': task_a, 'title': 'Pill homónima', 'tags': ['workspace:desk'],
        'what': 'Definicion', 'why': 'Justificacion', 'when': 'Siempre',
        'where': 'Todo el repositorio', 'how': 'Aplicar reglas', 'how_not': 'No omitir',
    })
    doc_access.track_created_document(ops.root, PillDoc, pill_path, task_a)
    return root, ops, task_a, task_b, task_c


@pytest.fixture
def server(test_env):
    root = test_env[0]
    instance = serve.make_server(0, root / '.sldb')
    thread = threading.Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    yield 'http://127.0.0.1:' + str(instance.server_port)
    instance.shutdown()
    instance.server_close()
    thread.join()


def http(method, server, path, body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    req = Request(server + path, data=data, method=method,
                  headers={'Content-Type': 'application/json', **(headers or {})})
    try:
        response = urlopen(req, timeout=60)
    except HTTPError as exc:
        response = exc
    with response:
        return response.status, json.loads(response.read())


def get(server, path):
    return http('GET', server, path)


def post(server, path, body, headers=None):
    return http('POST', server, path, body, headers)


def source_revision(server, ident):
    status, data = get(server, f'/api/workspace/source?id={ident}')
    assert status == 200, data
    return data['revision'], data


def view_bytes(root):
    path = root / '.sldb' / 'runtime' / 'mindmap-view.json'
    return path.read_bytes() if path.exists() else None


def sentinel_view(root):
    path = root / '.sldb' / 'runtime' / 'mindmap-view.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'{"sentinel": true}\n')
    return view_bytes(root)


def test_edit_field_persists_and_survives_new_server(test_env, server):
    root, _ops, task_a, _b, _c = test_env
    before_view = sentinel_view(root)
    revision, _src = source_revision(server, f'TaskCodeDoc:{task_a}')
    status, data = post(server, '/api/workspace/field', {
        'id': f'TaskCodeDoc:{task_a}', 'field_path': 'title',
        'value': 'Tarea A editada', 'op': 'set', 'revision': revision,
    })
    assert status == 200, data
    assert data['ok'] is True and data['revision'] and data['revision'] != revision
    assert data['content_hash']
    assert 'Tarea A editada' in (root / 'desk' / 'tasks' / f'{task_a}.md').read_text(encoding='utf-8')
    assert view_bytes(root) == before_view
    # un servidor nuevo sobre el mismo store ve el valor persistido
    instance = serve.make_server(0, root / '.sldb')
    thread = threading.Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    try:
        status, node = get(f'http://127.0.0.1:{instance.server_port}', f'/api/workspace/node?id=TaskDoc:{task_a}')
        assert status == 200, node
        assert node['projections']['document']['payload']['title'] == 'Tarea A editada'
    finally:
        instance.shutdown()
        instance.server_close()
        thread.join()


def test_edit_field_remove_and_invalid(test_env, server):
    root, _ops, task_a, _b, _c = test_env
    revision, _ = source_revision(server, f'TaskCodeDoc:{task_a}')
    status, data = post(server, '/api/workspace/field', {
        'id': f'TaskCodeDoc:{task_a}', 'field_path': 'summary',
        'value': 'Resumen centinela', 'op': 'set', 'revision': revision})
    assert status == 200, data
    revision = data['revision']
    status, data = post(server, '/api/workspace/field', {
        'id': f'TaskCodeDoc:{task_a}', 'field_path': 'summary',
        'op': 'remove', 'revision': revision})
    assert status == 200, data
    assert 'Resumen centinela' not in (root / 'desk' / 'tasks' / f'{task_a}.md').read_text(encoding='utf-8')
    # sin revision -> 400; op invalida -> 400; ruta no editable -> 405
    status, _ = post(server, '/api/workspace/field', {
        'id': f'TaskCodeDoc:{task_a}', 'field_path': 'title', 'value': 'x', 'op': 'set'})
    assert status == 400
    status, _ = post(server, '/api/workspace/source', {})
    assert status == 405


def test_stale_revision_409_without_touching_file(test_env, server):
    root, _ops, task_a, _b, _c = test_env
    before_view = sentinel_view(root)
    revision, _ = source_revision(server, f'TaskCodeDoc:{task_a}')
    path = root / 'desk' / 'tasks' / f'{task_a}.md'
    payload = doc_access.read_doc(path, TaskCodeDoc)
    payload['title'] = 'Titulo externo'
    from sldb.api import save_document_payload
    save_document_payload(root / '.sldb', 'TaskCodeDoc', task_a, payload)
    snapshot = hashlib.sha256(path.read_bytes()).hexdigest()
    status, data = post(server, '/api/workspace/field', {
        'id': f'TaskCodeDoc:{task_a}', 'field_path': 'title',
        'value': 'Titulo local que no debe pisar', 'op': 'set', 'revision': revision})
    assert status == 409, data
    assert data['ok'] is False and data['estado'] == 'revision_obsoleta'
    assert data['expected'] == revision and data['actual'] != revision
    assert data['current']['revision'] == data['actual']
    assert data['current']['payload']['title'] == 'Titulo externo'
    assert hashlib.sha256(path.read_bytes()).hexdigest() == snapshot
    assert view_bytes(root) == before_view
    # reaplicar con la revision vigente si funciona y conserva el valor local
    status, data = post(server, '/api/workspace/field', {
        'id': f'TaskCodeDoc:{task_a}', 'field_path': 'title',
        'value': 'Titulo local que no debe pisar', 'op': 'set',
        'revision': data['current']['revision']})
    assert status == 200, data


def test_pill_homonym_not_crossed(test_env, server):
    root, _ops, task_a, _b, _c = test_env
    revision, _ = source_revision(server, f'TaskDoc:{task_a}')
    status, data = post(server, '/api/workspace/field', {
        'id': f'TaskDoc:{task_a}', 'field_path': 'title',
        'value': 'Tarea renombrada', 'op': 'set', 'revision': revision})
    assert status == 200, data
    from sldb.api import indexed_payload
    pill = indexed_payload(root / '.sldb', 'PillDoc', task_a)
    assert pill['payload']['title'] == 'Pill homónima'


def test_field_relation_add_remove_and_validation(test_env, server):
    root, _ops, task_a, task_b, task_c = test_env
    revision, _ = source_revision(server, f'TaskCodeDoc:{task_a}')
    # agregar task_c a depends_on (canónica TaskCodeDoc:<id>)
    status, data = post(server, '/api/workspace/relation', {
        'id': f'TaskCodeDoc:{task_a}', 'action': 'add', 'kind': 'field',
        'field': 'depends_on', 'target': f'TaskCodeDoc:{task_c}', 'revision': revision})
    assert status == 200, data
    revision = data['revision']
    from sldb.api import indexed_payload
    deps = indexed_payload(root / '.sldb', 'TaskCodeDoc', task_a)['payload']['depends_on']
    assert f'TaskCodeDoc:{task_c}' in deps
    # tipo/modelo no admitido: PillDoc no es TaskDoc -> 422
    status, data = post(server, '/api/workspace/relation', {
        'id': f'TaskCodeDoc:{task_a}', 'action': 'add', 'kind': 'field',
        'field': 'depends_on', 'target': f'PillDoc:{task_a}', 'revision': revision})
    assert status == 422, data
    # campo que no es de referencia -> 422
    status, data = post(server, '/api/workspace/relation', {
        'id': f'TaskCodeDoc:{task_a}', 'action': 'add', 'kind': 'field',
        'field': 'goal', 'target': f'TaskCodeDoc:{task_c}', 'revision': revision})
    assert status == 422, data
    # quitar task_b (guardado como nombre pelado por deskops) y luego task_c
    status, data = post(server, '/api/workspace/relation', {
        'id': f'TaskCodeDoc:{task_a}', 'action': 'remove', 'kind': 'field',
        'field': 'depends_on', 'target': f'TaskCodeDoc:{task_b}', 'revision': revision})
    assert status == 200, data
    revision = data['revision']
    status, data = post(server, '/api/workspace/relation', {
        'id': f'TaskCodeDoc:{task_a}', 'action': 'remove', 'kind': 'field',
        'field': 'depends_on', 'target': f'TaskDoc:{task_c}', 'revision': revision})
    assert status == 200, data
    deps = indexed_payload(root / '.sldb', 'TaskCodeDoc', task_a)['payload']['depends_on']
    assert task_b not in deps and f'TaskCodeDoc:{task_c}' not in deps


def test_relation_options_endpoint(test_env, server):
    _root, _ops, task_a, task_b, _c = test_env
    revision, _ = source_revision(server, f'TaskCodeDoc:{task_a}')
    status, data = get(server, f'/api/workspace/relation-options?id=TaskCodeDoc:{task_a}')
    assert status == 200, data
    assert data['revision'] == revision
    dep = next(o for o in data['options'] if o['kind'] == 'field' and o['field'] == 'depends_on')
    assert f'TaskCodeDoc:{task_b}' in dep['targets']
    assert all(not t.startswith('PillDoc:') for t in dep['targets'])


def test_relation_doc_add_remove_and_validation(test_env, server):
    root, _ops, task_a, task_b, _c = test_env
    # tomar del propio endpoint un tipo relation_doc que admita este par
    status, options = get(server, f'/api/workspace/relation-options?id=TaskCodeDoc:{task_a}')
    assert status == 200, options
    choice = next(
        (o for o in options['options'] if o['kind'] == 'relation_doc' and f'TaskCodeDoc:{task_b}' in o['targets']),
        None)
    assert choice is not None, options['options']
    revision, _ = source_revision(server, f'TaskCodeDoc:{task_a}')
    status, data = post(server, '/api/workspace/relation', {
        'id': f'TaskCodeDoc:{task_a}', 'action': 'add', 'kind': 'relation_doc',
        'relation_type': choice['relation_type'], 'target': f'TaskCodeDoc:{task_b}',
        'revision': revision})
    assert status == 200, data
    assert data['relation_doc']
    rows = [r for r in _relation_doc_payloads(root)
            if r.get('relation_type') == choice['relation_type']
            and r.get('source_id') == f'TaskCodeDoc:{task_a}'
            and r.get('target_id') == f'TaskCodeDoc:{task_b}']
    assert len(rows) == 1
    # tipo inexistente -> 422
    status, data = post(server, '/api/workspace/relation', {
        'id': f'TaskCodeDoc:{task_a}', 'action': 'add', 'kind': 'relation_doc',
        'relation_type': 'tipo-que-no-existe', 'target': f'TaskCodeDoc:{task_b}',
        'revision': revision})
    assert status == 422, data
    # baja: untrack del RelationDoc
    status, data = post(server, '/api/workspace/relation', {
        'id': f'TaskCodeDoc:{task_a}', 'action': 'remove', 'kind': 'relation_doc',
        'relation_type': choice['relation_type'], 'target': f'TaskCodeDoc:{task_b}',
        'revision': revision})
    assert status == 200, data
    rows = [r for r in _relation_doc_payloads(root)
            if r.get('relation_type') == choice['relation_type']
            and r.get('source_id') == f'TaskCodeDoc:{task_a}']
    assert rows == []


def test_relation_doc_stale_revision_409(test_env, server):
    _root, _ops, task_a, task_b, _c = test_env
    status, options = get(server, f'/api/workspace/relation-options?id=TaskCodeDoc:{task_a}')
    choice = next((o for o in options['options'] if o['kind'] == 'relation_doc'
                   and f'TaskCodeDoc:{task_b}' in o['targets']), None)
    if choice is None:
        pytest.skip('sin tipo relation_doc aplicable en el fixture')
    revision, _ = source_revision(server, f'TaskCodeDoc:{task_a}')
    status, data = post(server, '/api/workspace/relation', {
        'id': f'TaskCodeDoc:{task_a}', 'action': 'add', 'kind': 'relation_doc',
        'relation_type': choice['relation_type'], 'target': f'TaskCodeDoc:{task_b}',
        'revision': '0' * 64})
    assert status == 409, data
    assert data['estado'] == 'revision_obsoleta'


def test_prose_edge_cannot_be_removed(test_env, server):
    _root, ops, _a, task_b, _c = test_env
    task_d = ops.create_task_bundle({
        'title': 'Tarea D', 'goal': f'Ver [[{task_b}]] para el detalle', 'scope': 'Desk temporal',
        'implementation_path': 'D', 'validation': ['pytest'], 'done_when': 'D lista'}).task_id
    revision, _ = source_revision(server, f'TaskCodeDoc:{task_d}')
    status, data = post(server, '/api/workspace/relation', {
        'id': f'TaskCodeDoc:{task_d}', 'action': 'remove', 'kind': 'field',
        'field': 'depends_on', 'target': f'TaskCodeDoc:{task_b}', 'revision': revision})
    assert status == 422, data
    assert 'edita el texto' in data['error']


def _relation_doc_payloads(root):
    # El payload indexado de RelationDoc viene vacio: se lee el documento trackeado.
    from sldb.api import RelationDoc, indexed_payloads
    out = []
    for row in indexed_payloads(root / '.sldb', 'RelationDoc'):
        out.append(doc_access.read_doc(root / row['path'], RelationDoc))
    return out


def test_edit_field_guards_the_batch_with_doc_version(test_env, server, monkeypatch):
    """El lote de edición guarda con expected_version=doc_version, no con el payload."""
    from types import SimpleNamespace
    import sldb.api as sldb_api
    root, _ops, task_a, _b, _c = test_env
    version_before = sldb_api.doc_version(SimpleNamespace(
        store_path=root / '.sldb', model_name='TaskCodeDoc', name=task_a))
    assert version_before
    captured = []
    real_apply_batch = sldb_api.apply_batch
    def spy(store, changes, pythonpath=None, **kwargs):
        captured.append([dict(change) for change in changes])
        return real_apply_batch(store, changes, pythonpath, **kwargs)
    monkeypatch.setattr(sldb_api, 'apply_batch', spy)
    revision, _ = source_revision(server, f'TaskCodeDoc:{task_a}')
    status, data = post(server, '/api/workspace/field', {
        'id': f'TaskCodeDoc:{task_a}', 'field_path': 'title',
        'value': 'Titulo con guarda de version', 'op': 'set', 'revision': revision})
    assert status == 200, data
    assert captured, 'apply_batch no fue llamado'
    change = captured[0][0]
    assert change['id'] == f'TaskCodeDoc/{task_a}'
    assert change.get('expected_version') == version_before
    assert 'expected' not in change and 'expected_source_hash' not in change
    # el content_hash devuelto es la nueva doc_version, distinta de la anterior
    assert data['content_hash'] and data['content_hash'] != version_before


def test_reapply_after_raw_external_write_does_not_conflict_again(test_env, server):
    """Reaplicar sobre una escritura externa que no paso por sldb.api (shard viejo)
    debe guardar en el primer intento: la guarda se lee tras refrescar el store,
    no antes (si no, el refresco de `_apply_changes` resincroniza el shard y el
    lote rebota con un segundo 409 y el aviso de conflicto no se va nunca)."""
    root, _ops, task_a, _b, _c = test_env
    revision, _ = source_revision(server, f'TaskCodeDoc:{task_a}')
    task_path = root / 'desk' / 'tasks' / f'{task_a}.md'
    text = task_path.read_text(encoding='utf-8')
    replaced = text.replace('Tarea A', 'Titulo externo E2E', 1)
    assert replaced != text
    task_path.write_text(replaced, encoding='utf-8')
    # Primer guardado con la revision vieja: 409 con el payload vigente.
    status, data = post(server, '/api/workspace/field', {
        'id': f'TaskCodeDoc:{task_a}', 'field_path': 'title',
        'value': 'Titulo local E2E', 'op': 'set', 'revision': revision})
    assert status == 409, data
    assert data['current']['payload']['title'] == 'Titulo externo E2E'
    # Reaplicar sobre la revision vigente: guarda ya, sin un segundo 409.
    status, data = post(server, '/api/workspace/field', {
        'id': f'TaskCodeDoc:{task_a}', 'field_path': 'title', 'value': 'Titulo local E2E',
        'op': 'set', 'revision': data['current']['revision']})
    assert status == 200, data
    assert 'Titulo local E2E' in task_path.read_text(encoding='utf-8')


def test_reapply_after_api_external_write_does_not_conflict_again(test_env, server):
    """El flujo exacto del e2e: la escritura externa pasa por sldb.api
    (save_document_payload, no un write crudo) y el reaplicar con la revision
    vigente que devuelve el 409 debe guardar al primer intento."""
    from sldb.api import save_document_payload
    root, _ops, task_a, _b, _c = test_env
    revision, _ = source_revision(server, f'TaskCodeDoc:{task_a}')
    task_path = root / 'desk' / 'tasks' / f'{task_a}.md'
    external = doc_access.read_doc(task_path, TaskCodeDoc)
    external['title'] = 'Titulo externo E2E'
    save_document_payload(root / '.sldb', 'TaskCodeDoc', task_a, external)
    status, data = post(server, '/api/workspace/field', {
        'id': f'TaskCodeDoc:{task_a}', 'field_path': 'title',
        'value': 'Titulo local E2E', 'op': 'set', 'revision': revision})
    assert status == 409, data
    assert data['current']['payload']['title'] == 'Titulo externo E2E'
    status, data = post(server, '/api/workspace/field', {
        'id': f'TaskCodeDoc:{task_a}', 'field_path': 'title', 'value': 'Titulo local E2E',
        'op': 'set', 'revision': data['current']['revision']})
    assert status == 200, data
    assert 'Titulo local E2E' in task_path.read_text(encoding='utf-8')


def test_cross_origin_post_rejected(test_env, server):
    _root, _ops, task_a, _b, _c = test_env
    revision, _ = source_revision(server, f'TaskCodeDoc:{task_a}')
    status, data = post(server, '/api/workspace/field', {
        'id': f'TaskCodeDoc:{task_a}', 'field_path': 'title', 'value': 'x',
        'op': 'set', 'revision': revision},
        headers={'Origin': 'http://evil.example'})
    assert status == 403, data
