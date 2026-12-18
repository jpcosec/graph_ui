"""Store y servidor compartidos por las pruebas de aceptación (tests/e2e_acceptance_*.py).

Un store real en un directorio temporal con los ocho tipos de diagrama del store, cada uno
sincronizado con la notación de specIR y con una `category` de catálogo (la escribe
`sldb notations sync --catalog`, que lee un `vistas.yml`).
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import yaml
from specir.own_notations import default_notation_for_spec

FIXTURES = Path(__file__).resolve().parent / "fixtures"
SPECS = {
    "activity": (FIXTURES / "notation-activity" / "activity-lanes.yml", "Flujos"),
    "class": (FIXTURES / "notation-pilots" / "class-sldb-models.yml", "Estructura"),
    "component": (FIXTURES / "notation-acceptance" / "component-linked.yml", "Estructura"),
    "deployment": (FIXTURES / "notation-deployment" / "deployment-nested-paths.yml", "Infraestructura"),
    "matrix": (FIXTURES / "notation-pilots" / "matrix.quotation-view.yml", "Cobertura"),
    "reflection": (FIXTURES / "notation-acceptance" / "reflection-canonical.yml", "Cobertura"),
    "sequence": (FIXTURES / "notation-sequence" / "sequence-short.yml", "Flujos"),
    "state": (FIXTURES / "notation-pilots" / "state-diagram-sync-lifecycle.yml", "Flujos"),
}


def spec_id(path: Path) -> str:
    return yaml.safe_load(path.read_text(encoding="utf-8"))["id"]


def build_store(root: Path, kinds=None) -> Path:
    """Crea el store en `root` y sincroniza los specs por catálogo; devuelve `root/.sldb`."""
    root = Path(root)
    vistas = []
    for kind in kinds or SPECS:
        source, category = SPECS[kind]
        shutil.copy(source, root / source.name)
        vistas.append({"id": kind, "category": category, "nav": kind, "notation": str(default_notation_for_spec(source)),
                       "specs": [source.name]})
    (root / "vistas.yml").write_text(yaml.safe_dump({"vistas": vistas}, allow_unicode=True), encoding="utf-8")
    subprocess.run(["sldb", "stores", "init", "--path", str(root)], check=True, capture_output=True)
    subprocess.run(["sldb", "notations", "sync", "--catalog", "vistas.yml", "--store", ".sldb"],
                   cwd=root, check=True, capture_output=True)
    return root / ".sldb"
