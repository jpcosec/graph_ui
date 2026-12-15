"""Tests del adaptador único de SLDB (paso 2 del plan de finalización)."""
import importlib.util
import json
from pathlib import Path

MINDMAP = Path(__file__).parents[1] / "frontends" / "mindmap"

_spec = importlib.util.spec_from_file_location("sldb_adapter", MINDMAP / "sldb_adapter.py")
adapter_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(adapter_mod)
SldbAdapter = adapter_mod.SldbAdapter

FIXTURE = json.loads((MINDMAP / "fixtures" / "kb-small.json").read_text(encoding="utf-8"))


def _compile(store, tmp_path):
    import importlib.util as iu
    cspec = iu.spec_from_file_location("mindmap_compiler", MINDMAP / "compiler.py")
    compiler = iu.module_from_spec(cspec)
    cspec.loader.exec_module(compiler)
    return compiler.compile_json(FIXTURE, store)


def test_adapter_reads_schema_graph_and_view(tmp_path):
    store = tmp_path / ".sldb"
    _compile(store, tmp_path)
    adapter = SldbAdapter(store)

    models = adapter.schema()
    assert {m["id"] for m in models} >= {"BoardDoc", "TaskDoc"}

    graph = adapter.graph()
    assert {d["id"] for d in graph["documents"]} == {"main-board", "task-onboarding", "task-review"}
    assert graph["view"]["positions"]["main-board"]["x"] == 40
    assert graph["revision"]

    found = adapter.find("task-review")
    assert found.payload["status"] == "done"


def test_adapter_validate_payload_roundtrip(tmp_path):
    store = tmp_path / ".sldb"
    _compile(store, tmp_path)
    adapter = SldbAdapter(store)

    valid, _ = adapter.validate_payload("TaskDoc", {"id": "new", "title": "N", "status": "open", "blocks": []})
    assert valid

    # El round-trip de SLDB debe fallar para un payload que viola el modelo.
    try:
        adapter.validate_payload("MissingModel", {"title": "x"})
    except Exception:
        pass
    else:
        raise AssertionError("expected unknown-model failure")


def test_adapter_create_update_delete_cycle(tmp_path):
    store = tmp_path / ".sldb"
    _compile(store, tmp_path)
    adapter = SldbAdapter(store)

    output = adapter.root / "desk" / "mindmap" / "TaskDoc" / "cycle-doc.md"
    adapter.create_document("cycle-doc", "TaskDoc", {"id": "cycle-doc", "title": "Ciclo", "status": "open", "blocks": []}, output)
    doc = adapter.find("cycle-doc")
    assert doc.payload["title"] == "Ciclo"

    adapter.update_document(doc, {**doc.payload, "status": "done"})
    assert adapter.find("cycle-doc").payload["status"] == "done"

    adapter.delete_document("cycle-doc")
    assert adapter.find("cycle-doc") is None
    assert output.exists()  # el Markdown se conserva


def test_adapter_view_revision_changes_on_write(tmp_path):
    store = tmp_path / ".sldb"
    _compile(store, tmp_path)
    adapter = SldbAdapter(store)
    before = adapter.view()["revision"]
    adapter.write_view({"positions": {"main-board": {"x": 1, "y": 2}}})
    after = adapter.view()
    assert after["revision"] != before
    assert after["view"]["positions"]["main-board"]["x"] == 1


def test_no_duplicate_sldb_imports_outside_adapter():
    """Regla del plan: solo el adaptador importa internos de SLDB (el resto,
    incluido el editor de clases, pasa por sldb.api desde el adaptador). Recorre todo
    frontends/mindmap/*.py en vez de una lista fija, para no dejar huecos
    cuando se agregue un módulo nuevo."""
    allowed = "sldb_adapter.py"
    checked = [p for p in MINDMAP.glob("*.py") if p.name != allowed]
    assert checked, "no se encontraron módulos para revisar"
    for path in checked:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith(("import sldb", "from sldb.")) or line == "from sldb import":
                raise AssertionError(f"{path.name} importa sldb directamente: {line.strip()}")
    assert (MINDMAP / allowed).exists()

def test_an_unimportable_model_is_reported_not_fatal(tmp_path):
    """G1: a model whose module does not import (its package is not on the path) used to make
    /api/schema drop the connection, and the Specs view said the store had no specs. The schema
    keeps the other models and carries the real error for the broken one."""
    store = tmp_path / ".sldb"
    _compile(store, tmp_path)
    # No hay operacion publica para reescribir el model_ref de un modelo ya registrado,
    # pero si para registrar uno nuevo (sldb.api.add_model): se registra un modelo cuyo
    # modulo vive en un archivo propio y despues se borra ese archivo, que es la rotura
    # externa que deja un modelo no importable sin tocar el registro del store.
    import sys
    from sldb.api import add_model
    module = tmp_path / "broken_models.py"
    module.write_text(
        "from pydantic import Field\n"
        "from sldb.api import StructuredNLDoc\n\n\n"
        "class BrokenDoc(StructuredNLDoc):\n"
        "    __template__ = '# ⸢rev•title⸥'\n"
        "    title: str = Field(description='Broken title.')\n",
        encoding="utf-8")
    add_model(store, "broken_models:BrokenDoc", str(tmp_path))
    module.unlink()
    sys.modules.pop("broken_models", None)  # en un proceso nuevo el import ya no lo encuentra

    models = {m["id"]: m for m in SldbAdapter(store).schema()}
    assert "broken_models" in models["BrokenDoc"]["import_error"]
    assert models["BrokenDoc"]["fields"] == []
    assert "import_error" not in models["BoardDoc"] and models["BoardDoc"]["fields"]
    assert "import_error" not in models["TaskDoc"] and models["TaskDoc"]["fields"]


def test_graph_ui_takes_pythonpath_from_the_cli_and_the_environment(tmp_path):
    spec = importlib.util.spec_from_file_location("serve_for_roots", MINDMAP / "serve.py")
    serve = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(serve)
    roots, rest = serve.import_roots(["--pythonpath", str(tmp_path / "a"), "8090", f"--pythonpath={tmp_path / 'b'}"],
                                     {"SLDB_PYTHONPATH": str(tmp_path / "c")})
    assert roots == [str((tmp_path / d).resolve()) for d in ("a", "b", "c")]
    assert rest == ["8090"]
    assert serve.import_roots(["8088"], {}) == ([], ["8088"])


def test_a_prepared_store_is_recognized_without_yaml_index(tmp_path):
    """Desde sldb 17e729e5c el índice derivado no es un YAML en disco: un store
    preparado por ``init_store``/la compilación está preparado (la lectura
    pública ``sldb.api.read_store`` no lanza) sin ningún índice YAML en
    ``core/``, y aun así mindmap debe reconocerlo como store en todos lados
    (``is_sldb_store``) y planificar contra él como existente."""
    from sldb.api import read_store
    store = tmp_path / ".sldb"
    _compile(store, tmp_path)
    read_store(store)  # preparado por la API pública: no lanza 'store not prepared'
    assert not list((store / "core").glob("*.yaml"))
    assert adapter_mod.is_sldb_store(store)
    assert not adapter_mod.is_sldb_store(tmp_path)

    # views_routes acepta el store (sin el arreglo respondía 404) y rechaza
    # una ruta que no es store.
    from mindmap.views_routes import RouteError, _store
    assert _store(store, None) == store
    try:
        _store(tmp_path, None)
    except RouteError as exc:
        assert exc.status == 404
    else:
        raise AssertionError("expected RouteError for a path that is not a store")

    # El plan sobre el store ya compilado lo ve como existente: sin docs
    # nuevos que crear ni conflictos (sin el arreglo todo eran altas).
    cspec = importlib.util.spec_from_file_location("mindmap_compiler_plan", MINDMAP / "compiler.py")
    compiler = importlib.util.module_from_spec(cspec)
    cspec.loader.exec_module(compiler)
    plan = compiler.plan_source(FIXTURE, store)
    assert plan["creates"] == [] and plan["conflicts"] == [] and plan["unknown_models"] == []
