"""Sincroniza specs de fixture en un store temporal con su notación explícita.

sldb ya no trae notaciones builtin (30b8df2ae): un sync sin ``--notation`` deja
el SpecDoc sin notación y ``notations view``/``resolve_view`` falla con
``has no notation``. graph_ui no es dueño de notaciones: cada prueba pasa la de
specIR para el tipo del spec (``default_notation_for_spec``), igual que specIR
(25017be). ``specs`` son rutas a los YAML (o nombres ya copiados en ``root``).
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from specir.own_notations import default_notation_for_spec


def sync_specs(root: Path, specs) -> None:
    root = Path(root)
    for spec in specs:
        spec = Path(spec)
        source = spec if spec.exists() else root / spec.name
        notation = default_notation_for_spec(source)
        if notation is None:
            raise ValueError(f"specIR no tiene notación por defecto para {source}; "
                             "sin builtin de sldb el sync necesita una explícita")
        subprocess.run(["sldb", "notations", "sync", "--spec", spec.name,
                        "--notation", str(notation), "--store", ".sldb"],
                       cwd=root, check=True, capture_output=True)
