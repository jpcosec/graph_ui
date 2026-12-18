"""Mixin de WorkspaceRoutes: workspace_annotations.

Anotar un documento desde la vista Specs. graph_ui no modela la anotación ni resuelve el destino:
pide a `sldb.api.create_annotation` / `list_annotations` (AnnotationDoc de sldb, W3C Web Annotation)
y traduce sus errores a estados HTTP. Un destino que ningún documento tiene es 404 y no se escribe.
"""

from typing import Any
from mindmap.workspace_core import WorkspaceError, store_error_503

# Quien firma las anotaciones hechas desde esta interfaz: el servidor local no conoce un usuario.
ANNOTATION_CREATOR = 'graph_ui'
_OPTIONAL_FIELDS = ('title', 'selector_field', 'selector_exact', 'motivation', 'status')


def _text(body: dict[str, Any], key: str) -> str:
    value = body.get(key)
    return value.strip() if isinstance(value, str) else ''


class AnnotationsMixin:
    def _annotation_call(self, call, *args):
        """Llama a sldb.api traduciendo destino desconocido (404), payload inválido (422) y store (503)."""
        from sldb.api import SLDBDocumentTargetError, SLDBValidationError
        try:
            return call(self._require_store(), *args)
        except SLDBDocumentTargetError as exc:
            raise WorkspaceError(str(exc), 404) from exc
        except SLDBValidationError as exc:
            raise WorkspaceError(str(exc), 422) from exc
        except Exception as exc:
            translated = store_error_503(exc)
            if translated is not None:
                raise translated from exc
            raise

    def _get_annotations(self, query: dict[str, Any]) -> dict[str, Any]:
        target = (query.get('target') or [''])[0].strip()
        if not target:
            raise WorkspaceError('Parámetro target es obligatorio.', 400)
        from sldb.api import list_annotations
        return {'ok': True, 'target': target, 'annotations': self._annotation_call(list_annotations, target)}

    def workspace_create_annotation(self, body: dict[str, Any]) -> tuple[dict[str, Any], int]:
        target, text = _text(body, 'target'), _text(body, 'body')
        if not target:
            raise WorkspaceError('target es obligatorio.', 400)
        if not text:
            raise WorkspaceError('body es obligatorio: la anotación no puede estar vacía.', 400)
        fields = {'body': text, 'creator': _text(body, 'creator') or ANNOTATION_CREATOR}
        fields.update({k: body[k] for k in _OPTIONAL_FIELDS if isinstance(body.get(k), str) and body[k]})
        from sldb.api import create_annotation
        ref = self._annotation_call(create_annotation, target, fields)
        return {'ok': True, 'target': target, 'name': getattr(ref, 'name', None), 'id': f"AnnotationDoc:{getattr(ref, 'name', '')}"}, 201
