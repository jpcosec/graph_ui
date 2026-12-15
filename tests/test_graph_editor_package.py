"""El paquete frontends/graph-editor (Astryx/React 19) nace con su esqueleto versionado."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "frontends" / "graph-editor"


def test_graph_editor_package_structure_and_versions():
    for rel in [
        "package.json",
        "astryx.integration.mjs",
        "vite.config.ts",
        "tsconfig.json",
        "index.html",
        "src/main.tsx",
        "src/App.tsx",
        "components/GraphEditor.tsx",
        "components/GraphEditor.doc.mjs",
        "lib/client.ts",
    ]:
        assert (PKG / rel).is_file(), rel

    data = json.loads((PKG / "package.json").read_text(encoding="utf-8"))
    assert data["name"] == "@graph-ui/graph-editor"
    assert data["type"] == "module"
    assert data["exports"] == {
        "./components/GraphEditor": "./components/GraphEditor.tsx"
    }
    assert "astryx integration check --strict" in data["scripts"]["typecheck"]
    deps = {**data["dependencies"], **data["devDependencies"]}
    # Versiones de la prueba surface/dev/astryx-probe de sldb.
    assert deps["react"] == "^19.3.1"
    assert deps["@astryxdesign/core"] == "^0.7.17"
    assert deps["@astryxdesign/cli"] == "^0.7.17"
    assert deps["@astryxdesign/theme-neutral"] == "^0.7.17"
    assert deps["vite"] == "^8.3.8"

    gitignore = (PKG / ".gitignore").read_text(encoding="utf-8")
    assert "node_modules" in gitignore
    assert "dist" in gitignore


def test_graph_editor_skeleton_props_match_doc_and_demo():
    tsx = (PKG / "components" / "GraphEditor.tsx").read_text(encoding="utf-8")
    # El tema sale de <Theme> de Astryx (tarea 4): el componente no recibe `theme` ni pinta colores.
    for prop in ("client", "onSelectionChange", "focusRequest"):
        assert re.search(rf"\b{prop}\??\s*:", tsx), prop
    assert not re.search(r"\btheme\??\s*:", tsx)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgb\(", tsx)

    doc = (PKG / "components" / "GraphEditor.doc.mjs").read_text(encoding="utf-8")
    for prop in ("client", "onSelectionChange", "focusRequest"):
        assert f"name: '{prop}'" in doc, prop

    app = (PKG / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "<Theme" in app
    assert "<GraphEditor" in app
    assert "onSelectionChange" in app


def test_graph_editor_client_interface_and_local_adapter():
    client = (PKG / "lib/client.ts").read_text(encoding="utf-8")
    # El contrato es el de @sldb/surface-core (evaluateView ya no opcional).
    assert "@sldb/surface-core" in client
    assert 'Pick<SldbClient, \'documents\' | \'notationView\' | \'evaluateView\'>' in client
    assert "EvaluatedView" in client and "ResolvedNotationView" in client
    assert "createLocalGraphClient" in client
    for route in ("/api/graph", "/api/notation/view?spec=", "/api/views/evaluate?view="):
        assert route in client, route
    # El cliente runtime contra sldb vive en lib/sldb-client.ts y usa surface-core.
    sldb_client = (PKG / "lib/sldb-client.ts").read_text(encoding="utf-8")
    assert "createHttpClient" in sldb_client and "createSldbGraphClient" in sldb_client
    data = json.loads((PKG / "package.json").read_text(encoding="utf-8"))
    assert data["dependencies"]["@sldb/surface-core"].startswith("file:")
    # El esqueleto consume la interfaz de lib/ sin duplicarla ni redefinirla.
    tsx = (PKG / "components" / "GraphEditor.tsx").read_text(encoding="utf-8")
    assert "from '../lib/client'" in tsx
    assert not re.search(r"export interface GraphEditorClient", tsx)


def test_pure_notation_modules_live_only_in_the_package_lib():
    lib = PKG / "lib" / "notation"
    for name in (
        "notation.mjs", "notation-layout.mjs", "notation-style.mjs", "notation-svg.mjs",
        "notation-html.mjs", "notation-draw.mjs", "notation-rings.mjs", "notation-swimlanes.mjs",
        "notation-deployment.mjs", "notation-export.mjs",
    ):
        assert (lib / name).is_file(), name
        assert not (ROOT / "frontends/mindmap/views/specs/notation" / name).exists(), name
    # Un solo origen de sceneFor en frontends/ (sin copias).
    origins = [
        p for p in (ROOT / "frontends").rglob("*.mjs")
        if "node_modules" not in p.parts and "export function sceneFor" in p.read_text(encoding="utf-8")
    ]
    assert origins == [lib / "notation.mjs"]
    # El lienzo (NotationCanvas y lo que dibuja) vive en el paquete; en
    # mindmap queda solo el envoltorio del shell y su CSS.
    canvas = (lib / "notation-view.js").read_text(encoding="utf-8")
    assert "from './notation.mjs'" in canvas
    assert "from './notation-svg.mjs'" in canvas
    assert "from './notation-glyphs.js'" in canvas
    assert (lib / "notation-glyphs.js").is_file()
    assert (lib / "html.js").is_file()
    assert not (ROOT / "frontends/mindmap/views/specs/notation/notation-style.js").exists()
    wrapper = (ROOT / "frontends/mindmap/views/specs/notation/notation-view.js").read_text(encoding="utf-8")
    assert "graph-editor/lib/notation/notation-view.js" in wrapper
    assert (ROOT / "frontends/mindmap/views/specs/notation/notation.css").is_file()
    # serve.py sirve /graph-editor/ y corre el exportador desde el paquete.
    serve = (ROOT / "frontends/mindmap/serve.py").read_text(encoding="utf-8")
    assert "'/graph-editor/'" in serve
    assert "'lib' / 'notation' / 'notation-export.mjs'" in serve
    # El paquete carga el worker de ELK vía Vite; mindmap sigue con el vendorizado.
    elk = (PKG / "lib" / "elk.ts").read_text(encoding="utf-8")
    assert "new URL(" in elk and "import.meta.url" in elk and "elk-worker" in elk
    assert "new URL('../../../vendor/elk-worker.min.js', import.meta.url)" in canvas
    assert (ROOT / "frontends/mindmap/vendor/elk-worker.min.js").is_file()
    # La demo dibuja un spec de fixture a través de GraphEditor (tarea 4).
    app = (PKG / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "<GraphEditor" in app
    assert "tests/fixtures/notation-view-class.json" in app


def test_notation_canvas_accepts_data_by_props_and_is_exported():
    view = PKG / "lib" / "notation" / "notation-view.js"
    text = view.read_text(encoding="utf-8")
    assert "export function NotationCanvas(" in text
    signature = text.split("export function NotationCanvas(", 1)[1].split(")", 1)[0]
    for prop in ("client", "request", "documents: documentsProp", "controlledView", "resolveUrl: resolveUrlProp"):
        if prop in ("controlledView",):
            assert "view: controlledView" in signature
        else:
            assert prop in signature, prop
    # Con cliente no hay fetch propio a /api/*: la vista sale del cliente.
    assert "client.notationView(current)" in text
    assert "client.evaluateView(current)" in text
    assert "client.documents()" in text
    # Sin cliente, el fallback es el `request` que pasa la anfitriona por prop
    # (el envoltorio de mindmap se lo da desde su contexto, sin cambios).
    assert "request('/api/notation/view?spec='" in text
    assert "request('/api/views/evaluate?view='" in text
    wrapper = (ROOT / "frontends/mindmap/views/specs/notation/notation-view.js").read_text(encoding="utf-8")
    assert "export const notationView =" in wrapper
    assert "request=${request}" in wrapper
    assert "documents=${kb?.documents}" in wrapper


def test_graph_editor_package_does_not_reference_mindmap():
    # El lienzo ya no entra desde fuera del paquete: ni imports ni menciones.
    tsx = (PKG / "components" / "GraphEditor.tsx").read_text(encoding="utf-8")
    assert "from '../lib/notation/notation-view.js'" in tsx
    assert "mindmap" not in tsx
    for base in (PKG / "components", PKG / "lib"):
        for path in base.rglob("*"):
            if path.is_file() and "node_modules" not in path.parts:
                assert "mindmap" not in path.read_text(encoding="utf-8", errors="ignore"), path
    # El exportador recibe el elkjs vendorizado por la anfitriona (serve.py).
    serve = (ROOT / "frontends/mindmap/serve.py").read_text(encoding="utf-8")
    assert "NOTATION_ELK_JS" in serve and "elk.bundled.js" in serve
