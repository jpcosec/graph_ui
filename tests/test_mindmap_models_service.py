"""Forma de las respuestas de ``models_service``: un caso bueno y uno de error por operación.

El contrato es el de las rutas ``POST /models*`` de sldb serve: una operación de draft responde
``{"ok": True, "draft_path": ..., <lo pedido>}``, una de reporte ``{"ok": True, <reporte>}`` y un
``SLDBError`` queda como ``{"ok": False, "error": <mensaje>}``, nunca como excepción.
"""
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest
import sldb.api as api
from sldb.core.exceptions import SLDBError

MINDMAP = Path(__file__).parents[1] / "frontends" / "mindmap"
FIXTURE = json.loads((MINDMAP / "fixtures" / "kb-small.json").read_text(encoding="utf-8"))


def _load(name):
    spec = importlib.util.spec_from_file_location(f"models_service_test_{name}", MINDMAP / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


service = _load("models_service")
SldbAdapter = _load("sldb_adapter").SldbAdapter

# operación -> (función de sldb.api, argumentos después del modelo, lo que la respuesta repite)
DRAFT_OPS = {
    "template_edit": ("edit_model_template", ("# Plantilla nueva\n\nTexto.",), ()),
    "fields_add": ("add_model_field", ("priority", "int", "Prioridad 1-5", None), ("field_name",)),
    "fields_remove": ("remove_model_field", ("title",), ("field_name",)),
}
REPORT_OPS = {"validate": "validate_model_draft", "promote": "promote_model_draft"}


@pytest.fixture
def kb(tmp_path):
    """Un store compilado y una función que lo devuelve a su estado inicial."""
    root = tmp_path / "kb"
    root.mkdir()
    _load("compiler").compile_json(FIXTURE, root / ".sldb")
    snapshot = tmp_path / "snapshot"
    shutil.copytree(root, snapshot)

    def reset():
        shutil.rmtree(root)
        shutil.copytree(snapshot, root)
        for name in [n for n, m in sys.modules.items()
                     if str(getattr(m, "__file__", "") or "").startswith(str(root))]:
            del sys.modules[name]
        return SldbAdapter(root / ".sldb")

    return reset


def _call_service(op, store, model, args):
    if op == "fields_add":
        # models_service recibe el default vacío como "" y lo pasa a sldb como None.
        field_name, field_type, description, default = args
        params = service.FieldAddParams(model, field_name, field_type, description, "" if default is None else default)
        return service.fields_add(store, params)
    return getattr(service, op)(store, model, *args)


@pytest.mark.parametrize("op", sorted(DRAFT_OPS))
def test_draft_op_ok(kb, op):
    api_name, args, echoed = DRAFT_OPS[op]
    store = kb()
    draft = getattr(api, api_name)(store.store, "BoardDoc", *args, pythonpath=store.pythonpath)
    expected = {"ok": True, "draft_path": str(draft.draft_path), "model": "BoardDoc",
                **({"field_name": args[0]} if echoed else {})}
    assert list(expected) == ["ok", "draft_path", "model", *echoed]

    store = kb()
    assert _call_service(op, store, "BoardDoc", args) == expected


@pytest.mark.parametrize("op", sorted(DRAFT_OPS))
def test_draft_op_error(kb, op):
    api_name, args, _ = DRAFT_OPS[op]
    store = kb()
    with pytest.raises(SLDBError) as raised:
        getattr(api, api_name)(store.store, "NoExisteDoc", *args, pythonpath=store.pythonpath)

    store = kb()
    result = _call_service(op, store, "NoExisteDoc", args)
    assert result == {"ok": False, "error": str(raised.value)}


@pytest.mark.parametrize("op", sorted(REPORT_OPS))
def test_report_op_ok(kb, op):
    store = kb()
    api.add_model_field(store.store, "BoardDoc", "priority", "int", "Prioridad 1-5", "1", store.pythonpath)
    report = getattr(api, REPORT_OPS[op])(store.store, "BoardDoc", store.pythonpath)
    expected = {"ok": True, **report.model_dump(mode="json")}

    store = kb()
    api.add_model_field(store.store, "BoardDoc", "priority", "int", "Prioridad 1-5", "1", store.pythonpath)
    assert getattr(service, op)(store, "BoardDoc") == expected


@pytest.mark.parametrize("op", sorted(REPORT_OPS))
def test_report_op_error(kb, op):
    store = kb()
    with pytest.raises(SLDBError) as raised:
        getattr(api, REPORT_OPS[op])(store.store, "NoExisteDoc", store.pythonpath)
    assert getattr(service, op)(store, "NoExisteDoc") == {"ok": False, "error": str(raised.value)}


def test_list_models_es_el_catalogo(kb):
    store = kb()
    models = service.list_models(store)
    assert models == api.models_catalog(store.store, store.root)
    assert {"BoardDoc", "TaskDoc"} <= {m["name"] for m in models}
