"""ChangesMixin de WorkspaceService."""

import subprocess
from typing import Any


class ChangesMixin:
    def _git_status_map(self) -> dict[str, str]:
        if not self.repo_root or not (self.repo_root / '.git').exists():
            return {}
        try:
            proc = subprocess.run(
                ['git', '-C', str(self.repo_root), 'status', '--porcelain'],
                capture_output=True,
                text=True,
                timeout=3,
            )
            if proc.returncode != 0:
                return {}
            result: dict[str, str] = {}
            for line in proc.stdout.splitlines():
                if len(line) < 4:
                    continue
                status_code = line[:2].strip() or 'M'
                path_part = line[3:].strip()
                if ' -> ' in path_part:
                    path_part = path_part.split(' -> ', 1)[1].strip()
                result[path_part] = status_code
            return result
        except Exception:
            return {}

    @staticmethod
    def _changes_file_statuses(code_proj: dict[str, Any], git_map: dict[str, str]) -> list[dict[str, Any]]:
        file_statuses = []
        for f in code_proj.get('files') or []:
            fpath = f.get('path') or f.get('reference') or ''
            g_stat = git_map.get(fpath, 'clean') if f.get('status') == 'ok' else f.get('status', 'unknown')
            file_statuses.append({
                'reference': f.get('reference', ''),
                'path': fpath,
                'status': f.get('status', ''),
                'git_status': g_stat,
            })
        return file_statuses

    @staticmethod
    def _is_connecting_edge(edge: dict[str, Any], nid: str, root_id: str, hop: Any) -> bool:
        return (
            (edge['source'] == nid and edge['target'] == root_id)
            or (edge['target'] == nid and edge['source'] == root_id)
            or (hop == 2 and (edge['source'] == nid or edge['target'] == nid))
        )

    @staticmethod
    def _impact_direction(nid: str, root_id: str, edges: list[dict[str, Any]]) -> str:
        if any(e['target'] == root_id and e['source'] == nid for e in edges):
            return 'incoming'
        if any(e['source'] == root_id and e['target'] == nid for e in edges):
            return 'outgoing'
        return '2-hop'

    def _impact_item(
        self,
        nid: str,
        n_obj: dict[str, Any],
        root_id: str,
        edges: list[dict[str, Any]],
    ) -> dict[str, Any]:
        hop = n_obj.get('depth', 1)
        connecting = [e for e in edges if self._is_connecting_edge(e, nid, root_id, hop)]
        return {
            'id': nid,
            'name': n_obj.get('name', nid),
            'model_name': n_obj.get('model_name', ''),
            'title': n_obj.get('title') or n_obj.get('name') or nid,
            'status': n_obj.get('status') or 'tracked',
            'hop': hop,
            'direction': self._impact_direction(nid, root_id, edges),
            'relation_types': sorted({e.get('type', 'related') for e in connecting}),
        }

    def _impact_items(
        self,
        root_id: str,
        edges: list[dict[str, Any]],
        nodes_by_id: dict[str, dict[str, Any]],
    ) -> list[dict[str, Any]]:
        # Determine 1-hop and 2-hop impact items
        impact_items = []
        for nid, n_obj in nodes_by_id.items():
            if nid == root_id:
                continue
            impact_items.append(self._impact_item(nid, n_obj, root_id, edges))
        impact_items.sort(key=lambda x: (x['hop'], x['direction'], x['id']))
        return impact_items

    def _build_changes_projection(
        self,
        node_info: dict[str, Any],
        context: dict[str, Any],
        graph_proj: dict[str, Any],
        code_proj: dict[str, Any],
    ) -> dict[str, Any]:
        git_map = self._git_status_map()
        node_path = node_info.get('path') or ''
        node_git_status = git_map.get(node_path, 'clean') if node_path else 'no_file'
        file_statuses = self._changes_file_statuses(code_proj, git_map)
        root_id = node_info.get('id', '')
        edges = graph_proj.get('edges') or []
        nodes_by_id = {n['id']: n for n in (graph_proj.get('nodes') or [])}
        impact_items = self._impact_items(root_id, edges, nodes_by_id)
        problems_report = context.get('problems_report') or {'ok': True, 'problems': [], 'store_problems_count': 0}

        return {
            'ok': True,
            'node_id': root_id,
            'content_hash': node_info.get('content_hash'),
            'file_revision': node_info.get('file_revision'),
            'is_degraded': bool(node_info.get('is_degraded')),
            'git_status': node_git_status,
            'files': file_statuses,
            'impact_nodes': impact_items,
            'problems_report': problems_report,
        }
