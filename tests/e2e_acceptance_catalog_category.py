"""Aceptación: «Navegar el catálogo por categoría».

A diferencia de tests/e2e_mindmap_notation.py (que solo recorre la categoría vacía), aquí los
specs traen `category` (la escribe `sldb notations sync --catalog` desde un vistas.yml): el
catálogo los agrupa por esas categorías y se navega de una a otra, abriendo spec tras spec.
"""
from collections import defaultdict

import pytest

from acceptance_support import SPECS, build_store, spec_id
from e2e_notation_legibility import _serve, sync_playwright


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    if sync_playwright is None:
        pytest.skip("playwright no está instalado")
    store = build_store(tmp_path_factory.mktemp("acceptance-catalog"))
    process, base = _serve(store)
    yield base
    process.terminate()
    process.wait(timeout=10)


def test_the_catalog_is_navigated_by_non_empty_categories(served):
    expected = defaultdict(set)
    for source, category in SPECS.values():
        expected[category].add(spec_id(source))
    assert len(expected) >= 3 and "" not in expected
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{served}/specs/notation")
        page.wait_for_selector(".notation-catalog button", timeout=30000)
        groups = page.locator(".notation-catalog section:not(.notation-legend)")
        # Los encabezados son las categorías de los specs, no «sin categoría».
        headings = [h.strip() for h in page.locator(".notation-catalog section:not(.notation-legend) > h3").all_text_contents()]
        assert sorted(headings) == sorted(expected), headings
        assert groups.count() == len(expected)
        # Cada categoría lista exactamente sus specs.
        for index, heading in enumerate(headings):
            listed = set(groups.nth(index).locator("button").evaluate_all("els => els.map(e => e.dataset.spec)"))
            assert listed == expected[heading], (heading, listed)
        # Navegar: por cada categoría, abrir cada uno de sus specs y verlo dibujado.
        for heading in sorted(expected):
            for spec in sorted(expected[heading]):
                page.locator(f'.notation-catalog [data-spec="{spec}"]').click()
                page.wait_for_selector(f'[data-spec="{spec}"][aria-current="true"]', timeout=30000)
                page.wait_for_selector(f'.react-flow__node[data-id^="SpecNodeDoc:{spec}."], .lane-head[data-lane^="SpecNodeDoc:{spec}."], .notation-grid',
                                       timeout=30000)
                # El spec activo vive dentro del grupo de su categoría.
                active = page.locator(f'.notation-catalog section:has(> h3:text-is("{heading}")) [aria-current="true"]')
                assert active.get_attribute("data-spec") == spec
        assert not errors, errors
        browser.close()
