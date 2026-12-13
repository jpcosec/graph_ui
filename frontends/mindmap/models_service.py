"""Gateway al editor de clases: llama a ``sldb.api`` en el mismo proceso.

Son las mismas funciones públicas que usan las rutas ``POST /models*`` de
``sldb serve``; aquí solo se les pasa el store del adaptador. Es edición del contrato de un modelo, no de un documento. Cada operación atrapa
``SLDBError`` y lo reporta como ``{"ok": False, ...}`` a HTTP 200, nunca como un 500.

Imports perezosos (dentro de cada función): este módulo solo se usa en modo local; el modo
remote no debe cargar sldb. ``store`` es el ``SldbAdapter`` (lleva ``store`` y ``pythonpath``).

``detail`` emite el MISMO shape que sldb serve ``GET /models/detail``
(``{"ok": True, "model": <ModelDescription>}``).
"""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FieldAddParams:
    """Parámetros que viajan juntos al añadir un campo a un modelo."""

    model: str
    field_name: str
    field_type: str = "str"
    description: str = ""
    default: str = ""


def detail(store, model: str) -> dict[str, Any]:
    from sldb.api import describe_model
    from sldb.core.exceptions import SLDBError

    try:
        description = describe_model(store.store, model, store.pythonpath)
    except SLDBError as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "model": description.model_dump(mode="json")}


def list_models(store) -> list[dict[str, Any]]:
    from sldb.api import models_catalog
    from sldb.core.exceptions import SLDBError

    try:
        return models_catalog(store.store, store.root)
    except SLDBError:
        return []


def _draft_response(op, extra: dict[str, Any]) -> dict[str, Any]:
    """Corre una operación que deja un draft y arma la respuesta (misma forma que sldb serve)."""
    from sldb.core.exceptions import SLDBError

    try:
        draft = op()
    except SLDBError as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "draft_path": str(draft.draft_path), **extra}


def _report_response(op) -> dict[str, Any]:
    """Corre una operación que devuelve un reporte y arma la respuesta (misma forma que sldb serve)."""
    from sldb.core.exceptions import SLDBError

    try:
        report = op()
    except SLDBError as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, **report.model_dump(mode="json")}


def template_edit(store, model: str, content: str) -> dict[str, Any]:
    from sldb.api import edit_model_template

    return _draft_response(lambda: edit_model_template(store.store, model, content, store.pythonpath),
                           {"model": model})


def fields_add(store, params: FieldAddParams) -> dict[str, Any]:
    """Añade un campo al draft. ``default`` vacío se trata como "sin default"."""
    from sldb.api import add_model_field

    return _draft_response(
        lambda: add_model_field(store.store, params.model, params.field_name, params.field_type or "str", str(params.description or ""),
                                params.default or None, store.pythonpath),
        {"model": params.model, "field_name": params.field_name})


def fields_remove(store, model: str, field_name: str) -> dict[str, Any]:
    from sldb.api import remove_model_field

    return _draft_response(lambda: remove_model_field(store.store, model, field_name, store.pythonpath),
                           {"model": model, "field_name": field_name})


def validate(store, model: str) -> dict[str, Any]:
    from sldb.api import validate_model_draft

    return _report_response(lambda: validate_model_draft(store.store, model, store.pythonpath))


def promote(store, model: str) -> dict[str, Any]:
    from sldb.api import promote_model_draft

    return _report_response(lambda: promote_model_draft(store.store, model, store.pythonpath))
