"""Los imports de sldb salen de la raíz de ``sldb.api``, sin submódulos.

Ningún nombre se importa desde un submódulo de ``sldb.api`` —sin excepciones—:
esos alias son los que sldb retira, y todos los nombres que graph_ui usa ya
están en la raíz. También cuentan los imports dentro de strings de código
(``python -c`` de otro proceso), que no son nodos ``ImportFrom``.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# ``from sldb.api.<submódulo>[.<módulo>] import`` o ``import sldb.api.<submódulo>``.
_SUBMODULE_IMPORT = re.compile(
    r"(?:from\s+sldb\.api\.[a-z_][\w.]*\s+import\b|import\s+sldb\.api\.[a-z_][\w.]*)"
)


def test_root_names_are_not_imported_from_sldb_api_submodules():
    offenders = []
    for area in ("src", "frontends", "tests"):
        for py in sorted((ROOT / area).rglob("*.py")):
            if py == Path(__file__).resolve():
                continue
            for node in ast.walk(ast.parse(py.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and node.module:
                    if node.module.startswith("sldb.api."):
                        for alias in node.names:
                            offenders.append(
                                f"{py.relative_to(ROOT)}:{node.lineno}: "
                                f"from {node.module} import {alias.name} "
                                f"(debe ser from sldb.api import {alias.name})"
                            )
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.startswith("sldb.api."):
                            offenders.append(
                                f"{py.relative_to(ROOT)}:{node.lineno}: "
                                f"import {alias.name} "
                                f"(debe ser from sldb.api import ...)"
                            )
                elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                    for match in _SUBMODULE_IMPORT.finditer(node.value):
                        offenders.append(
                            f"{py.relative_to(ROOT)}:{node.lineno}: "
                            f"import desde submódulo en un string: {match.group(0)!r} "
                            f"(debe ser from sldb.api import ...)"
                        )
    assert offenders == [], "\n".join(offenders)
