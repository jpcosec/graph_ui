"""The GitHub Actions workflow runs the same suite this repo documents (CLAUDE.md, README).

CI is the only place the suite runs on a machine that is not an agent's; these checks keep
the workflow from silently dropping a part of it (the e2e job, the review-workbench toolchain)
or drifting from the commands the review-workbench tests run locally.
"""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
SUITE = ROOT / ".github" / "requirements-suite.txt"


def _runs(job):
    return [step["run"] for step in job["steps"] if "run" in step]


def _jobs():
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]


def test_mindmap_job_runs_pytest_without_e2e_and_every_node_test():
    runs = _runs(_jobs()["mindmap"])
    assert any("pytest tests" in r and "--ignore-glob='tests/e2e_*'" in r for r in runs)
    assert "node --test tests/*.test.mjs" in runs
    # tests/test_review_workbench.py fails without node_modules: npm ci comes before pytest.
    pytest_step = next(i for i, r in enumerate(runs) if "pytest tests" in r)
    assert "npm ci" in runs[:pytest_step]
    npm_ci = next(s for s in _jobs()["mindmap"]["steps"] if s.get("run") == "npm ci")
    assert npm_ci["working-directory"] == "UIs/graph_ui/apps/review-workbench"


def test_review_workbench_job_runs_the_toolchain_the_local_tests_run():
    job = _jobs()["review-workbench"]
    assert job["defaults"]["run"]["working-directory"] == "apps/review-workbench"
    runs = _runs(job)
    local = (ROOT / "tests" / "test_review_workbench.py").read_text(encoding="utf-8")
    assert runs[0] == "npm ci"
    # Same commands as tests/test_review_workbench.py, which fails without node_modules.
    for command, local_args in [
        ("npx tsc -p tsconfig.app.json --noEmit", '"npx", "tsc", "-p", "tsconfig.app.json", "--noEmit"'),
        ("npx vitest run", '"npx", "vitest", "run"'),
        ("node scripts/lint-architecture.mjs", '"node", "scripts/lint-architecture.mjs"'),
    ]:
        assert command in runs
        assert local_args in local


def test_graph_editor_job_builds_surface_core_from_the_sibling_sldb_checkout():
    """frontends/graph-editor depends on @sldb/surface-core by file:../../../../sldb/...
    (see its package.json), and surface-core exports its built dist/, so CI must check out
    sldb beside UIs/graph_ui, run build:core there, and only then the editor toolchain."""
    import json
    import posixpath

    job = _jobs()["graph-editor"]
    assert job["defaults"]["run"]["working-directory"] == "UIs/graph_ui/frontends/graph-editor"
    checkouts = [s for s in job["steps"] if s.get("uses", "").startswith("actions/checkout")]
    assert {s["with"]["path"] for s in checkouts} == {"UIs/graph_ui", "sldb"}
    assert next(s["with"]["path"] for s in checkouts if s["with"].get("repository") == "jpcosec/sldb") == "sldb"
    # The CI layout is the workstation layout the file: dependency resolves against.
    package = json.loads((ROOT / "frontends/graph-editor/package.json").read_text(encoding="utf-8"))
    file_dep = package["dependencies"]["@sldb/surface-core"]
    assert file_dep == "file:../../../../sldb/surface/packages/surface-core"
    resolved = posixpath.normpath(posixpath.join("UIs/graph_ui/frontends/graph-editor", file_dep.removeprefix("file:")))
    assert resolved == "sldb/surface/packages/surface-core"
    setup_node = next(s for s in job["steps"] if s.get("uses", "").startswith("actions/setup-node"))
    assert setup_node["with"]["node-version"] == "22" and setup_node["with"]["cache"] == "npm"
    assert "UIs/graph_ui/frontends/graph-editor/package-lock.json" in setup_node["with"]["cache-dependency-path"]
    assert "sldb/surface/package-lock.json" in setup_node["with"]["cache-dependency-path"]
    steps = job["steps"]
    build_core = next(s for s in steps if s.get("working-directory") == "sldb/surface")
    assert build_core["run"].splitlines() == ["npm ci", "npm run build:core"]
    editor_runs = [s["run"] for s in steps if "run" in s and s.get("working-directory") != "sldb/surface"]
    assert editor_runs == ["npm ci", "npm run typecheck", "npm test", "npm run build"]
    # surface-core (its dist/) must exist before the editor installs/typechecks against it.
    assert steps.index(build_core) < next(i for i, s in enumerate(steps) if s.get("run") == "npm ci")


def test_e2e_job_is_separate_and_installs_chromium():
    runs = _runs(_jobs()["e2e"])
    assert any("playwright install --with-deps chromium" in r for r in runs)
    assert any("pytest tests/e2e_*.py" in r for r in runs)
    # The review-workbench e2e builds the app: without npm ci it would skip silently.
    assert "npm ci" in runs


def test_sibling_repos_come_from_git_main_branches_not_releases():
    """sldb, deskops and specir come from git; spec2viz is no longer a sibling (the Specs view
    resolves through sldb.api.notations)."""
    text = SUITE.read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if line and not line.startswith("#")]
    assert len(lines) == 3 and all("git+https://github.com/jpcosec/" in line for line in lines)
    assert [line.split(" @ ")[0] for line in lines] == ["structuredLanguageDB", "deskops", "specir"]
    assert "spec2viz" not in text


def test_python_jobs_cover_the_supported_floor():
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'requires-python = ">=3.12"' in pyproject
    for name in ("mindmap", "e2e"):
        assert _jobs()[name]["strategy"]["matrix"]["python-version"] == ["3.12", "3.13"]


def test_python_jobs_rebuild_the_derived_store_beside_deskops():
    """The store is derived (.sldb/store.yaml): it links ../../deskops/.sldb, so CI lays the repos
    out as on a workstation and builds deskops' store before graph_ui's."""
    for name in ("mindmap", "e2e"):
        job = _jobs()[name]
        assert job["defaults"]["run"]["working-directory"] == "UIs/graph_ui"
        paths = {step.get("with", {}).get("path") for step in job["steps"] if step.get("uses", "").startswith("actions/checkout")}
        assert paths == {"UIs/graph_ui", "deskops"}
        build = next(r for r in _runs(job) if "sldb stores build" in r)
        assert build.index("../../deskops") < build.rindex("sldb stores build")
    assert "sldb stores build --check" in _runs(_jobs()["mindmap"])
    assert (ROOT / ".sldb" / "store.yaml").exists()


def test_ux_coverage_job_extracts_to_a_temp_store_and_uploads_the_report():
    """`specir ux coverage` corre en CI sobre un store temporal (nunca el versionado) y
    deja el md como artefacto. No hay umbral: un porcentaje bajo no rompe el job, por eso
    ningún paso compara el porcentaje ni pasa --strict."""
    job = _jobs()["ux-coverage"]
    runs = _runs(job)
    joined = "\n".join(runs)
    # specir (y sldb/deskops) vienen de git main vía requirements-suite, como los demás jobs;
    # el extra [code] de sldb aporta las gramáticas tree-sitter sin las que extract se salta el TSX.
    assert ".github/requirements-suite.txt" in joined
    assert "structuredLanguageDB[code] @ git+https://github.com/jpcosec/sldb@main" in joined
    assert "mktemp -d" in joined and "sldb stores init" in joined
    assert "specir ux extract . --store" in joined
    assert "specir ux coverage" in joined and "--tests tests" in joined and "--format md" in joined
    assert "--strict" not in joined and "threshold" not in joined.lower()
    uploads = [s for s in job["steps"] if s.get("uses", "").startswith("actions/upload-artifact")]
    assert uploads and uploads[0]["with"]["name"] == "ux-coverage"
    assert "ux-coverage.md" in uploads[0]["with"]["path"] or "UX_COVERAGE_MD" in uploads[0]["with"]["path"]
    # El humo que corre el mismo comando sobre un repo sintético existe y se recoge en el job pytest.
    assert (ROOT / "tests" / "test_ux_coverage.py").exists()
