"""Store no encontrado / no preparado de sldb.api (SLDBStoreNotFoundError, SLDBStoreNotPreparedError) -> 503 en una sola funcion.

Sin mocks: el store inexistente es real (la ruta apunta a un archivo, no a un directorio de
store, y sldb.api.read_store responde 'store not found'), y la ruta del workspace se despacha
de verdad (CoreMixin.dispatch) capturando solo la respuesta HTTP en un handler minimo.
"""
from mindmap.workspace_core import store_error_503
from mindmap.workspace_routes import WorkspaceRoutes
from sldb.api import SLDBStoreError, SLDBStoreNotFoundError, SLDBStoreNotPreparedError


def test_store_error_503_maps_both_sldb_cases_and_passes_other_errors():
    not_found = store_error_503(SLDBStoreNotFoundError('store not found: /tmp/nope/.sldb'))
    assert not_found is not None and not_found.status == 503
    assert not_found.estado == 'store_no_encontrado'
    assert str(not_found).startswith('store not found')

    not_prepared = store_error_503(
        SLDBStoreNotPreparedError('store not prepared: run `sldb stores update` (/tmp/x/.sldb)'))
    assert not_prepared is not None and not_prepared.status == 503
    assert not_prepared.estado == 'store_no_preparado'

    assert store_error_503(SLDBStoreError('Store already exists: /tmp/x')) is None


class _Handler:
    path = '/api/workspace/nodes'

    def __init__(self):
        self.captured = None

    def json_response(self, payload, status=200):
        self.captured = (payload, status)


def test_workspace_route_on_missing_store_is_503_store_no_encontrado(tmp_path):
    """GET /api/workspace/nodes con un store que no existe: 503 store_no_encontrado, no 500."""
    fake_store = tmp_path / 'no-es-un-store'
    fake_store.write_text('ningun directorio de store aqui\n', encoding='utf-8')
    handler = _Handler()
    routes = WorkspaceRoutes(fake_store, tmp_path, editor_store=object())

    routes.dispatch(handler, 'GET')

    payload, status = handler.captured
    assert status == 503, payload
    assert payload['ok'] is False and payload['estado'] == 'store_no_encontrado', payload
    assert payload['error'].startswith('store not found'), payload
