"""Mixin de WorkspaceRoutes: workspace_resolve."""

import re
from typing import Any
from mindmap.workspace_core import ResolvedNodeDoc, SOURCE_STATE_HTTP, WorkspaceError


class ResolveMixin:
    def _build_ir(self, doc: Any) -> dict[str, Any]:
        """IR del builder público sobre el texto ya leído de un documento autorizado."""
        from sldb.api import build_document_ir_json

        runtime = {
            'store': 'local', 'model': doc.model_name, 'name': doc.name, 'path': doc.path,
            'payload': doc.payload, 'semantic_tags': doc.semantic_tags,
        }
        return build_document_ir_json(runtime, doc.text, doc.template)

    @staticmethod
    def _frontmatter_payload(text: str, name: str) -> tuple[dict[str, Any], bool]:
        """(payload del frontmatter, degradado). Sano si el frontmatter lleva id == name."""
        extracted: dict[str, Any] = {}
        degraded = True
        if text.startswith('---'):
            parts = text.split('---', 2)
            if len(parts) >= 3:
                try:
                    import yaml
                    extracted = yaml.safe_load(parts[1]) or {}
                    if isinstance(extracted, dict) and extracted.get('id') == name:
                        degraded = False
                except Exception:
                    extracted = {}
        return (extracted if isinstance(extracted, dict) else {}), degraded

    def _materialize(self, model_name: str, name: str, rel: str, data: bytes, models: dict[str, Any] | None = None) -> ResolvedNodeDoc:
        """Documento indexado a partir de sus bytes ya leídos (autorizados)."""
        text, replaced = self._decode(data)
        doc = ResolvedNodeDoc(model_name=model_name, name=name, path=rel)
        doc.store_path = self.store_path
        doc.data, doc.text, doc.replaced = data, text, replaced
        try:
            doc.payload, doc.template = self._extract_payload(model_name, text, models)
        except Exception as exc:
            doc.extract_error = str(exc)
            doc.payload, fm_degraded = self._frontmatter_payload(text, name)
            # El modelo no carga o no valida: el documento esta degradado aunque el frontmatter
            # rescate un payload. La causa es la recibida (str de la excepcion), sin renombrarla.
            doc.is_degraded = True
            doc.degraded_reason = f'Fallo al validar documento en disco ({exc})'
        return doc

    def _match_indexed(self, ident: str, entries: list[dict[str, str]]) -> dict[str, str] | None:
        if ':' in ident or '/' in ident:
            # Model:name también encuentra la instancia de un submodelo (TaskDoc:x → TaskCodeDoc:x);
            # la familia la resuelve sldb, no esta capa.
            from sldb.api import AmbiguousDocument, resolve_indexed_document
            model_name, name = re.split(r'[:/]', ident, maxsplit=1)
            try:
                return resolve_indexed_document(self.store_path, model_name, name)
            except AmbiguousDocument as exc:
                raise WorkspaceError(str(exc), 400) from exc
        matches = [e for e in entries if e['name'] == ident]
        if len(matches) > 1:
            models = [e['model'] for e in matches]
            raise WorkspaceError(f'Identidad ambigua: {ident} existe en múltiples modelos ({", ".join(models)}). Use Model:name.', 400)
        return matches[0] if matches else None

    def _resolve_document(self, ident: str, markdown_only: bool = False) -> ResolvedNodeDoc:
        """Resuelve la identidad por índices y lee solo el documento pedido, tras las guardias."""
        try:
            entries = self._indexed()
        except Exception:
            entries = []
        entry = self._match_indexed(ident, entries)
        if entry is not None:
            _, rel, data = self._read_authorized(entry['path'], markdown_only)
            return self._materialize(entry['model'], entry['name'], rel, data)
        return self._resolve_document_fallback(ident, markdown_only)

    def _resolve_document_fallback(self, ident: str, markdown_only: bool) -> ResolvedNodeDoc:
        """Documento que los índices no listan: lo busca en el índice de aristas y rescata el
        frontmatter de los candidatos fijos, cada uno tras las guardias de ruta."""
        try:
            from sldb.api.edges.edge_reading import load_edge_index
            idx = load_edge_index(self.store_path, include_linked=False)
            resolved_target = self._fallback_target(ident, idx)
            if resolved_target:
                return self._fallback_doc(resolved_target, markdown_only)
        except WorkspaceError:
            raise
        except Exception:
            pass
        raise WorkspaceError(f'Documento no encontrado: {ident}', 404)

    def _fallback_target(self, ident: str, idx: Any):
        """(modelo, nombre) en el índice de aristas, o None; identidad pelada ambigua es 400."""
        target_key = f"sldb://document/{ident}" if ':' in ident else None
        m_name, d_name = ident.split(':', 1) if ':' in ident else (None, ident)
        if target_key and target_key in idx.nodes:
            return (m_name, d_name)
        if m_name:
            return None
        candidates = [k for k in idx.nodes if k.startswith('sldb://document/') and k.endswith(f":{d_name}")]
        if len(candidates) > 1:
            models = [c.replace('sldb://document/', '').split(':', 1)[0] for c in candidates]
            raise WorkspaceError(f'Identidad ambigua: {ident} existe en múltiples modelos ({", ".join(models)}). Use Model:name.', 400)
        if len(candidates) == 1:
            return candidates[0].replace('sldb://document/', '').split(':', 1)
        return None

    def _fallback_doc(self, resolved_target, markdown_only: bool) -> ResolvedNodeDoc:
        found_model, found_name = resolved_target
        doc = ResolvedNodeDoc(
            model_name=found_model, name=found_name, path='', payload={},
            is_degraded=True, degraded_reason='Documento no listado en los índices del store.',
        )
        doc.extract_error = doc.degraded_reason
        doc.store_path = self.store_path
        for rel in (
            f"desk/tasks/{found_name}.md",
            f"desk/contexts/{found_name}.md",
            f"desk/rituals/{found_name}.md",
            f"desk/roles/{found_name}.md",
            f"desk/runs/{found_name}.md",
            f"desk/relations/{found_name}.yaml",
            f"desk/relations/{found_name}.md",
        ):
            try:
                _, crel, data = self._read_authorized(rel, markdown_only=False)
            except WorkspaceError as exc:
                if exc.estado == 'no_existe':
                    continue
                raise
            text, replaced = self._decode(data)
            doc.path, doc.data, doc.text, doc.replaced = crel, data, text, replaced
            doc.payload, doc.is_degraded = self._frontmatter_payload(text, found_name)
            doc.degraded_reason = None if not doc.is_degraded else doc.degraded_reason
            if markdown_only and not crel.endswith('.md'):
                raise WorkspaceError('Solo se abren documentos Markdown (.md).', SOURCE_STATE_HTTP['no_markdown'], 'no_markdown')
            return doc
        return doc

    def _load_index(self) -> tuple[Any, str | None]:
        """Índice de aristas sin reconstruir (load_edge_index, include_linked=False)."""
        try:
            from sldb.api.edges.edge_reading import load_edge_index
            return load_edge_index(self.store_path, include_linked=False), None
        except Exception as exc:
            return None, str(exc)
