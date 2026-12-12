"""E2E de la vista de notación embebida: mount() en una página ajena, sin shell.

El store temporal real es el mismo que en tests/e2e_mindmap_notation.py (dos
pilotos sincronizados con `sldb notations sync`). La diferencia es la página:
tests/fixtures/embed/host.html no es el shell de mindmap — no hay topbar,
router ni diálogos —, solo un contenedor y una llamada a
mount(contenedor, {baseUrl, spec, theme}). Como host.html vive fuera del
árbol estático que sirve serve.py, esta prueba lo entrega tal cual en la ruta
/host.html del mismo origen que la API (ruta fuera de mindmap, vía route de
Playwright) y comprueba lo mismo que el caso básico del shell: lista el
catálogo, dibuja el spec pedido, cambia de spec, «Ver todo» encuadra y no hay
errores de página.
"""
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

PORT = 8171


def _store():
    pilots = [PILOTS / "state-diagram-sync-lifecycle.yml", PILOTS / "class-sldb-models.yml"]
    root = Path(tempfile.mkdtemp(prefix="kb-e2e-embed-notation-"))
    for pilot in pilots:
        shutil.copy(pilot, root / pilot.name)
    subprocess.run(["sldb", "stores", "init", "--path", str(root)], check=True, capture_output=True)
    subprocess.run(["sldb", "notations", "sync", *[a for p in pilots for a in ("--spec", p.name)], "--store", ".sldb"],
                   cwd=root, check=True, capture_output=True)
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


def test_two_embedded_panels_keep_their_theme_and_spec_without_touching_html():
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
            page.goto(f"http://127.0.0.1:{PORT}/host.html?spec=state.diagram-sync-lifecycle&theme=dark&storageKey=panel-a")
            page.wait_for_selector("#embed .notation-canvas .glyph", timeout=20000)
            page.wait_for_timeout(700)

            # Segundo panel en la misma página: tema y prefijo propios.
            page.evaluate("""() => {
              const div = document.createElement('div');
              div.id = 'embed-b'; div.style.height = '600px';
              document.body.appendChild(div);
              window.__mountB = window.__mountNotation(div, {
                spec: 'class.sldb-models', theme: 'light', storageKey: 'panel-b'});
            }""")
            page.wait_for_selector('#embed-b [data-doc="SpecNodeDoc:class.sldb-models.SpecDoc"]', timeout=20000)
            page.wait_for_timeout(700)

            # El tema vive en cada contenedor; el <html> de la anfitriona no cambia.
            skins = page.evaluate("""() => ({
              html: document.documentElement.dataset.skin || null,
              a: document.getElementById('embed').dataset.skin,
              b: document.getElementById('embed-b').dataset.skin,
              panelA: getComputedStyle(document.querySelector('#embed .notation-catalog')).getPropertyValue('--surface-panel').trim(),
              panelB: getComputedStyle(document.querySelector('#embed-b .notation-catalog')).getPropertyValue('--surface-panel').trim(),
            })""")
            assert skins == {"html": None, "a": "dark", "b": "light", "panelA": "#1a2233", "panelB": "#fff"}, skins
            assert page.locator('#embed [data-doc="SpecNodeDoc:state.diagram-sync-lifecycle.syncing"]').count() == 1

            # Cada panel elige un spec distinto y ambos quedan activos a la vez:
            # ninguno pisa al otro, y nada se escribió en las claves `kb-` de siempre.
            page.locator('#embed [data-spec="class.sldb-models"]').click()
            page.locator('#embed-b [data-spec="state.diagram-sync-lifecycle"]').click()
            page.wait_for_selector('#embed [data-doc="SpecNodeDoc:class.sldb-models.SpecDoc"]', timeout=20000)
            page.wait_for_selector('#embed-b [data-doc="SpecNodeDoc:state.diagram-sync-lifecycle.syncing"]', timeout=20000)
            page.locator("#embed .notation-minimap-toggle").click()
            page.wait_for_timeout(300)
            stored = page.evaluate("""() => Object.fromEntries(
              Object.keys(localStorage).map(k => [k, localStorage.getItem(k)]))""")
            assert stored.get("panel-a-notation-spec") == "class.sldb-models", stored
            assert stored.get("panel-b-notation-spec") == "state.diagram-sync-lifecycle", stored
            assert stored.get("panel-a-notation-minimap") == "1", stored
            assert "panel-b-notation-minimap" not in stored, stored
            assert "panel-a-brainstorm-draft-v1" in stored and "panel-b-brainstorm-draft-v1" in stored, stored
            assert not [k for k in stored if k.startswith("kb-")], stored
            assert page.locator("#embed .notation-catalog button.active").get_attribute("data-spec") == "class.sldb-models"
            assert page.locator("#embed-b .notation-catalog button.active").get_attribute("data-spec") == "state.diagram-sync-lifecycle"
            assert not errors, errors
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)


def test_embedded_notation_view_lists_draws_switches_and_fits_without_shell():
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
            # host.html tal cual, en una ruta fuera de mindmap y sin el shell.
            page.route("**/host.html*", lambda route: route.fulfill(
                content_type="text/html", body=HOST.read_text(encoding="utf-8")))
            page.goto(f"http://127.0.0.1:{PORT}/host.html?spec=state.diagram-sync-lifecycle")
            page.wait_for_selector(".notation-catalog button", timeout=20000)

            # Sin cascarón: nada del shell (topbar de vistas, outlet) en la página ajena.
            assert page.locator(".topbar, .view-outlet").count() == 0
            assert page.locator("#root").count() == 0
            assert HOST.read_text(encoding="utf-8").count("mount(document.getElementById") == 1

            headings = page.locator(".notation-catalog section:not(.notation-legend) > h3").all_inner_texts()
            assert [h.lower() for h in headings] == ["sin categoría"], headings
            assert page.locator(".notation-catalog button").count() == 2

            # El spec de la opción `spec` de mount() se dibuja sin tocar el catálogo.
            page.wait_for_selector(".notation-canvas .glyph", timeout=20000)
            page.wait_for_timeout(700)
            assert page.locator(".notation-canvas .glyph").count() == 7
            container = page.locator('[data-doc="SpecNodeDoc:state.diagram-sync-lifecycle.syncing"]')
            assert "is-container" in container.get_attribute("class")
            assert page.locator('[data-doc="SpecNodeDoc:state.diagram-sync-lifecycle.idle"] [data-marker="initial"]').count() == 1
            assert page.locator(".react-flow__edge").count() == 8
            assert page.locator(".notation-notices").count() == 0
            from e2e_notation_legibility import assert_nodes_framed
            assert_nodes_framed(page)  # «Ver todo»: cada nodo completo en el lienzo, con margen

            page.click('[data-spec="class.sldb-models"]')
            page.wait_for_selector('[data-doc="SpecNodeDoc:class.sldb-models.SpecDoc"]', timeout=20000)
            page.wait_for_timeout(700)
            assert_nodes_framed(page)
            attrs = page.locator('[data-doc="SpecNodeDoc:class.sldb-models.SpecDoc"] .glyph-compartment li').all_inner_texts()
            assert "id: str" in attrs and any(a.startswith("nodes:") for a in attrs), attrs
            assert not errors, errors

            # unmount() deja el contenedor de la anfitriona como estaba: vacío.
            page.evaluate("() => window.__notationEmbed.unmount()")
            page.wait_for_selector("#embed:empty", timeout=5000)
            assert page.locator(".notation").count() == 0
            assert not errors, errors
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
