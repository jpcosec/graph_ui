"""Contrato de GET /api/notation/view: un SpecDoc dibujado según su NotationDoc.

graph_ui no interpreta la notación: la resuelve
``sldb.api.notations.resolve_view`` (sldb/docs/architecture/notations-and-views.md)
y este endpoint solo la transporta. El store es real y temporal: se arma con
``sldb notations sync --spec`` sobre los pilotos de tests/fixtures/notation-pilots,
sin tocar ningún store existente.
"""
import importlib.util
import json
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from sldb.api.notations import resolve_view

MINDMAP = Path(__file__).resolve().parents[1] / "frontends/mindmap"
PILOTS = Path(__file__).resolve().parent / "fixtures/notation-pilots"
STATECHART = "state.diagram-sync-lifecycle"
CLASSES = "class.sldb-models"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, MINDMAP / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    root = tmp_path_factory.mktemp("notation")
    pilots = [PILOTS / "state-diagram-sync-lifecycle.yml", PILOTS / "class-sldb-models.yml"]
    for pilot in pilots:
        shutil.copy(pilot, root / pilot.name)
    subprocess.run(["sldb", "stores", "init", "--path", str(root)], check=True, capture_output=True)
    subprocess.run(["sldb", "notations", "sync", *[a for p in pilots for a in ("--spec", p.name)], "--store", ".sldb"],
                   cwd=root, check=True, capture_output=True)
    return root / ".sldb"


class _Server:
    def __init__(self, serve, store):
        self.server = serve.make_server(port=0, store=store)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def get(self, path):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=30) as res:
                return res.status, json.loads(res.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def server(store, monkeypatch):
    monkeypatch.setenv("GRAPH_UI_BACKEND", "local")
    running = _Server(_load("serve"), store)
    yield running
    running.stop()


def test_view_is_resolve_view_verbatim(server, store):
    status, body = server.get(f"/api/notation/view?spec={STATECHART}")
    assert status == 200
    # graph_ui no reinterpreta: lo servido es exactamente lo que resuelve sldb.
    assert body == json.loads(json.dumps(resolve_view(str(store), f"SpecDoc:{STATECHART}", str(store.parent))))


def test_statechart_brings_nest_links_and_the_initial_marker(server):
    _, view = server.get(f"/api/notation/view?spec=SpecDoc:{STATECHART}")
    assert view["notation"] == "NotationDoc:statechart" and view["skipped"] == []
    ids = {n["doc"] for n in view["nodes"]}
    assert all(link["source"] in ids and link["target"] in ids for link in view["links"])
    nests = [link for link in view["links"] if link["draw"] == "nest"]
    assert len(nests) == 3 and all(link["doc"] is None for link in nests)
    assert {link["source"].rsplit(".", 1)[-1] for link in nests} == {"syncing"}
    marked = [n for n in view["nodes"] if n["markers"]]
    assert [m["id"] for n in marked for m in n["markers"]] == ["initial"]


def test_class_diagram_brings_compartments_and_terminals(server):
    _, view = server.get(f"/api/notation/view?spec={CLASSES}")
    assert view["layout"]["kind"] == "graph"
    assert any(c["items"] for n in view["nodes"] for c in n["compartments"])
    assert all(link["draw"] == "line" for link in view["links"])
    assert {link["target_end"] for link in view["links"]} - {"none", None}


def test_unknown_spec_is_404_and_missing_param_is_400(server):
    assert server.get("/api/notation/view?spec=no-existe")[0] == 404
    assert server.get("/api/notation/view")[0] == 400


# Notación sintética mínima (sldb ya no trae builtins): un glifo por estado.
DEMO_STATE_YAML = """\
name: demo-state
title: Demo state
diagram_type: state
level: both
layout: {kind: graph, direction: LR}
glyphs:
  - {id: composite, model: SpecNodeDoc, where: "nonempty(contains)", shape: rounded-container, label: "{title}"}
  - {id: state, model: SpecNodeDoc, shape: rounded-box, label: "{title}"}
links:
  - {id: substate, relation: contains, draw: nest}
  - {id: transition, relation: transitions_to, label: "{notes}"}
"""


def _sync_external(store_path, spec_path, notation_path):
    """Sincroniza como otro proceso (``sldb notations sync`` de otra sesión):
    hijo con ``sldb.api``, jamás la caché de este proceso."""
    code = (
        "from sldb.api.notations import sync_spec;"
        "import sys; sync_spec(sys.argv[1], sys.argv[2], notation=sys.argv[3])"
    )
    subprocess.run([sys.executable, "-c", code, str(store_path), str(spec_path), str(notation_path)],
                   check=True, capture_output=True, text=True)


def test_view_and_spec_list_see_an_external_sync_without_restart(tmp_path, monkeypatch):
    """Con el servidor corriendo, un sync ajeno aparece sin reiniciar:
    la segunda resolución trae el nodo nuevo y la lista (grafo) el spec nuevo."""
    monkeypatch.setenv("GRAPH_UI_BACKEND", "local")
    root = tmp_path
    pilot = PILOTS / "state-diagram-sync-lifecycle.yml"
    spec_v1 = root / pilot.name
    shutil.copy(pilot, spec_v1)
    subprocess.run(["sldb", "stores", "init", "--path", str(root)], check=True, capture_output=True)
    store_path = root / ".sldb"
    notation = root / "demo-state.yml"
    notation.write_text(DEMO_STATE_YAML, encoding="utf-8")
    _sync_external(store_path, spec_v1, notation)

    running = _Server(_load("serve"), store_path)
    try:
        status, view = running.get(f"/api/notation/view?spec={STATECHART}")
        assert status == 200
        assert not any(str(n.get("doc", "")).endswith(".closed") for n in view["nodes"])

        # Otra sesión: el mismo spec con un estado nuevo, y un spec nuevo entero.
        text = spec_v1.read_text(encoding="utf-8")
        text = text.replace(
            "    - id: failed\n      label: Failed\n",
            "    - id: failed\n      label: Failed\n    - id: closed\n      label: Closed\n",
        ).replace(
            '    - from: failed\n      to: idle\n      "on": "fix the spec"\n',
            '    - from: failed\n      to: idle\n      "on": "fix the spec"\n    - from: synced\n      to: closed\n      "on": "done"\n',
        )
        spec_v1.write_text(text, encoding="utf-8")
        _sync_external(store_path, spec_v1, notation)
        spec_b = root / "state-otro.yml"
        spec_b.write_text(
            text.replace(STATECHART, "state.otro").replace("Ciclo de un `diagram sync`", "Otro ciclo"),
            encoding="utf-8")
        _sync_external(store_path, spec_b, notation)

        status, view = running.get(f"/api/notation/view?spec={STATECHART}")
        assert status == 200
        assert any(str(n.get("doc", "")).endswith(".closed") for n in view["nodes"])

        status, graph = running.get("/api/graph")
        assert status == 200
        names = {d.get("name") or d.get("id") for d in graph["documents"]}
        assert STATECHART in names and "state.otro" in names
        assert running.get("/api/notation/view?spec=state.otro")[0] == 200
    finally:
        running.stop()


def test_remote_backend_answers_501_without_proxying(store, monkeypatch):
    monkeypatch.setenv("GRAPH_UI_BACKEND", "remote")
    running = _Server(_load("serve"), store)
    try:
        status, body = running.get(f"/api/notation/view?spec={STATECHART}")
    finally:
        running.stop()
    assert status == 501 and "modo local" in body["error"]
