"""sys.path de las pruebas: este worktree manda sobre el editable instalado.

``frontends/`` contiene los paquetes ``mindmap`` y ``workspace``. Sin esto,
los módulos de prueba que importan ``mindmap`` al principio del archivo
podrían resolver contra un editable de otro checkout. Se inserta al
principio y se desalojan los ``mindmap`` ya importados (pytest carga este
conftest antes de importar los módulos de prueba del directorio).
"""
import sys
from pathlib import Path

_frontends_dir = str(Path(__file__).resolve().parent.parent / "frontends")
if _frontends_dir in sys.path:
    sys.path.remove(_frontends_dir)
sys.path.insert(0, _frontends_dir)
for _mod in list(sys.modules):
    if _mod == "mindmap" or _mod.startswith("mindmap."):
        del sys.modules[_mod]
