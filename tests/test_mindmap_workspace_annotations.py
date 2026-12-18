"""Rutas de anotaciones del workspace: crear y listar contra sldb.api, destino desconocido 404.

Sin mocks: store sldb real (el de aceptación de Specs) y servidor HTTP real.
"""
import json
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from acceptance_support import SPECS, build_store, spec_id
from mindmap import serve

SPEC = spec_id(SPECS["component"][0])
NODE = f"SpecNodeDoc:{SPEC}.writer"
DIAGRAM = f"SpecDoc:{SPEC}"


@pytest.fixture
def served(tmp_path):
    store = build_store(tmp_path, ["component"])
    instance = serve.make_server(0, store)
    thread = threading.Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    yield store, f"http://127.0.0.1:{instance.server_port}"
    instance.shutdown()
    instance.server_close()
    thread.join()


def http(method, base, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = Request(base + path, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        response = urlopen(req, timeout=60)
    except HTTPError as exc:
        response = exc
    with response:
        return response.status, json.loads(response.read())


def test_create_then_list_annotations_of_a_node_and_of_the_diagram(served):
    store, base = served
    status, created = http("POST", base, "/api/workspace/annotation", {"target": NODE, "body": "Revisar este nodo"})
    assert status == 201 and created["ok"] and created["id"].startswith("AnnotationDoc:")
    assert http("POST", base, "/api/workspace/annotation", {"target": DIAGRAM, "body": "Falta un actor"})[0] == 201
    status, listed = http("GET", base, f"/api/workspace/annotations?target={NODE}")
    assert status == 200
    assert [(a["body"], a["creator"], a["target"]) for a in listed["annotations"]] == [("Revisar este nodo", "graph_ui", NODE)]
    # el listado del diagrama no trae la del nodo
    bodies = [a["body"] for a in http("GET", base, f"/api/workspace/annotations?target={DIAGRAM}")[1]["annotations"]]
    assert bodies == ["Falta un actor"]
    from sldb.api import list_annotations
    assert [a["body"] for a in list_annotations(store, NODE)] == ["Revisar este nodo"]


def test_unknown_target_is_404_and_writes_nothing(served):
    store, base = served
    status, body = http("POST", base, "/api/workspace/annotation", {"target": "SpecNodeDoc:no.existe", "body": "x"})
    assert status == 404 and not body["ok"]
    assert http("GET", base, "/api/workspace/annotations?target=SpecNodeDoc:no.existe")[0] == 404
    assert not (store.parent / "annotations").exists()


def test_missing_target_or_empty_body_is_400(served):
    _, base = served
    assert http("POST", base, "/api/workspace/annotation", {"body": "x"})[0] == 400
    assert http("POST", base, "/api/workspace/annotation", {"target": NODE, "body": "  "})[0] == 400
    assert http("GET", base, "/api/workspace/annotations")[0] == 400
