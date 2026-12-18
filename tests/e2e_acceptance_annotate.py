"""Aceptación: «Anotar un diagrama o un nodo desde la vista Specs, guardado en el store».

Store real y servidor real; en Chromium se anota un nodo desde su panel y el diagrama desde la
barra. Después se leen las dos anotaciones del store por sldb (`list_annotations`), y tras
recargar la página el panel del nodo vuelve a listar la suya.
"""
import pytest

from acceptance_support import SPECS, build_store, spec_id
from e2e_notation_legibility import _serve, sync_playwright

SPEC = spec_id(SPECS["component"][0])
WRITER = f"SpecNodeDoc:{SPEC}.writer"
DIAGRAM = f"SpecDoc:{SPEC}"


@pytest.fixture()
def served(tmp_path):
    if sync_playwright is None:
        pytest.skip("playwright no está instalado")
    store = build_store(tmp_path, ["component"])
    process, base = _serve(store, pythonpath=True)  # PYTHONPATH del entorno: mindmap del worktree, no el instalado
    yield store, base
    process.terminate()
    process.wait(timeout=10)


def open_node(page, base):
    page.goto(f"{base}/specs/notation?spec={SPEC}")
    page.wait_for_selector(f'.react-flow__node[data-id="{WRITER}"]', timeout=30000)
    page.locator(f'.react-flow__node[data-id="{WRITER}"] .glyph').click()
    page.locator(".notation-node-panel").wait_for(timeout=15000)


def annotate(page, section, text):
    page.fill(f'[data-testid="{section}-text"]', text)
    page.click(f'[data-testid="{section}-add"]')
    page.wait_for_function("s => document.querySelector(`[data-testid=\"${s}-status\"]`)?.dataset.status === 'saved'",
                           arg=section, timeout=30000)


def test_annotating_a_node_and_the_diagram_is_saved_in_the_store(served):
    from sldb.api import list_annotations
    store, base = served
    assert list_annotations(store, WRITER) == []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        open_node(page, base)
        annotate(page, "notation-node-annotations", "El escritor debería validar")
        # la lista del panel muestra lo guardado
        assert "El escritor debería validar" in page.locator('.notation-node-panel [data-testid="notation-annotation"]').first.text_content()
        page.click('[data-testid="notation-diagram-annotations-toggle"]')
        annotate(page, "notation-diagram-annotations", "Falta un componente de logging")
        assert not errors, errors
        # recargar: el panel del nodo vuelve a listar su anotación desde el store
        open_node(page, base)
        page.wait_for_selector('.notation-node-panel [data-testid="notation-annotation"]', timeout=15000)
        panel = page.locator('.notation-node-panel [data-testid="notation-node-annotations"]')
        assert panel.get_attribute("data-count") == "1"
        assert "El escritor debería validar" in panel.text_content()
        browser.close()
    node_notes = list_annotations(store, WRITER)
    diagram_notes = list_annotations(store, DIAGRAM)
    assert [(a["body"], a["creator"], a["target"]) for a in node_notes] == [("El escritor debería validar", "graph_ui", WRITER)]
    assert [(a["body"], a["target"]) for a in diagram_notes] == [("Falta un componente de logging", DIAGRAM)]
