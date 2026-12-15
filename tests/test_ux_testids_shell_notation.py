"""Los controles del shell y de la vista de notación llevan localizador estable.

Dos comprobaciones sobre las mismas zonas (`frontends/mindmap/shell` y
`frontends/mindmap/views/specs/notation`):

1. `specir ux extract` sobre el repo no reporta controles sin localizador en
   esas zonas (según `ux dictionary --format json`: `test_id` y
   `accessible_name` vacíos). Se salta si el specir instalado no trae `ux`.
   Ojo: el extractor de specIR solo ve JSX/TSX; estas vistas son JS con
   templates `html`` ` de htm, así que hoy no extrae ningún control de aquí
   y esta comprobación es vacuosa para ellas (queda como red para cuando el
   extractor aprenda htm).
2. Por eso mismo, y para que la prueba muerda de verdad, un escaneo de la
   fuente: cada elemento interactivo (`button`, `a[href]`, `select`,
   `textarea`, `input` que no sea `hidden`) declara `data-testid` o un
   nombre accesible (`aria-label`/`title`), y los `data-testid` estáticos
   son kebab-case y únicos en las dos zonas.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ZONES = [
    ROOT / "frontends" / "mindmap" / "shell",
    ROOT / "frontends" / "mindmap" / "views" / "specs" / "notation",
]
ZONE_SLUGS = ("frontends-mindmap-shell", "frontends-mindmap-views-specs-notation")
KEBAB = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
TAG_START = re.compile(r"<(button|select|textarea|input)(?=[\s>./])|<a(?=[\s>])")


def _opening_tag(text: str, start: int) -> str:
    """El texto de la etiqueta que abre en `start`, hasta su `>` de cierre.

    Ignora los `>` dentro de `${...}` (expresiones de htm: `onClick=${() => …}`)
    y dentro de comillas.
    """
    depth = 0
    quote = ""
    i = start
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 1
            elif ch == quote:
                quote = ""
        elif ch in "\"'`":
            quote = ch
        elif ch == "$" and text[i + 1 : i + 2] == "{":
            depth += 1
            i += 1
        elif ch == "}" and depth:
            depth -= 1
        elif ch == ">" and not depth:
            return text[start : i + 1]
        i += 1
    return text[start:]


def _zone_files() -> list[Path]:
    return sorted(p for zone in ZONES for p in zone.rglob("*") if p.suffix in (".js", ".mjs"))


def test_controles_del_shell_y_notacion_llevan_localizador_en_la_fuente():
    sin_localizador: list[str] = []
    estaticos: dict[str, str] = {}
    for path in _zone_files():
        text = path.read_text(encoding="utf-8")
        for match in TAG_START.finditer(text):
            tag = _opening_tag(text, match.start())
            if match.group(1) == "input" and 'type="hidden"' in tag.replace("'", '"'):
                continue
            line = text.count("\n", 0, match.start()) + 1
            where = f"{path.relative_to(ROOT)}:{line}"
            if "data-testid" not in tag and "aria-label" not in tag and "title=" not in tag and "title=${" not in tag:
                sin_localizador.append(f"{where}: {tag[:90]!r}")
            for value in re.findall(r'data-testid="([^"]+)"', tag):
                assert KEBAB.match(value), f"{where}: data-testid no kebab-case: {value!r}"
                assert value not in estaticos, f"data-testid repetido: {value!r} en {estaticos[value]} y {where}"
                estaticos[value] = where
    assert not sin_localizador, "controles sin localizador:\n" + "\n".join(sin_localizador)


def _specir() -> Path:
    candidate = Path(sys.executable).with_name("specir")
    found = candidate if candidate.exists() else shutil.which("specir")
    if not found:
        pytest.skip("specir no está instalado")
    return Path(found)


def _run(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=600)


def test_ux_extract_sin_controles_sin_localizador_en_shell_y_notacion(tmp_path: Path):
    specir = _specir()
    probe = _run(str(specir), "ux", "extract", "--help", cwd=ROOT)
    if probe.returncode != 0:
        pytest.skip(f"specir sin `ux extract`: {probe.stdout} {probe.stderr}")
    pytest.importorskip("sldb.api")

    from sldb.api import init_store

    store = tmp_path / "proj"
    store_path = init_store(path=store).store_path
    # cwd=tmp_path: `specir.install` deja `specir/anchors` en el cwd y no debe ensuciar el repo.
    install = _run(sys.executable, "-m", "specir.install", "--store", str(store_path), cwd=tmp_path)
    assert install.returncode == 0, install.stdout + install.stderr

    extract = _run(
        str(specir), "ux", "extract", str(ROOT),
        "--path", "frontends/mindmap/shell",
        "--path", "frontends/mindmap/views/specs/notation",
        "--store", str(store_path), cwd=tmp_path,
    )
    assert extract.returncode == 0, extract.stdout + extract.stderr

    dictionary = _run(
        str(specir), "ux", "dictionary", "--store", str(store_path), "--format", "json", cwd=tmp_path,
    )
    assert dictionary.returncode == 0, dictionary.stdout + dictionary.stderr
    data = json.loads(dictionary.stdout)
    sin_localizador = []
    for view in data["views"]:
        for control in view["controls"]:
            if not any(slug in control["id"] for slug in ZONE_SLUGS):
                continue
            locator = control.get("locator") or {}
            if not locator.get("test_id") and not locator.get("accessible_name"):
                sin_localizador.append(control["id"])
    assert not sin_localizador, "controles sin localizador en shell/notation:\n" + "\n".join(sin_localizador)
