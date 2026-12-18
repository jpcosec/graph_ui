"""Multi-projection workspace routes: document IR, neighborhood graph, and referenced code.

Strictly read-only: ninguna ruta GET reconstruye indices (load_edge_index, nunca document_edges ni rebuild_edges;
un store desactualizado responde store_no_preparado). Los listados (/nodes, /explorer) inician operacion con
sldb.api.read_store, que no migra: un store con layout no canonico responde 503 store_no_preparado con el texto de
sldb ('store not prepared: run `sldb stores update`'). Adheres to SLDB contracts, safe repo-bounded file inspection,
and zero top-level SLDB imports to support remote/headless modes without regressions.

La implementacion vive en mixins por recurso (workspace_core, workspace_explorer,
workspace_resolve, workspace_graph, workspace_changes_routes, workspace_edit,
workspace_relations, workspace_marks, workspace_source_routes); este modulo
compone la clase publica y reexporta sus nombres.
"""
from pathlib import Path
from typing import Any

from mindmap.workspace_annotations import AnnotationsMixin
from mindmap.workspace_changes_routes import ChangesMixin
from mindmap.workspace_core import (
    ANCLA_INEXISTENTE,
    EXPLORER_DEFAULT_ROOTS,
    EXPLORER_MAX_CANDIDATES,
    EXPLORER_MAX_FILES,
    EXPLORER_SKIP_PARTS,
    MAX_CODE_BYTES,
    MODELO_NO_CARGA,
    SOURCE_STATE_HTTP,
    STORE_NO_ENCONTRADO,
    STORE_NO_PREPARADO,
    TEXT_EXTENSIONS,
    CoreMixin,
    ResolvedNodeDoc,
    WorkspaceError,
    _COLON_PREFIX,
    _EXTERNAL_PREFIXES,
    _FieldRelationState,
    _LinkContext,
    _RelationEdit,
)
from mindmap.workspace_edit import EditMixin
from mindmap.workspace_explorer import ExplorerMixin
from mindmap.workspace_graph import GraphMixin
from mindmap.workspace_marks import MarksMixin
from mindmap.workspace_relations import RelationsMixin
from mindmap.workspace_resolve import ResolveMixin
from mindmap.workspace_source_routes import SourceMixin

__all__ = [
    'ANCLA_INEXISTENTE',
    'EXPLORER_DEFAULT_ROOTS',
    'EXPLORER_MAX_CANDIDATES',
    'EXPLORER_MAX_FILES',
    'EXPLORER_SKIP_PARTS',
    'MAX_CODE_BYTES',
    'MODELO_NO_CARGA',
    'SOURCE_STATE_HTTP',
    'STORE_NO_ENCONTRADO',
    'STORE_NO_PREPARADO',
    'TEXT_EXTENSIONS',
    'ResolvedNodeDoc',
    'WorkspaceError',
    'WorkspaceRoutes',
    'configured_workspace_routes',
    '_COLON_PREFIX',
    '_EXTERNAL_PREFIXES',
    '_FieldRelationState',
    '_LinkContext',
    '_RelationEdit',
]


class WorkspaceRoutes(
    CoreMixin,
    EditMixin,
    RelationsMixin,
    MarksMixin,
    AnnotationsMixin,
    ExplorerMixin,
    ResolveMixin,
    GraphMixin,
    ChangesMixin,
    SourceMixin,
):
    """Rutas del workspace: despacho (core) + un mixin por recurso."""


def configured_workspace_routes(store_path: Path | str | None, editor_store: Any = None) -> WorkspaceRoutes:
    if not store_path:
        return WorkspaceRoutes(None, None, editor_store)
    store = Path(store_path).resolve()
    repo_root = store.parent
    return WorkspaceRoutes(store, repo_root, editor_store)
