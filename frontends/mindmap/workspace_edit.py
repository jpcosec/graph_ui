"""Mixin de WorkspaceRoutes: workspace_edit."""

import re
from typing import Any
from mindmap.workspace_core import WorkspaceError, _FieldRelationState, _RelationEdit


class EditMixin:
    def workspace_edit_field(self, body: dict[str, Any]) -> tuple[dict[str, Any], int]:
        self._require_store()
        ident, field_path = body.get('id'), body.get('field_path')
        op, revision = body.get('op') or 'set', body.get('revision')
        if not isinstance(ident, str) or not ident:
            raise WorkspaceError('id es obligatorio.', 400)
        if not isinstance(field_path, str) or not field_path.strip():
            raise WorkspaceError('field_path es obligatorio.', 400)
        if op not in ('set', 'remove'):
            raise WorkspaceError('op debe ser set o remove.', 400)
        if not isinstance(revision, str) or not revision:
            raise WorkspaceError('revision es obligatoria.', 400)
        entry = self._resolve_entry(ident)
        doc = self._resolve_document(f"{entry['model']}:{entry['name']}", markdown_only=False)
        if doc.extract_error is not None:
            raise WorkspaceError(f'Documento degradado: {doc.extract_error}', 422)
        import copy
        from sldb.api import deep_delete, deep_set
        # Control de concurrencia: la revision del cliente se contrasta contra
        # el documento recien leido (409 sin escribir si cambio) y la guarda
        # atomica del lote es su doc_version (`expected_version`), revisada por
        # apply_batch bajo el store_lock entre procesos.
        stale = self._stale_conflict(doc, revision)
        if stale is not None:
            return stale
        original = copy.deepcopy(doc.payload or {})
        payload = copy.deepcopy(doc.payload or {})
        try:
            if op == 'set':
                deep_set(payload, field_path, body.get('value'), create=True)
            else:
                deep_delete(payload, field_path)
        except Exception as exc:
            raise WorkspaceError(str(exc), 422) from exc
        change = self._guarded_change(doc, payload, original)
        return self._run_batch([change], doc.model_name, doc.name, revision)

    def _prose_link_target(self, text: str | None, canon: str, name: str, requested: str) -> bool:
        if not text:
            return False
        for inner in re.findall(r'\[\[([^\]]+)\]\]', text):
            base = inner.split('#', 1)[0].split('|', 1)[0].strip()
            if base.startswith('local:'):
                base = base[len('local:'):]
            stem = base.rsplit('/', 1)[-1]
            if stem.endswith('.md'):
                stem = stem[:-3]
            if base in (requested, canon, name) or stem == name:
                return True
        return False

    def _relation_ref_fields(self, model_type: Any) -> tuple[list[str], dict[str, list[str]], dict[str, list[str]]]:
        references = list(getattr(model_type, '__references__', []) or [])
        containment = {str(k): list(v or []) for k, v in dict(getattr(model_type, '__containment__', {}) or {}).items()}
        ref_models = {str(k): list(v or []) for k, v in dict(getattr(model_type, '__reference_models__', {}) or {}).items()}
        return references, containment, ref_models

    def workspace_edit_relation(self, body: dict[str, Any]) -> tuple[dict[str, Any], int]:
        self._require_store()
        ident, action, kind = body.get('id'), body.get('action'), body.get('kind')
        target = body.get('target')
        revision = body.get('revision')
        if not isinstance(ident, str) or not ident:
            raise WorkspaceError('id es obligatorio.', 400)
        if action not in ('add', 'remove'):
            raise WorkspaceError('action debe ser add o remove.', 400)
        if kind not in ('field', 'relation_doc'):
            raise WorkspaceError('kind debe ser field o relation_doc.', 400)
        if not isinstance(revision, str) or not revision:
            raise WorkspaceError('revision es obligatoria.', 400)
        entry = self._resolve_entry(ident)
        doc = self._resolve_document(f"{entry['model']}:{entry['name']}", markdown_only=False)
        if doc.extract_error is not None:
            raise WorkspaceError(f'Documento degradado: {doc.extract_error}', 422)
        canon = f'{doc.model_name}:{doc.name}'
        t_model, t_name = self._resolve_target(target)
        t_canon = f'{t_model}:{t_name}'
        bases = self._family_bases()
        edit = _RelationEdit(body, doc, canon, t_model, t_name, t_canon, bases, action, revision)
        if kind == 'field':
            return self._edit_field_relation(edit)
        return self._edit_relation_doc_relation(edit)

    def _edit_field_relation(self, edit):
        body, doc = edit.body, edit.doc
        t_name, t_canon, action, revision = edit.t_name, edit.t_canon, edit.action, edit.revision
        field = body.get('field') or body.get('field_path')
        if not isinstance(field, str) or not field.strip():
            raise WorkspaceError('field es obligatorio para kind=field.', 400)
        import copy
        stale = self._stale_conflict(doc, revision)
        if stale is not None:
            return stale
        original = copy.deepcopy(doc.payload or {})
        payload = copy.deepcopy(doc.payload or {})
        current = payload.get(field)
        aliases = {t_canon, t_name, str(body.get('target') or '')}
        present = isinstance(current, list) and any(v in aliases for v in current)
        # Una arista que solo viene de la prosa no se quita desde el panel: se edita el texto.
        if action == 'remove' and not present and self._prose_link_target(doc.text, t_canon, t_name, str(body.get('target') or '')):
            raise WorkspaceError('Esa relación viene de un enlace en la prosa ([[...]]): edita el texto.', 422)
        self._check_field_relation_allowed(edit, field)
        state = _FieldRelationState(payload, field, current, aliases, present)
        self._apply_field_relation(edit, state)
        change = self._guarded_change(doc, payload, original)
        return self._run_batch([change], doc.model_name, doc.name, revision)

    def _check_field_relation_allowed(self, edit, field):
        doc, t_model, t_canon, bases = edit.doc, edit.t_model, edit.t_canon, edit.bases
        try:
            model_type = self._model_type(doc.model_name)
        except Exception as exc:
            raise WorkspaceError(str(exc), 422) from exc
        references, containment, ref_models = self._relation_ref_fields(model_type)
        if field not in references and field not in containment and field not in ref_models:
            raise WorkspaceError(f'Relación no válida: {field!r} no es un campo de referencia de {doc.model_name}.', 422)
        allowed = ref_models.get(field) or containment.get(field) or []
        if allowed and not self._model_allowed(allowed, t_model, bases):
            raise WorkspaceError(f'Relación no válida: {t_canon} no está permitido en {field} de {doc.model_name} (permitidos: {allowed}).', 422)

    def _apply_field_relation(self, edit, state):
        payload, field, current = state.payload, state.field, state.current
        action, aliases, t_canon, present = edit.action, state.aliases, edit.t_canon, state.present
        if isinstance(current, list):
            if action == 'add':
                if not present:
                    current.append(t_canon)
            else:
                payload[field] = [v for v in current if v not in aliases]
        elif isinstance(current, str):
            if action == 'add':
                payload[field] = t_canon
            else:
                self._remove_simple_field_relation(payload, field, current, aliases)
        else:
            # Campo de referencia ausente/Ninguno: solo una lista admite el alta.
            if action == 'add':
                payload[field] = [t_canon]
            else:
                raise WorkspaceError('Esa relación no está en este documento.', 422)

    def _remove_simple_field_relation(self, payload, field, current, aliases):
        if current in aliases:
            payload[field] = ''
        elif current:
            raise WorkspaceError('Esa relación no está en este documento.', 422)
