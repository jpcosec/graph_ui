"""E2E de las vistas embebidas: mount() genérico en una página ajena, sin shell.

El store temporal real lleva el fixture kb-small compilado (BoardDoc/TaskDoc),
los dos pilotos de notación sincronizados y el índice preparado
(`sldb stores update`, que el workspace necesita). La página es la misma
tests/fixtures/embed/host.html de la notación, pero con `?view=<facet>/<id>`:
monta vía embed/view.js, el camino común de todas las vistas registradas.

Se montan en secuencia sobre el mismo contenedor — documents/map y
workspace/node cargando datos del servidor por la base URL, y de pasada
flow, diagram, tree, deskops y notation — comprobando tema/storageKey por
panel, que los diálogos de shell (Importar JSON del mapa) se renderizan
fuera del shell, que una vista desconocida lanza, y que unmount() deja el
contenedor limpio. Deskops sin un desk real responde 503: su segmento
comprueba el montaje y la alerta del servidor, no el tablero con datos
(eso lo cubre tests/e2e_mindmap_deskops.py en el shell).
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MINDMAP = ROOT / "frontends" / "mindmap"
PILOTS = ROOT / "tests" / "fixtures" / "notation-pilots"
HOST = ROOT / "tests" / "fixtures" / "embed" / "host.html"

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None

PORT = 8172


def _store():
    root = Path(tempfile.mkdtemp(prefix="kb-e2e-embed-views-"))
    subprocess.run(["sldb", "stores", "init", "--path", str(root)], check=True, capture_output=True)
    spec = importlib.util.spec_from_file_location("mc", MINDMAP / "compiler.py")
    compiler = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(compiler)
    compiler.compile_json(
        json.loads((MINDMAP / "fixtures/kb-small.json").read_text(encoding="utf-8")), root / ".sldb")
    pilots = [PILOTS / "state-diagram-sync-lifecycle.yml", PILOTS / "class-sldb-models.yml"]
    for pilot in pilots:
        shutil.copy(pilot, root / pilot.name)
    subprocess.run(["sldb", "notations", "sync", *[a for p in pilots for a in ("--spec", p.name)], "--store", ".sldb"],
                   cwd=root, check=True, capture_output=True)
    # El workspace lee el índice preparado y nunca lo reconstruye (ver
    # workspace_routes): sin esto /api/workspace/nodes responde store_no_preparado.
    subprocess.run(["sldb", "stores", "update"], cwd=root, check=True, capture_output=True)
    return root / ".sldb"


def _start_server(store, port=PORT):
    server = subprocess.Popen(
        [sys.executable, str(MINDMAP / "serve.py"), str(port)],
        cwd=str(MINDMAP), env={**os.environ, "SLDB_STORE": str(store), "GRAPH_UI_BACKEND": "local"},
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        time.sleep(0.25)
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/graph", timeout=1)
            return server
        except Exception:
            continue
    server.terminate()
    raise AssertionError("el servidor del editor nunca respondió")


def test_embedded_views_load_server_data_without_shell():
    if sync_playwright is None:
        pytest.skip("playwright no está instalado")
    server = _start_server(_store())
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1400, "height": 900})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.route("**/host.html*", lambda route: route.fulfill(
                content_type="text/html", body=HOST.read_text(encoding="utf-8")))
            # Ojo: la ruta va codificada (%2F); con la barra literal el glob
            # de route() no casa la query y host.html no llega a servirse.
            page.goto(f"http://127.0.0.1:{PORT}/host.html?view=documents%2Fmap&theme=dark&storageKey=panel-map")

            # documents/map: nodos del store real por la base URL, tema en el
            # contenedor y nada del shell (topbar, outlet, #root, <html> pelado).
            # main-board y no task-onboarding: el fixture trae el board colapsado.
            page.wait_for_selector('#embed .react-flow__node[data-id="main-board"]', timeout=30000)
            assert page.locator("#embed .react-flow__node").count() >= 3
            assert page.locator(".topbar, .view-outlet").count() == 0
            assert page.locator("#root").count() == 0
            skins = page.evaluate("""() => ({
              html: document.documentElement.dataset.skin || null,
              panel: document.getElementById('embed').dataset.skin,
              token: getComputedStyle(document.getElementById('embed')).getPropertyValue('--surface-panel').trim(),
            })""")
            assert skins == {"html": None, "panel": "dark", "token": "#1a2233"}, skins

            # El diálogo de shell «Importar JSON» se renderiza embebido: sin
            # EmbedDialogs el botón abriría un diálogo que nadie pinta.
            page.get_by_role("button", name="Importar JSON").click()
            page.wait_for_selector("#embed dialog.compiler-dialog", timeout=10000)
            page.locator("dialog.compiler-dialog").get_by_role("button", name="Cerrar importación").click()
            page.wait_for_selector("#embed dialog.compiler-dialog", state="detached", timeout=5000)

            def remount(view, **extra):
                # Cada panel con su prefijo: sin él mandaría el default 'kb'.
                opts = {"view": view, "theme": "light", "storageKey": "panel-" + view.replace("/", "-")}
                opts.update(extra)
                page.evaluate("""(o) => { window.__viewEmbed = window.__mountView(document.getElementById('embed'), o); }""", opts)

            # workspace/node: catálogo e índice del servidor; al montar sobre
            # el mismo contenedor, el mapa anterior queda desmontado.
            remount("workspace/node", storageKey="panel-ws")
            # El h1 arranca en «Workspace» y pasa al primer nodo al llegar el catálogo.
            page.wait_for_function(
                "() => document.querySelector('.workspace-header-title h1')?.textContent.includes('main-board')",
                timeout=30000)
            page.wait_for_selector(".workspace-doc-header h2", timeout=30000)
            assert page.locator(".workspace-doc-header h2").inner_text() == "Main board"
            assert page.locator("#embed .react-flow__node").count() == 0

            # documents/flow y models/diagram: nodos por documento y por clase.
            remount("documents/flow")
            page.wait_for_selector('#embed .flow-node[data-doc="task-onboarding"]', timeout=30000)
            assert page.locator('#embed .flow-node[data-doc="main-board"]').count() == 1

            remount("models/diagram")
            page.wait_for_selector('#embed .class-node[data-class="TaskDoc"]', timeout=30000)
            assert page.locator('#embed .class-node[data-class="BoardDoc"]').count() == 1
            assert page.locator("#embed .workspace-header-title").count() == 0

            # draft/tree: el selector de clase se puebla desde /api/schema.
            remount("draft/tree", storageKey="panel-tree")
            page.wait_for_selector("#embed .brainstorm", timeout=30000)
            page.get_by_role("button", name="＋ Primera idea").click()
            page.wait_for_selector("#embed .idea-node select option[value='TaskDoc']", state="attached", timeout=10000)
            values = page.evaluate(
                "() => [...document.querySelectorAll('#embed .idea-node select option')].map(o => o.value)")
            assert "TaskDoc" in values and "BoardDoc" in values, values
            stored = page.evaluate("""() => Object.fromEntries(
              Object.keys(localStorage).map(k => [k, localStorage.getItem(k)]))""")
            assert "panel-tree-brainstorm-draft-v1" in stored, stored
            assert not [k for k in stored if k.startswith("kb-")], stored

            # workflow/deskops: se monta y muestra la alerta del servidor (503
            # sin desk): esa respuesta es el único error de consola esperado.
            remount("workflow/deskops")
            page.wait_for_selector("#embed .desk-heading", timeout=30000)
            page.wait_for_selector("#embed .desk-alert", timeout=30000)
            assert "Board.md" in page.locator("#embed .desk-alert").inner_text()

            # specs/notation por el camino genérico, con su spec inicial.
            remount("specs/notation", spec="state.diagram-sync-lifecycle")
            page.wait_for_selector('#embed [data-doc="SpecNodeDoc:state.diagram-sync-lifecycle.syncing"]', timeout=30000)
            assert page.locator("#embed .desk-heading").count() == 0

            # Una vista no registrada es un error explícito, no otra vista.
            message = page.evaluate("""() => {
              try { window.__mountView(document.getElementById('embed'), {view: 'nope/nope'}); return null; }
              catch (e) { return e.message; }
            }""")
            assert message and "vista desconocida" in message and "documents/map" in message, message
            # El panel anterior sigue vivo tras el intento fallido.
            assert page.locator("#embed .notation-catalog").count() == 1

            # unmount() deja el contenedor de la anfitriona como estaba: vacío y sin data-skin.
            page.evaluate("() => window.__viewEmbed.unmount()")
            page.wait_for_selector("#embed:empty", timeout=5000)
            panel = page.evaluate("() => document.getElementById('embed').dataset.skin || null")
            assert panel is None
            assert page.locator(".notation").count() == 0

            # Únicos errores tolerados: el 503 del Board de deskops, ya asertado.
            unexpected = [e for e in errors if "503" not in e]
            assert not unexpected, unexpected
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
