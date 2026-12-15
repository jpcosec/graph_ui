"""Humo de `specir ux extract` + `specir ux coverage` sobre un repo sintético mínimo.

Es el mismo flujo que corre el job `ux-coverage` de .github/workflows/ci.yml (store
temporal, nunca el .sldb del repo), reducido a una Button TSX y una prueba e2e que la
usa por data-testid. Requiere el specir instalado por .github/requirements-suite.txt y
las gramáticas del extra `code` de sldb; sin alguna de las dos se salta, no falla.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

BUTTON = """\
export function PublishButton() {
  const handlePublish = () => {};
  return <button data-testid="publish-button" aria-label="Publicar" onClick={handlePublish}>Publicar</button>;
}
"""

E2E = """\
from playwright.sync_api import Page


def test_publicar(page: Page):
    page.get_by_test_id("publish-button").click()
"""


def _specir() -> Path:
    candidate = Path(sys.executable).with_name("specir")
    found = candidate if candidate.exists() else shutil.which("specir")
    if not found:
        pytest.skip("specir no está instalado (requirements-suite.txt)")
    return Path(found)


def _run(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=300)


def test_ux_extract_y_coverage_sobre_repo_sintetico(tmp_path: Path):
    specir = _specir()
    # `ux coverage` puede aún no existir en el specir instalado: se salta en vez de romper.
    probe = _run(str(specir), "ux", "coverage", "--help", cwd=tmp_path)
    if probe.returncode != 0:
        pytest.skip(f"specir sin `ux coverage`: {probe.stdout} {probe.stderr}")
    pytest.importorskip("tree_sitter_typescript")
    pytest.importorskip("tree_sitter_python")

    from sldb.api import init_store

    root = tmp_path / "repo"
    (root / "frontend").mkdir(parents=True)
    (root / "frontend" / "PublishButton.tsx").write_text(BUTTON, encoding="utf-8")
    tests = root / "tests"
    tests.mkdir()
    (tests / "e2e_publicar.py").write_text(E2E, encoding="utf-8")

    store = tmp_path / "store-proj"
    store.mkdir()
    store_path = init_store(path=store).store_path
    install = _run(sys.executable, "-m", "specir.install", "--store", str(store_path), cwd=root)
    assert install.returncode == 0, install.stdout + install.stderr

    extract = _run(str(specir), "ux", "extract", str(root), "--store", str(store_path), cwd=root)
    assert extract.returncode == 0, extract.stdout + extract.stderr
    assert "controls with locator:" in extract.stdout

    coverage = _run(
        str(specir), "ux", "coverage",
        "--store", str(store_path), "--tests", str(tests), "--format", "md",
        cwd=root,
    )
    assert coverage.returncode == 0, coverage.stdout + coverage.stderr
    out = coverage.stdout
    assert out.startswith("# Cobertura e2e de controles por vista")
    assert "Cobertura total:" in out
    assert "publish-button" in out
    assert "| sí |" in out
    assert "get_by_test_id('publish-button')" in out
