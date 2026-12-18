"""Aceptación: «Abrir un nodo y ver su documento, sus átomos y sus referencias».

Store real con un componente cuyo nodo `Writer` referencia a otro nodo del store y declara dos
atoms. En la vista Specs se selecciona el nodo: el panel nombra su documento (el SpecNodeDoc) y
lista sus refs y sus atoms, distinguidos; seguir la referencia abre el documento referido en el
workspace.
"""
import pytest

from acceptance_support import SPECS, build_store, spec_id
from e2e_notation_legibility import _serve, sync_playwright

SPEC = spec_id(SPECS["component"][0])
WRITER = f"SpecNodeDoc:{SPEC}.writer"
READER = f"SpecNodeDoc:{SPEC}.reader"
ATOMS = ["AtomDoc:atom-acceptance-writes", "AtomDoc:atom-acceptance-flushes"]


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    if sync_playwright is None:
        pytest.skip("playwright no está instalado")
    store = build_store(tmp_path_factory.mktemp("acceptance-node"), ["component"])
    process, base = _serve(store)
    yield base
    process.terminate()
    process.wait(timeout=10)


def test_selecting_a_node_shows_its_document_its_atoms_and_its_references(served):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{served}/specs/notation?spec={SPEC}")
        page.wait_for_selector(f'.react-flow__node[data-id="{WRITER}"]', timeout=30000)
        assert page.locator(".notation-node-panel").count() == 0  # sin selección no hay panel
        page.locator(f'.react-flow__node[data-id="{WRITER}"] .glyph').click()
        panel = page.locator(".notation-node-panel")
        panel.wait_for(timeout=15000)
        # Su documento: el panel es el del SpecNodeDoc del nodo.
        assert panel.get_attribute("data-node") == WRITER
        assert "Writer" in panel.locator("strong").text_content()
        # Sus referencias y sus átomos, cada uno con su tipo.
        links = panel.locator("a[data-ref]")
        found = links.evaluate_all("els => els.map(e => [e.dataset.ref, e.dataset.kind])")
        assert sorted(found) == sorted([[READER, "ref"], [ATOMS[0], "atom"], [ATOMS[1], "atom"]]), found
        # El otro nodo no tiene refs ni atoms: su panel lo dice, no inventa.
        page.locator(f'.react-flow__node[data-id="{READER}"] .glyph').click()
        page.wait_for_function("r => document.querySelector('.notation-node-panel')?.dataset.node === r", arg=READER, timeout=15000)
        assert page.locator(".notation-node-panel a[data-ref]").count() == 0
        assert "Sin refs ni atoms" in page.locator(".notation-node-panel").text_content()
        # Volver al nodo y seguir la referencia: abre el documento referido en el workspace.
        page.locator(f'.react-flow__node[data-id="{WRITER}"] .glyph').click()
        page.wait_for_function("r => document.querySelector('.notation-node-panel')?.dataset.node === r", arg=WRITER, timeout=15000)
        page.locator(f'.notation-node-panel a[data-ref="{READER}"]').click()
        page.wait_for_url("**/workspace/node?id=*", timeout=30000)
        assert READER in page.url.replace("%3A", ":")
        page.wait_for_selector(".workspace-header-title", timeout=30000)
        assert page.locator(".workspace-header-title").text_content().endswith(READER)
        assert page.locator(".workspace-tab-btn.active").text_content().strip() == "Documento"
        assert not errors, errors
        browser.close()
