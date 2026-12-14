"""WorkspaceService: catalogo, detalle de nodo y clasificacion de modelos."""

from pathlib import Path
from typing import Any

try:
    from .changes_service import ChangesMixin
    from .overview_service import OverviewMixin
    from .prose import ProseMixin
except ImportError:  # ejecucion como script (serve.py en sys.path[0])
    from changes_service import ChangesMixin
    from overview_service import OverviewMixin
    from prose import ProseMixin


CATEGORY_BY_MODEL = {
    'TaskDoc': 'tasks',
    'BoardDoc': 'tasks',
    'SpecDoc': 'documents',
    'ExplanationDoc': 'documents',
    'ReadmeDoc': 'documents',
    'DeskSpecDoc': 'documents',
    'DeskStandardsDoc': 'documents',
    'CrossroadDoc': 'documents',
    'ProjectionDoc': 'documents',
    'NotationDoc': 'documents',
    'PillDoc': 'documents',
    'InboxNoteDoc': 'documents',
    'AtomDoc': 'atoms',
    'MaterializationContractDoc': 'atoms',
    'AnchorDoc': 'atoms',
    'PythonSymbolDoc': 'code',
    'SurfaceDoc': 'code',
    'CliCommandDoc': 'code',
    'RepositoryDoc': 'code',
    'SpecNodeDoc': 'graph',
    'RelationDoc': 'graph',
    'RelationTypeDoc': 'graph',
    'LinkDoc': 'graph',
    'MoveDoc': 'graph',
    'GlyphDoc': 'graph',
    'RunDoc': 'runs',
    'RitualDoc': 'runs',
    'RoleDoc': 'agents',
    'RuntimeProfileDoc': 'agents',
}


def classify_model_category(model_name: str, bases: list[str] | tuple[str, ...] = ()) -> str:
    """La categoría del modelo, o la de su base más cercana que tenga una (TaskCodeDoc <= TaskDoc)."""
    for name in (model_name, *bases):
        if name in CATEGORY_BY_MODEL:
            return CATEGORY_BY_MODEL[name]
    return 'documents'


class WorkspaceService(ProseMixin, ChangesMixin, OverviewMixin):
    """Enriches WorkspaceRoutes with section prose extraction, store overview, and Merkle/git impact."""

    def __init__(self, store_path: Path | str | None, workspace_routes: Any = None, desk_routes: Any = None):
        self.store_path = Path(store_path).resolve() if store_path else None
        self.repo_root = self.store_path.parent if self.store_path else None
        self.workspace_routes = workspace_routes
        self.desk_routes = desk_routes

    def catalog(self) -> dict[str, Any]:
        base = self.workspace_routes.workspace_nodes()
        nodes = base.get('nodes', [])
        counts = {
            'all': len(nodes),
            'tasks': 0,
            'documents': 0,
            'atoms': 0,
            'code': 0,
            'graph': 0,
            'runs': 0,
            'agents': 0,
        }
        model_counts: dict[str, int] = {}
        bases = self._model_bases()
        for node in nodes:
            m = node.get('model_name', '')
            cat = classify_model_category(m, bases.get(m, ()))
            node['category'] = cat
            counts[cat] = counts.get(cat, 0) + 1
            model_counts[m] = model_counts.get(m, 0) + 1

        return {
            'ok': True,
            'nodes': nodes,
            'category_counts': counts,
            'model_counts': model_counts,
        }

    def _model_bases(self) -> dict[str, list[str]]:
        """Las bases de cada modelo según los índices del store (sldb), para contar por familia."""
        if not self.store_path:
            return {}
        from sldb.api import indexed_model_bases
        return indexed_model_bases(self.store_path)

    def node_detail(self, ident: str, depth: int = 1) -> dict[str, Any]:
        data = self.workspace_routes.workspace_node(ident, depth)
        node_info = data.get('node', {})
        doc_proj = data.get('projections', {}).get('document', {})
        code_proj = data.get('projections', {}).get('code', {})
        graph_proj = data.get('projections', {}).get('graph', {})
        payload = doc_proj.get('payload') or {}

        # 1. Enrich Document projection with readable sections prose from disk or payload
        doc_proj['sections_prose'] = self._extract_sections_prose(
            node_info.get('path', ''),
            doc_proj.get('ir'),
            payload,
        )

        # 2. Enrich Code projection with additional structural file references (spec_path, target_identity, source_path, node path)
        node_path = node_info.get('path', '')
        extra_refs = self._extra_code_refs(payload, node_path)
        self._append_implicit_code_files(code_proj, extra_refs, node_path)

        # 3. Build Changes (Merkle / staleness / 1-2 hop impact) projection
        data['projections']['changes'] = self._build_changes_projection(
            node_info,
            data.get('context', {}),
            graph_proj,
            code_proj,
        )
        return data

    @staticmethod
    def _extra_code_refs(payload: dict[str, Any], node_path: Any) -> list[str]:
        extra_refs = []
        for field in ('spec_path', 'target_identity', 'source_path'):
            val = payload.get(field)
            if not isinstance(val, str) or not val.strip():
                continue
            span = payload.get('source_span')
            if field == 'source_path' and isinstance(span, str) and ':' in span:
                first_line = span.split(':', 1)[0].strip()
                if first_line.isdigit():
                    extra_refs.append(f"{val.strip()}:{first_line}")
            extra_refs.append(val.strip())
        if isinstance(node_path, str) and node_path.strip():
            extra_refs.append(node_path.strip())
        return extra_refs

    def _append_implicit_code_files(self, code_proj: dict[str, Any], extra_refs: list[str], node_path: Any) -> None:
        if not code_proj.get('ok') or not isinstance(code_proj.get('files'), list):
            return
        existing_refs = {f.get('reference') for f in code_proj['files']}
        for ref in extra_refs:
            if ref not in existing_refs:
                inspected = self.workspace_routes._inspect_file_reference(ref)
                inspected['is_implicit_source'] = (ref == node_path)
                code_proj['files'].append(inspected)
                existing_refs.add(ref)
        code_proj['total'] = len(code_proj['files'])
