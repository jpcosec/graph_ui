"""ProseMixin de WorkspaceService."""

import json
from typing import Any


PROSE_FIELD_ORDER = [
    ('summary', 'Summary'),
    ('why', 'Rationale / Why'),
    ('goal', 'Goal'),
    ('scope', 'Scope'),
    ('implementation_path', 'Implementation Path'),
    ('validation', 'Validation'),
    ('done_when', 'Done When'),
    ('answer', 'Answer'),
    ('what', 'What'),
    ('when', 'When'),
    ('where', 'Where'),
    ('how', 'How'),
    ('how_not', 'How Not'),
    ('description', 'Description'),
    ('purpose', 'Purpose'),
    ('synopsis', 'Synopsis'),
    ('how_it_works', 'How It Works'),
    ('docstring', 'Docstring'),
    ('signature', 'Signature'),
    ('usage', 'Usage'),
    ('commands', 'Commands'),
]


def _strip_template_hint(text: str) -> str:
    """Removes leading italic template prompt lines such as `_Explain why..._`."""
    lines = text.splitlines()
    cleaned = []
    for line in lines:
        s = line.strip()
        if s.startswith('_') and s.endswith('_') and len(s) > 4 and '_' not in s[1:-1]:
            continue
        cleaned.append(line)
    return '\n'.join(cleaned).strip()


class ProseMixin:
    def _read_section_lines(self, rel_path: str) -> list[str]:
        if not self.repo_root or not rel_path:
            return []
        try:
            candidate = (self.repo_root / rel_path.lstrip('/')).resolve()
            if candidate.is_relative_to(self.repo_root) and candidate.is_file():
                is_ign, _ = self.workspace_routes._is_gitignored(candidate)
                if not is_ign and '.git' not in candidate.parts:
                    return candidate.read_text(encoding='utf-8', errors='replace').splitlines()
        except Exception:
            return []
        return []

    @staticmethod
    def _section_prose(file_lines: list[str], start: Any, end: Any, children: list[Any]) -> str:
        if not (isinstance(start, int) and isinstance(end, int) and 1 <= start <= len(file_lines)):
            return ''
        # If section has children, take lines up to first child's line_start - 1
        first_child_start = None
        for ch in children:
            ch_start = (ch.get('span') or {}).get('line_start')
            if isinstance(ch_start, int):
                first_child_start = ch_start if first_child_start is None else min(first_child_start, ch_start)
        slice_end = (first_child_start - 1) if (first_child_start and first_child_start > start) else end
        # Skip heading line itself (start is 1-based index of heading line)
        raw_slice = '\n'.join(file_lines[start:min(slice_end, len(file_lines))]).strip()
        return _strip_template_hint(raw_slice)

    def _visit_sections(
        self,
        nodes_list: list[dict[str, Any]],
        file_lines: list[str],
        sections: list[dict[str, Any]],
        depth_level: int = 1,
    ) -> None:
        for sec in nodes_list:
            span = sec.get('span') or {}
            start = span.get('line_start')
            end = span.get('line_end')
            children = sec.get('children') or []
            prose = self._section_prose(file_lines, start, end, children)
            if prose or not children:
                sections.append({
                    'title': sec.get('title') or sec.get('name') or 'Section',
                    'level': (sec.get('metadata') or {}).get('level', depth_level),
                    'span': [start, end] if (start and end) else None,
                    'body': prose,
                })
            if children:
                self._visit_sections(children, file_lines, sections, depth_level + 1)

    @staticmethod
    def _payload_prose_sections(payload: dict[str, Any]) -> list[dict[str, Any]]:
        sections: list[dict[str, Any]] = []
        for key, label in PROSE_FIELD_ORDER:
            val = payload.get(key)
            if val is None or val == '' or val == [] or val == 'Not documented.' or val == 'Not applicable.':
                continue
            if isinstance(val, list):
                body_str = '\n'.join(f"- {item}" for item in val)
            elif isinstance(val, dict):
                body_str = json.dumps(val, indent=2, ensure_ascii=False)
            else:
                body_str = str(val).strip()
            if body_str:
                sections.append({
                    'title': label,
                    'level': 2,
                    'span': None,
                    'body': body_str,
                    'field': key,
                })
        return sections

    def _extract_sections_prose(self, rel_path: str, ir: dict[str, Any] | None, payload: dict[str, Any]) -> list[dict[str, Any]]:
        file_lines = self._read_section_lines(rel_path)
        sections: list[dict[str, Any]] = []
        structure = (ir or {}).get('structure') if isinstance(ir, dict) else None
        if isinstance(structure, list) and structure and file_lines:
            self._visit_sections(structure, file_lines, sections, 1)

        # Fallback or supplement from structured payload fields if sections have no body
        non_empty_sections = [s for s in sections if s.get('body')]
        if not non_empty_sections and isinstance(payload, dict):
            sections.extend(self._payload_prose_sections(payload))

        return sections
