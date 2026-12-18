"""Aceptación: «Ver cualquiera de los 8 tipos de diagrama del store, con su notación».

Un store real con un spec de cada uno de los 8 tipos (class, sequence, state, component,
activity, deployment, component_view_matrix, reflection), un servidor real y Chromium: cada spec
se abre en la vista Specs desde el catálogo y se comprueba que se dibuja con los glifos de SU
notación (los que `/api/notation/view` resuelve para ese spec), no con un dibujo genérico.
"""
import json
import urllib.request

import pytest

from acceptance_support import SPECS, build_store, spec_id
from e2e_notation_legibility import _serve, sync_playwright

DIAGRAM_TYPES = {"activity": "activity", "class": "class", "component": "component", "deployment": "deployment",
                 "matrix": "component_view_matrix", "reflection": "reflection", "sequence": "sequence", "state": "state"}


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    if sync_playwright is None:
        pytest.skip("playwright no está instalado")
    store = build_store(tmp_path_factory.mktemp("acceptance-types"))
    process, base = _serve(store)
    yield base
    process.terminate()
    process.wait(timeout=10)


def _view(base, spec):
    with urllib.request.urlopen(f"{base}/api/notation/view?spec={spec}", timeout=60) as response:
        return json.load(response)


def test_the_store_holds_the_eight_diagram_types(served):
    assert len(SPECS) == 8 and set(DIAGRAM_TYPES) == set(SPECS)
    notations = {_view(served, spec_id(source))["notation"] for source, _category in SPECS.values()}
    assert len(notations) == 8, notations  # cada tipo con su propia notación


@pytest.mark.parametrize("kind", sorted(SPECS))
def test_each_diagram_type_is_drawn_with_its_notation(served, kind):
    spec = spec_id(SPECS[kind][0])
    view = _view(served, spec)
    notation = str(view["notation"]).removeprefix("NotationDoc:")
    assert notation and view["nodes"], view.keys()
    expected = {n["glyph"] for n in view["nodes"]}  # GlyphDoc:<notación>.<glifo>
    assert all(g.startswith(f"GlyphDoc:{notation}.") for g in expected), expected
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{served}/specs/notation")
        page.wait_for_selector(".notation-catalog button", timeout=30000)
        entry = page.locator(f'.notation-catalog [data-spec="{spec}"]')
        assert entry.get_attribute("data-kind") == "spec"
        assert DIAGRAM_TYPES[kind] in entry.text_content()
        entry.click()
        # La barra dice con qué notación se dibuja el spec.
        page.wait_for_function("s => document.querySelector('.notation-meta')?.textContent.includes(s)", arg=notation, timeout=30000)
        assert not page.locator(".notation-notices").count(), page.locator(".notation-notices").text_content()
        if kind == "sequence":
            page.wait_for_selector(f'.lane-head[data-lane^="SpecNodeDoc:{spec}."]', timeout=30000)
            assert page.locator(".lane-head").count() == len([n for n in view["nodes"] if n["glyph"].endswith(".actor") or n["glyph"].endswith(".participant")])
        elif kind == "matrix":
            page.wait_for_selector(".notation-grid", timeout=30000)
            assert page.locator(".notation-grid td.is-filled").count() > 0
        else:
            page.wait_for_selector(f'.notation-canvas .react-flow__node[data-id^="SpecNodeDoc:{spec}."]', timeout=30000)
            drawn = set(page.locator(".notation-canvas .glyph[data-glyph]").evaluate_all("els => els.map(e => e.dataset.glyph)"))
            assert drawn - {''} == expected, (drawn, expected)  # '' = carril de partición, sin glifo propio
        # La leyenda del catálogo es la de la notación del spec.
        assert page.locator(".notation-legend").count() == 1
        assert not errors, errors
        browser.close()
