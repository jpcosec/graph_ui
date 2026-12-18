"""Aceptación: «Editar un documento desde el diagrama en la vista Specs, guardado en el store».

Store real y servidor real; en Chromium se selecciona un nodo del lienzo de Specs y se edita su
título y su descripción en el panel del nodo. Después se lee el documento por sldb y trae el valor
nuevo. Un segundo caso cubre el conflicto: otro cliente cambia el documento mientras el panel lo
tiene abierto y el guardado se rechaza sin pisar lo del otro.
"""
import json
import urllib.request

import pytest

from acceptance_support import SPECS, build_store, spec_id
from e2e_notation_legibility import _serve, sync_playwright

SPEC = spec_id(SPECS["component"][0])
WRITER = f"SpecNodeDoc:{SPEC}.writer"
READER = f"SpecNodeDoc:{SPEC}.reader"


@pytest.fixture()
def served(tmp_path):
    if sync_playwright is None:
        pytest.skip("playwright no está instalado")
    store = build_store(tmp_path, ["component"])
    process, base = _serve(store)
    yield store, base
    process.terminate()
    process.wait(timeout=10)


def stored(store, doc):
    from sldb.api import StoreLocation
    return StoreLocation.at(store).indexed_payload("SpecNodeDoc", doc.split(":", 1)[1])["payload"]


def open_node(page, base, doc):
    page.goto(f"{base}/specs/notation?spec={SPEC}")
    page.wait_for_selector(f'.react-flow__node[data-id="{doc}"]', timeout=30000)
    page.locator(f'.react-flow__node[data-id="{doc}"] .glyph').click()
    page.locator(".notation-node-panel").wait_for(timeout=15000)
    # el campo se habilita cuando el panel ya trae la revisión del documento
    page.wait_for_selector('[data-testid="notation-edit-title"]:not([disabled])', timeout=15000)


def test_editing_a_node_on_the_specs_canvas_is_saved_in_the_store(served):
    store, base = served
    assert stored(store, WRITER)["title"] == "Writer"
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        open_node(page, base, WRITER)
        page.fill('[data-testid="notation-edit-title"]', "Escritor")
        page.click('[data-testid="notation-edit-title-save"]')
        # el lienzo se redibuja con el título nuevo y el nodo sigue seleccionado
        page.wait_for_function("d => document.querySelector('.notation-node-panel')?.dataset.node === d && "
                               "document.querySelector('.notation-node-panel strong')?.textContent === 'Escritor'",
                               arg=WRITER, timeout=30000)
        page.fill('[data-testid="notation-edit-description"]', "Escribe el buffer")
        page.click('[data-testid="notation-edit-description-save"]')
        page.wait_for_function("() => document.querySelector('[data-testid=\"notation-edit-status\"]')?.dataset.status === 'saved'",
                               timeout=30000)
        assert not errors, errors
        browser.close()
    payload = stored(store, WRITER)
    assert payload["title"] == "Escritor"
    assert payload["description"] == "Escribe el buffer"
    assert payload["refs"] == [READER]  # lo demás del documento queda como estaba


def test_a_stale_edit_is_rejected_and_does_not_overwrite_the_other_change(served):
    store, base = served
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        open_node(page, base, WRITER)
        # otro cliente edita el mismo documento después de que el panel lo abrió
        node = json.load(urllib.request.urlopen(f"{base}/api/workspace/node?id={WRITER}"))
        req = urllib.request.Request(f"{base}/api/workspace/field", method="POST", headers={"Content-Type": "application/json"},
                                     data=json.dumps({"id": WRITER, "field_path": "title", "value": "Otro",
                                                      "revision": node["context"]["file_revision"]}).encode())
        assert json.load(urllib.request.urlopen(req))["ok"]
        page.fill('[data-testid="notation-edit-title"]', "Mío")
        page.click('[data-testid="notation-edit-title-save"]')
        status = page.locator('[data-testid="notation-edit-status"]')
        page.wait_for_function("() => document.querySelector('[data-testid=\"notation-edit-status\"]')?.dataset.status === 'conflict'",
                               timeout=30000)
        assert "cambió" in status.text_content()
        # lo escrito sigue a la vista para que la persona decida
        assert page.input_value('[data-testid="notation-edit-title"]') == "Mío"
        browser.close()
    assert stored(store, WRITER)["title"] == "Otro"
