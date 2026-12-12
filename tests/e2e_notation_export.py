"""E2E: del spec sale un .svg y un .html autocontenido que se abren sin servidor (G-B2).

- GET /api/notation/export?spec=..&format=svg|html: el SVG es el de exportSvg (mismo layout que
  la vista) y el HTML lo envuelve inline (sin script/link/fetch/importmap: nada que pedirle a un
  servidor), con título y zoom/arrastre inline.
- El HTML abierto como file:// en Chromium muestra el SVG, no pide nada por red y el zoom/arrastre
  funcionan; las posiciones relativas de los nodos son las de la vista interactiva (centros de caja
  normalizados por la caja envolvente de cada dibujo: la medida del servidor es la aproximada de
  notation-layout.mjs y la de la vista la del canvas, el pad y la escala del lienzo se cancelan).
- El botón «Exportar HTML» de la barra descarga el mismo HTML generado en el cliente.
"""
import json
import re
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

from e2e_notation_legibility import _serve, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "notation-activity" / "activity-lanes.yml"
SPEC = "activity.lanes-notes-merge"
# Tolerancia en centros normalizados (0..1 de la caja del dibujo): servidor y vista miden el texto
# distinto (aproximada vs. canvas), así que las cajas no son idénticas, pero el dibujo es el mismo.
TOL = 0.08


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    if sync_playwright is None:
        pytest.skip("playwright no está instalado")
    root = tmp_path_factory.mktemp("notation-export")
    shutil.copy(FIXTURE, root / FIXTURE.name)
    subprocess.run(["sldb", "stores", "init", "--path", str(root)], check=True, capture_output=True)
    subprocess.run(["sldb", "notations", "sync", "--spec", FIXTURE.name, "--store", ".sldb"], cwd=root, check=True, capture_output=True)
    return root / ".sldb"


@pytest.fixture(scope="module")
def served(store):
    process, base = _serve(store)
    yield process, base
    process.terminate()
    process.wait(timeout=10)


def _get(base, path):
    try:
        with urllib.request.urlopen(base + path, timeout=60) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, exc.read()


def _node_boxes(svg):
    boxes = {}
    for attrs in re.findall(r'<g class="nv-node[^"]*"([^>]*)>', svg):
        data = dict(re.findall(r'([\w-]+)="([^"]*)"', attrs))
        boxes[data["data-id"]] = {k: float(data[f"data-{k}"]) for k in ("x", "y", "w", "h")}
    return boxes


def _normalized(boxes):
    x0, y0 = min(b["x"] for b in boxes.values()), min(b["y"] for b in boxes.values())
    x1 = max(b["x"] + b["w"] for b in boxes.values()) - x0
    y1 = max(b["y"] + b["h"] for b in boxes.values()) - y0
    return {i: (((b["x"] + b["w"] / 2) - x0) / x1, ((b["y"] + b["h"] / 2) - y0) / y1) for i, b in boxes.items()}


INTERACTIVE_BOXES = r"""() => [...document.querySelectorAll('.react-flow__node')].map(n => {
  const r = n.getBoundingClientRect();
  return {id: n.dataset.id, x: r.left, y: r.top, w: r.width, h: r.height};
})"""


def test_export_route_serves_svg_and_self_contained_html(served):
    _process, base = served
    quoted = urllib.parse.quote(SPEC)
    status, headers, html = _get(base, f"/api/notation/export?spec={quoted}&format=html")
    assert status == 200, html.decode(errors="replace")[:500]
    assert headers["Content-Type"].startswith("text/html")
    assert f'{SPEC}.html' in headers["Content-Disposition"]
    page = html.decode()
    assert page.startswith("<!doctype html>") and "<svg" in page and 'class="nv-node' in page
    assert "<h1>" in page and "<title>" in page
    assert not re.search(r"<script[^>]+src=|<link\b|importmap|fetch\(|@import|<img\b", page, re.I), page[:500]

    status, headers, svg = _get(base, f"/api/notation/export?spec={quoted}&format=svg")
    assert status == 200, svg.decode(errors="replace")[:500]
    assert headers["Content-Type"].startswith("image/svg+xml")
    text = svg.decode()
    assert text.startswith("<svg ") and _node_boxes(text), text[:200]
    assert set(_node_boxes(text)) == set(_node_boxes(page)), "el HTML envuelve exactamente este SVG"

    status, _h, body = _get(base, "/api/notation/export?format=html")
    assert status == 400 and b"spec es obligatorio" in body
    status, _h, body = _get(base, f"/api/notation/export?spec={quoted}&format=pdf")
    assert status == 400 and b"format debe ser svg o html" in body


def test_html_opens_as_file_without_server_at_the_same_relative_positions(served, tmp_path):
    _process, base = served
    status, _h, html = _get(base, f"/api/notation/export?spec={urllib.parse.quote(SPEC)}&format=html")
    assert status == 200
    exported = _node_boxes(_get(base, f"/api/notation/export?spec={urllib.parse.quote(SPEC)}&format=svg")[2].decode())
    file_path = tmp_path / "lector.html"
    file_path.write_bytes(html)

    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        # La vista interactiva: las cajas que dibuja React Flow para este spec.
        page = browser.new_page(viewport={"width": 1800, "height": 1200})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{base}/specs/notation")
        page.wait_for_selector(".notation-catalog button", timeout=30000)
        page.click(f'[data-spec="{SPEC}"]')
        page.wait_for_selector(".notation-canvas .react-flow__node .glyph", timeout=30000)
        page.wait_for_timeout(700)
        interactive = {b["id"]: b for b in page.evaluate(INTERACTIVE_BOXES)}
        assert interactive, "la vista no dibujó nodos"

        # El botón descarga el HTML generado en el cliente, con el mismo dibujo.
        with page.expect_download(timeout=30000) as download:
            page.click('[data-export="html"]')
        button_file = tmp_path / "boton.html"
        download.value.save_as(str(button_file))
        from_button = _node_boxes(button_file.read_text())
        assert set(from_button) == set(exported), (set(from_button) ^ set(exported))
        assert not errors, errors
        page.close()

        # El .html de la ruta, como file:// y sin servidor de por medio.
        page = browser.new_page(viewport={"width": 1800, "height": 1200})
        requests, errors = [], []
        page.on("request", lambda r: requests.append(r.url))
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(file_path.as_uri())
        page.wait_for_selector("#stage svg .nv-node", timeout=15000)
        assert page.locator("#stage svg .nv-node").count() == len(exported)
        assert all(url.startswith("file:") for url in requests), requests
        assert page.locator("h1").inner_text()
        before = page.evaluate("() => document.getElementById('stage').style.transform")
        page.mouse.move(600, 500)
        page.mouse.wheel(0, -600)
        page.wait_for_timeout(200)
        zoomed = page.evaluate("() => document.getElementById('stage').style.transform")
        assert zoomed != before, "el zoom con la rueda no cambió el dibujo"
        page.mouse.move(400, 400)
        page.mouse.down()
        page.mouse.move(520, 460, steps=5)
        page.mouse.up()
        page.wait_for_timeout(200)
        assert page.evaluate("() => document.getElementById('stage').style.transform") != zoomed, "el arrastre no desplazó el dibujo"
        assert not errors, errors
        browser.close()

    common = set(exported) & set(interactive)
    assert common, (set(exported) ^ set(interactive))
    want, got = _normalized(interactive), _normalized(exported)
    worst = max(((abs(want[i][0] - got[i][0]), abs(want[i][1] - got[i][1]), i) for i in common))
    for i in common:
        assert abs(want[i][0] - got[i][0]) <= TOL and abs(want[i][1] - got[i][1]) <= TOL, (i, want[i], got[i])
    assert worst[0] <= TOL and worst[1] <= TOL, worst
