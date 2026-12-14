"""OverviewMixin de WorkspaceService."""

import json
import shutil
import subprocess
from typing import Any


class OverviewMixin:
    def overview(self) -> dict[str, Any]:
        cat_data = self.catalog()
        nodes = cat_data['nodes']
        path_to_node = {n['path']: n for n in nodes if n.get('path')}

        # Edge index stats & problems
        total_edges, problems = self._edge_index_stats()

        # Desk board
        board_data = self._board_data()

        # Live workers via deskops runtime workers
        workers_data = self._read_workers()

        # Subagent runs from runs/subagents/index.jsonl
        runs_list = self._read_subagent_runs()

        # Git working tree changes & recent commits
        modified_entries = self._modified_entries(path_to_node)

        history_commits = self._read_git_history()

        return {
            'ok': True,
            'store': {
                'path': str(self.store_path) if self.store_path else '',
                'repo_name': self.repo_root.name if self.repo_root else 'workspace',
                'total_nodes': len(nodes),
                'total_edges': total_edges,
                'problems_count': len(problems),
                'problems': problems[:50],
                'category_counts': cat_data['category_counts'],
                'model_counts': cat_data['model_counts'],
                'head_short': history_commits[0]['short_hash'] if history_commits else '',
            },
            'board': board_data,
            'workers': workers_data,
            'runs': runs_list,
            'changes': {
                'modified_files': modified_entries,
                'modified_count': len(modified_entries),
                'problems_count': len(problems),
                'problems': problems[:50],
            },
            'history': history_commits,
        }

    def _edge_index_stats(self) -> tuple[int, list[str]]:
        if not self.store_path or not self.store_path.exists():
            return 0, []
        try:
            from sldb.api.edges.edge_reading import load_edge_index
            idx = load_edge_index(self.store_path, include_linked=False)
            return len(getattr(idx, 'edges', []) or []), [str(p) for p in (getattr(idx, 'problems', []) or [])]
        except Exception as exc:
            return 0, [f'Error leyendo edge index: {exc}']

    def _board_data(self) -> dict[str, Any]:
        if not self.desk_routes:
            return {'tasks': [], 'errors': []}
        try:
            b = self.desk_routes.board()
            return {'tasks': b.get('tasks', []), 'errors': b.get('errors', [])}
        except Exception as exc:
            return {'tasks': [], 'errors': [{'reference': 'Board.md', 'error': str(exc)}]}

    def _modified_entries(self, path_to_node: dict[str, Any]) -> list[dict[str, Any]]:
        entries = []
        for rel_path, code in sorted(self._git_status_map().items()):
            matched_node = path_to_node.get(rel_path)
            entries.append({
                'path': rel_path,
                'git_status': code,
                'node_id': matched_node['id'] if matched_node else None,
                'node_title': matched_node['title'] if matched_node else None,
                'model_name': matched_node['model_name'] if matched_node else None,
            })
        return entries

    def _read_workers(self) -> dict[str, Any]:
        binary = shutil.which('deskops')
        if not binary:
            return {'workers': [], 'error': 'deskops no está instalado.'}
        try:
            proc = subprocess.run(
                [binary, 'runtime', 'workers', '--format', 'json'],
                capture_output=True,
                timeout=8,
            )
            if proc.returncode != 0:
                detail = (proc.stdout or proc.stderr).decode(errors='replace').strip()
                return {'workers': [], 'error': detail or f'deskops exit {proc.returncode}'}
            payload = json.loads(proc.stdout)
            if not isinstance(payload, dict) or not isinstance(payload.get('workers'), list):
                return {'workers': [], 'error': 'deskops devolvió estructura inesperada.'}
            return payload
        except Exception as exc:
            return {'workers': [], 'error': str(exc)}

    def _read_subagent_runs(self) -> list[dict[str, Any]]:
        if not self.repo_root:
            return []
        idx_file = self.repo_root / 'runs' / 'subagents' / 'index.jsonl'
        if not idx_file.is_file():
            return []
        entries = []
        try:
            lines = idx_file.read_text(encoding='utf-8', errors='replace').splitlines()
            for idx, line in enumerate(reversed(lines[-40:])):
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                    if isinstance(item, dict):
                        entries.append({
                            'index': idx,
                            'task_id': item.get('task_id') or '',
                            'run_id': item.get('run_id'),
                            'run_dir': item.get('run_dir'),
                            'commit': item.get('commit'),
                            'mode': item.get('mode') or ('subagent' if item.get('run_dir') else 'manual'),
                        })
                except json.JSONDecodeError:
                    continue
        except OSError:
            return []
        return entries

    def _read_git_history(self, limit: int = 25) -> list[dict[str, Any]]:
        if not self.repo_root or not (self.repo_root / '.git').exists():
            return []
        try:
            proc = subprocess.run(
                [
                    'git', '-C', str(self.repo_root),
                    'log', f'-n{limit}',
                    '--pretty=format:%H%x1f%h%x1f%an%x1f%ad%x1f%s',
                    '--date=short',
                ],
                capture_output=True,
                text=True,
                timeout=3,
            )
            if proc.returncode != 0:
                return []
            commits = []
            for line in proc.stdout.splitlines():
                parts = line.split('\x1f')
                if len(parts) == 5:
                    commits.append({
                        'hash': parts[0],
                        'short_hash': parts[1],
                        'author': parts[2],
                        'date': parts[3],
                        'subject': parts[4],
                    })
            return commits
        except Exception:
            return []
