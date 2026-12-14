"""Mixin de WorkspaceRoutes: workspace_relations."""

import re
from typing import Any
from mindmap.workspace_core import WorkspaceError


class RelationsMixin:
    def _payloads_of_model(self, model_name: str) -> list[dict[str, Any]]:
        """Payloads completos de un modelo, leidos uno a uno tras las guardias.

        El payload indexado de RelationDoc/RelationTypeDoc viene vacio (su proyeccion
        no incluye esos campos), asi que sus campos se leen del documento autorizado,
        nunca de un archivo sin pasar las guardias. Los no autorizados se omiten."""
        out = []
        models: dict[str, Any] = {}
        for entry in self._indexed():
            if entry['model'] != model_name:
                continue
            try:
                _, _rel, data = self._read_authorized(entry['path'], markdown_only=False)
                text, _ = self._decode(data)
                payload, _tpl = self._extract_payload(model_name, text, models)
            except Exception:
                continue
            out.append({'name': entry['name'], 'model': entry['model'], 'path': entry['path'], 'payload': dict(payload or {})})
        return out

    def _relation_types(self) -> list[dict[str, Any]]:
        return [r['payload'] for r in self._payloads_of_model('RelationTypeDoc')]

    def _relation_docs(self) -> list[dict[str, Any]]:
        return self._payloads_of_model('RelationDoc')

    def _edit_relation_doc_relation(self, edit):
        body, doc = edit.body, edit.doc
        action, revision = edit.action, edit.revision
        relation_type = body.get('relation_type') or body.get('field')
        if not isinstance(relation_type, str) or not relation_type.strip():
            raise WorkspaceError('relation_type es obligatorio para kind=relation_doc.', 400)
        # La revision es la del documento fuente: si cambio, 409 antes de tocar nada.
        # El alta/baja de un RelationDoc no lleva la guarda del fuente (apply_batch
        # guarda el documento de cada cambio: un create no chequea version y un
        # untrack guardaria el RelationDoc, no el fuente), asi que esta
        # contrastacion previa es su control de concurrencia.
        stale = self._stale_conflict(doc, revision)
        if stale is not None:
            return stale
        rtype = self._check_relation_doc_type(edit, relation_type)
        existing = self._relation_docs()
        matching = self._matching_relation_docs(edit, existing, relation_type)
        if action == 'remove':
            return self._remove_relation_doc(edit, matching)
        if matching:
            body_ok = self._success_body(doc.model_name, doc.name)
            body_ok['relation_doc'] = matching[0]['name']
            return body_ok, 200
        self._check_relation_cardinality(edit, rtype, relation_type, existing)
        return self._create_relation_doc(edit, relation_type, existing)

    def _check_relation_doc_type(self, edit, relation_type):
        doc, canon, t_model, t_canon, bases = edit.doc, edit.canon, edit.t_model, edit.t_canon, edit.bases
        types = {str(t.get('name') or ''): t for t in self._relation_types()}
        rtype = types.get(relation_type)
        if rtype is None:
            raise WorkspaceError(f'Relación no válida: no hay RelationTypeDoc {relation_type!r}.', 422)
        source_types = list(rtype.get('source_types') or [])
        target_types = list(rtype.get('target_types') or [])
        if not self._model_allowed(source_types, doc.model_name, bases):
            raise WorkspaceError(f'Relación no válida: {canon} no es un origen de {relation_type!r} (origenes: {source_types}).', 422)
        if not self._model_allowed(target_types, t_model, bases):
            raise WorkspaceError(f'Relación no válida: {t_canon} no es un destino de {relation_type!r} (destinos: {target_types}).', 422)
        return rtype

    def _matching_relation_docs(self, edit, existing, relation_type):
        canon, doc, t_canon, t_name = edit.canon, edit.doc, edit.t_canon, edit.t_name
        def _same(row):
            p = row['payload']
            return (str(p.get('relation_type') or '') == relation_type and str(p.get('source_id') or '') in (canon, doc.name)
                    and str(p.get('target_id') or '') in (t_canon, t_name))
        return [r for r in existing if _same(r)]

    def _remove_relation_doc(self, edit, matching):
        body, doc, t_canon, t_name, revision = edit.body, edit.doc, edit.t_canon, edit.t_name, edit.revision
        if not matching:
            if self._prose_link_target(doc.text, t_canon, t_name, str(body.get('target') or '')):
                raise WorkspaceError('Esa relación viene de un enlace en la prosa ([[...]]): edita el texto.', 422)
            raise WorkspaceError('Esa relación no está en este documento.', 422)
        change = {'id': f"RelationDoc/{matching[0]['name']}", 'action': 'untrack'}
        status_body, status = self._run_batch([change], doc.model_name, doc.name, revision)
        if status == 200:
            status_body['relation_doc'] = matching[0]['name']
        return status_body, status

    # cardinality -> ((campo, valor, sufijo del mensaje), ...): basta un uso en
    # cualquiera de los extremos indicados para rechazar la nueva relación.
    _CARDINALITY_LIMITS = {
        'one_to_one': (
            ('source_id', 'source', 'y ya está en uso.'),
            ('target_id', 'target', 'y ya está en uso.'),
        ),
        'one_to_many': (('target_id', 'target', 'y el destino ya tiene un origen.'),),
        'many_to_one': (('source_id', 'source', 'y el origen ya tiene un destino.'),),
    }

    def _check_relation_cardinality(self, edit, rtype, relation_type, existing):
        endpoints = {'source': edit.canon, 'target': edit.t_canon}
        cardinality = str(rtype.get('cardinality') or 'many_to_many')
        same_type = [r for r in existing if str(r['payload'].get('relation_type') or '') == relation_type]
        for key, endpoint, suffix in self._CARDINALITY_LIMITS.get(cardinality, ()):
            value = endpoints[endpoint]
            if any(str(r['payload'].get(key) or '') in (value, value.rsplit(':', 1)[-1]) for r in same_type):
                raise WorkspaceError(f'Relación no válida: {relation_type!r} es {cardinality} {suffix}', 422)

    def _create_relation_doc(self, edit, relation_type, existing):
        doc, canon, t_canon, t_name, revision = edit.doc, edit.canon, edit.t_canon, edit.t_name, edit.revision
        slug = re.sub(r'[^A-Za-z0-9_-]+', '-', f'{relation_type}-{doc.name}-{t_name}').strip('-') or 'relation'
        taken = {str(r.get('name') or '') for r in existing}
        rel_name, n = slug, 2
        while rel_name in taken:
            rel_name, n = f'{slug}-{n}', n + 1
        payload = {
            'title': f'{relation_type}: {canon} -> {t_canon}',
            'source_id': canon, 'target_id': t_canon, 'relation_type': relation_type,
            'condition': '', 'notes': '', 'attributes': {},
        }
        change = {'id': rel_name, 'action': 'create', 'model': 'RelationDoc', 'payload': payload}
        status_body, status = self._run_batch([change], doc.model_name, doc.name, revision)
        if status == 200:
            status_body['relation_doc'] = rel_name
        return status_body, status

    def workspace_relation_options(self, ident: str) -> dict[str, Any]:
        """Relaciones validas para un documento, sin abrir ningun Markdown (solo indices)."""
        self._require_store()
        entry = self._resolve_entry(ident)
        canon = f"{entry['model']}:{entry['name']}"
        try:
            model_type = self._model_type(entry['model'])
        except Exception as exc:
            raise WorkspaceError(str(exc), 422) from exc
        bases = self._family_bases()
        entries = self._indexed()
        def _targets(allowed):
            return [f"{e['model']}:{e['name']}" for e in entries if self._model_allowed(allowed, e['model'], bases)]
        references, containment, ref_models = self._relation_ref_fields(model_type)
        field_options = []
        for field in sorted(set(references) | set(containment) | set(ref_models)):
            allowed = ref_models.get(field) or containment.get(field) or []
            field_options.append({'kind': 'field', 'field': field, 'allowed_models': allowed, 'targets': _targets(allowed)})
        relation_options = []
        for rtype in self._relation_types():
            if not self._model_allowed(list(rtype.get('source_types') or []), entry['model'], bases):
                continue
            relation_options.append({
                'kind': 'relation_doc', 'relation_type': str(rtype.get('name') or ''),
                'cardinality': str(rtype.get('cardinality') or ''),
                'source_types': list(rtype.get('source_types') or []),
                'target_types': list(rtype.get('target_types') or []),
                'targets': _targets(list(rtype.get('target_types') or [])),
            })
        revision, _payload = self._current_of(entry['model'], entry['name'])
        return {
            'ok': True, 'id': canon, 'revision': revision,
            'options': [*field_options, *relation_options],
            'fields': field_options, 'relation_types': relation_options,
        }
