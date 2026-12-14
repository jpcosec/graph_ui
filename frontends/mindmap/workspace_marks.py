"""Mixin de WorkspaceRoutes: workspace_marks."""

import re
from pathlib import Path
from typing import Any
from mindmap.workspace_core import STORE_NO_PREPARADO, WorkspaceError


class MarksMixin:
    # ------------------------------------------------------------------
    # Marcar sobre lo que se ve: una selección (archivo y rango) se traduce al
    # nodo del AST que la contiene y la marca vive ahí (sldb.api.resolve_selection
    # / record_anchor_from_selection de sldb main 353beba31; la decisión es
    # docs/decisiones/2026-11-codigo-en-el-workspace.md). graph_ui no resuelve
    # AST ni calcula huellas ni inventa un formato de anclaje: solo pide la
    # operación pública a sldb y escribe el CodeAnchorDoc con write_anchor.
    # Ningún archivo se pasa a sldb antes de leerlo tras las guardias del
    # workspace (_read_authorized): un protegido o fuera del repo se rechaza con
    # el estado de la guardia, sin abrirlo. Regrabar tras editar el fragmento es
    # marcar de nuevo con el mismo anchor_path: write_anchor refresca las
    # huellas y la cita sobre el nodo nuevo y conserva la historia.
    # ------------------------------------------------------------------
    def _selection_source(self, body: dict[str, Any]) -> tuple[str, str, bytes, dict[str, Any]]:
        """(ruta rel, ruta rel, bytes, selección) tras validar y pasar las guardias.

        La lectura autorizada es la que abre el archivo por primera vez; sldb
        vuelve a leerlo solo si las guardias ya pasaron."""
        self._require_store()
        path = body.get('path') or body.get('source')
        selection = body.get('selection')
        if not isinstance(path, str) or not path.strip():
            raise WorkspaceError('path es obligatorio.', 400)
        if not isinstance(selection, dict) or not selection:
            raise WorkspaceError('selection es obligatoria (start_offset/end_offset o líneas).', 400)
        _resolved, rel, data = self._read_authorized(path, markdown_only=False)
        return rel, rel, data, selection

    def workspace_resolve_selection(self, body: dict[str, Any]) -> tuple[dict[str, Any], int]:
        """POST /api/workspace/selection {path, selection}: el nodo que contiene el tramo.

        Código y texto (Markdown) resuelven igual: ref del nodo, kind, cadena de
        contenedores, cita exacta y anotación W3C, tal como los da sldb."""
        _rel, rel, _data, selection = self._selection_source(body)
        from sldb.api import resolve_selection
        try:
            resolved = resolve_selection(self.repo_root, rel, selection)
        except (ValueError, FileNotFoundError) as exc:
            raise WorkspaceError(str(exc), 400) from exc
        return {'ok': True, **resolved}, 200

    def _anchor_target(self, rel: str, body: dict[str, Any], name: str) -> Path:
        """Ruta del CodeAnchorDoc a escribir dentro del repo (nunca fuera ni protegida)."""
        raw = body.get('anchor_path') or self._default_anchor_raw(name)
        if not isinstance(raw, str) or not raw.strip() or '\x00' in raw:
            raise WorkspaceError('anchor_path inválido.', 400)
        resolved = self._resolve_anchor_candidate(raw)
        self._validate_anchor_target(resolved)
        return resolved

    def _default_anchor_raw(self, name: str):
        # Sin ruta explícita: si ya hay un CodeAnchorDoc con este nombre se
        # regraba sobre su archivo (recuperado del índice, sin abrirlo);
        # si no, se escribe en anchors/<name>.md.
        try:
            existing = next((e for e in self._indexed() if e['model'] == 'CodeAnchorDoc' and e['name'] == name), None)
        except Exception:  # noqa: BLE001 - sin índice usable se usa la ruta por defecto
            existing = None
        return existing['path'] if existing else f'anchors/{name}.md'

    def _resolve_anchor_candidate(self, raw: str) -> Path:
        candidate = Path(raw)
        return candidate.resolve() if candidate.is_absolute() else (self.repo_root / candidate).resolve()

    def _validate_anchor_target(self, resolved: Path) -> None:
        if not resolved.is_relative_to(self.repo_root):
            raise WorkspaceError('anchor_path fuera del repo.', 403, 'fuera_del_repo')
        if '.git' in resolved.relative_to(self.repo_root).parts:
            raise WorkspaceError('anchor_path protegido.', 403, 'protegido')
        if resolved.exists() and resolved.is_dir():
            raise WorkspaceError('anchor_path es un directorio.', 415, 'directorio')
        ignored, reason = self._is_gitignored(resolved)
        if ignored:
            raise WorkspaceError(reason or 'anchor_path ignorado por git.', 403, 'protegido')

    def workspace_mark_selection(self, body: dict[str, Any]) -> tuple[dict[str, Any], int]:
        """POST /api/workspace/mark {path, selection, claim, name?, anchor_path?, tags?}.

        Ancla la afirmación (`claim`) sobre el nodo que contiene la selección
        —un símbolo de código o una sección de texto/Markdown, según resuelva
        sldb (``record_anchor_from_selection``)— con su cita y su anotación
        W3C, y responde el CodeAnchorDoc escrito con su estado."""
        _rel, rel, data, selection = self._selection_source(body)
        claim, name, tags = self._validate_mark_body(body)
        block = self._record_mark_block(rel, selection, tags)
        anchor_name = (name or '').strip() or None
        target = self._anchor_target(rel, body, self._mark_target_name(block, rel, anchor_name))
        written = self._write_mark_anchor(target, block, claim, anchor_name)
        from sldb.api.anchors import anchor_status
        report = anchor_status({**block, 'claim': claim.strip()}, data, written.name)
        try:
            anchor_rel = target.relative_to(self.repo_root).as_posix()
        except ValueError:
            anchor_rel = str(written.path)
        return {
            'ok': True, 'name': written.name, 'path': anchor_rel, 'ref': block['ref'],
            'state': report.state.value if hasattr(report, 'state') else str(report.get('state', '')),
            'claim': claim.strip(), 'selection': block.get('selection'), 'quote': (block.get('selection') or {}).get('quote'),
            'annotation': block.get('annotation'),
        }, 200

    def _validate_mark_body(self, body):
        claim = body.get('claim')
        if not isinstance(claim, str) or not claim.strip():
            raise WorkspaceError('claim es obligatoria.', 400)
        name = body.get('name')
        if name is not None and (not isinstance(name, str) or not name.strip()):
            raise WorkspaceError('name inválido.', 400)
        tags = body.get('tags')
        if tags is not None and (not isinstance(tags, list) or not all(isinstance(t, str) and t for t in tags)):
            raise WorkspaceError('tags debe ser una lista de textos.', 400)
        return claim, name, tags

    def _record_mark_block(self, rel, selection, tags):
        from sldb.api import record_anchor_from_selection
        try:
            block = record_anchor_from_selection(self.repo_root, rel, selection)
        except (ValueError, FileNotFoundError) as exc:
            raise WorkspaceError(str(exc), 400) from exc
        if tags:
            block = {**block, 'tags': list(tags)}
        return block

    def _mark_target_name(self, block, rel, anchor_name):
        if anchor_name:
            return anchor_name
        _ref_tail = block['ref'].partition('::')[2] or block['ref'].partition('#')[2]
        return re.sub(r'[^A-Za-z0-9_-]+', '-', _ref_tail or rel).strip('-') or 'ancla'

    def _write_mark_anchor(self, target, block, claim, anchor_name):
        from sldb.api.anchors import write_anchor
        import contextlib
        adapter = getattr(self.editor_store, 'adapter', None) if self.editor_store else None
        lock = getattr(adapter, 'lock', None) if adapter is not None else None
        with lock if lock is not None else contextlib.nullcontext():
            if adapter is not None:
                try:
                    adapter.refresh_for_concurrent_sessions()
                except Exception as exc:
                    if 'store not prepared' in str(exc):
                        raise WorkspaceError(str(exc), 503, STORE_NO_PREPARADO) from exc
                    raise
            return write_anchor(self.store_path, self._pythonpath(), target, block, claim.strip(), anchor_name)
