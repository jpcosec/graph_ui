"""La captura rápida debe producir payloads válidos para SLDB.

Espejo Python de ``defaultsFor``/``quickPayload`` del frontend: con los defaults
reales que expone el adaptador, cualquier modelo del store debe aceptar un
payload con solo título. Si un modelo requiriera algo más, el usuario vería el
error 422 al guardar: este test lo detecta antes.
"""
import importlib.util
import re
from pathlib import Path

import pytest

MINDMAP = Path(__file__).parents[1] / "frontends" / "mindmap"

_spec = importlib.util.spec_from_file_location("sldb_adapter", MINDMAP / "sldb_adapter.py")
adapter_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(adapter_mod)
SldbAdapter = adapter_mod.SldbAdapter


@pytest.fixture
def store(tmp_path):
    """Store sintético en ``tmp_path``: deskops como paquete de sldb, sin leer el ``.sldb`` del repo.

    ``seeds=[]`` como en ``e2e_mindmap_document_dialog._aislar_de_stores_reales``: las ViewDocs
    sembradas no hacen falta para comprobar la captura rápida.
    """
    from deskops.core.models.registry import package_declaration
    from sldb.api import init_store, install_package

    root = tmp_path / "repo"
    root.mkdir()
    store_path = init_store(path=root).store_path
    install_package(store_path, package_declaration().model_copy(update={"seeds": []}))
    return store_path


def slugify(value):
    return re.sub(r"[^-a-z0-9]+", "-", value.lower()).strip("-") or "nuevo-documento"


def quick_payload(descriptor, title, doc_id):
    payload = {}
    for field in descriptor["fields"]:
        name, kind = field.get("name", field.get("id")), field["kind"]
        if name == "id":
            payload[name] = doc_id
        elif "default" in field:
            payload[name] = field["default"]
        elif kind == "enum":
            payload[name] = (field.get("enum") or [""])[0]
        elif kind in ("stringlist", "list", "enumlist"):
            payload[name] = []
        elif kind == "boolean":
            payload[name] = False
        elif kind == "object":
            payload[name] = {}

        else:
            payload[name] = ""
    names = {f.get("name") for f in descriptor["fields"]}
    title_field = "name" if "name" in names and "title" not in names else "title"
    payload[title_field] = title
    if "title" not in payload and "name" not in payload:
        payload["title"] = title
    return payload


def test_quick_capture_payload_passes_sldb_roundtrip(store):
    adapter = SldbAdapter(store)
    mismatches = []
    for descriptor in adapter.schema():
        # Mismo id que arma quickId en el frontend: el prefijo que el adaptador publica.
        doc_id = descriptor.get("id_prefix", "") + "qc-" + slugify(descriptor["id"]).lower()
        payload = quick_payload(descriptor, "Captura rápida de prueba", doc_id)
        try:
            valid, details = adapter.validate_payload(descriptor["id"], payload)
        except Exception as exc:  # noqa: BLE001  (pydantic rechaza al renderizar)
            valid, details = False, exc
        # O el modelo acepta la captura, o el schema lo marca y la UI no la ofrece.
        if valid != descriptor["quick_capture"]:
            mismatches.append((descriptor["id"], descriptor["quick_capture"], str(details)[:120]))
    assert not mismatches, f"quick_capture no refleja el round-trip real: {mismatches}"


def test_models_with_validators_beyond_the_title_are_not_offered(store):
    """CrossroadDoc exige path con patrón y content no vacío: no cabe en una captura."""
    flags = {d["id"]: d["quick_capture"] for d in SldbAdapter(store).schema()}
    assert flags["CrossroadDoc"] is False
    assert flags["AtomDoc"] is True


def test_atom_quick_capture_builds_an_atomdoc(store):
    """deskops (CC38) exige ids ``atom-<slug>`` en el propio AtomDoc: la captura los genera."""
    adapter = SldbAdapter(store)
    descriptor = next(d for d in adapter.schema() if d["id"] == "AtomDoc")
    assert descriptor["id_prefix"] == "atom-"
    payload = adapter_mod.quick_payload(descriptor["fields"], descriptor["id_prefix"])
    assert payload["id"] == "atom-captura-rapida"
    atom = adapter.model_for("AtomDoc")(**payload)
    assert atom.id == "atom-captura-rapida"
