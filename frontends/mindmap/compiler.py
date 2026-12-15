"""Compile a declarative mindmap JSON document into an SLDB store.

The JSON is the authoring format.  SLDB remains the runtime format: models are
Python ``StructuredNLDoc`` classes, documents are validated Markdown files and
the store indexes are rebuilt by the native SLDB operations.

Entry points:

- ``compile_json`` writes and returns a report (legacy apply-everything mode);
- ``validate_source`` checks the frozen contract without touching the store;
- ``plan_source`` is the dry-run: computes creates, changes and conflicts.

All store operations go through the shared ``sldb_adapter``.
"""

import argparse
import hashlib
import json
import re
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mindmap import contract as kb_contract
from mindmap.sldb_adapter import AdapterError, SldbAdapter, is_sldb_store


IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@dataclass(frozen=True)
class _PlanContext:
    """Parámetros que viajan juntos al planificar documentos (refs y store)."""

    adapter: Any
    existing: dict[str, Any]
    refs: dict[str, str]
    spec_models: dict[str, Any]
    temp_dir: Any


@dataclass(frozen=True)
class _PlanResults:
    """Acumuladores mutables del plan (las listas/dict se llenan en sitio)."""

    buckets: dict[str, list[Any]] = field(default_factory=lambda: {'creates': [], 'updates': [], 'conflicts': []})
    unchanged: list[Any] = field(default_factory=list)
    invalid: list[Any] = field(default_factory=list)
    unknown_models: list[Any] = field(default_factory=list)


@dataclass(frozen=True)
class _PlannedDocument:
    """Documento ya normalizado (nombre, modelo y payload) a validar/clasificar."""

    name: Any
    model_name: Any
    payload: dict[str, Any]


@dataclass(frozen=True)
class _CompileContext:
    """Parámetros que viajan juntos al aplicar la compilación."""

    store_path: Path
    spec: dict[str, Any]
    plan: dict[str, Any]
    registered: dict[str, str]
    existing: dict[str, Any]
    prepared: list[tuple[dict[str, Any], str, str, dict[str, Any]]]
    pythonpath: str


class CompileError(ValueError):
    """Input cannot be compiled without losing data or validity."""

    def __init__(self, message, *, completed=None, models_added=None):
        super().__init__(message)
        self.completed = completed or []
        self.models_added = models_added or []


def _ensure_object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise CompileError(f"{label} debe ser un objeto JSON.")
    return value


def _identifier(value: Any, label: str) -> str:
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise CompileError(f"{label} debe ser un identificador Python válido.")
    return value


def _type_expr(value: Any) -> str:
    if not isinstance(value, str) or not kb_contract.TYPE_EXPR.fullmatch(value) or "__" in value:
        raise CompileError(f"Tipo de campo inválido: {value!r}.")
    return value


def _field_source(field: dict[str, Any]) -> str:
    name = _identifier(field.get("name"), "El nombre del campo")
    description = field.get("description", name)
    if not isinstance(description, str):
        raise CompileError(f"Descripción inválida para {name}.")
    type_expr = _type_expr(field.get("type"))
    required = field.get("required", "default" not in field)
    if required and "default" not in field:
        return f"    {name}: {type_expr} = Field(description={description!r})"
    default = field.get("default")
    return f"    {name}: {type_expr} = Field(default={default!r}, description={description!r})"


def generate_models_module(spec: dict[str, Any], destination: Path) -> list[str]:
    """Generate Python model classes for JSON models without a ``ref``."""
    models = spec.get("models", [])
    if not isinstance(models, list):
        raise CompileError("models debe ser una lista.")
    generated: list[str] = []
    lines = ["from typing import Any", "", "from pydantic import Field", "", "from sldb.api import StructuredNLDoc", ""]
    for raw in models:
        model = _ensure_object(raw, "Cada model")
        if model.get("ref"):
            continue
        name, model_lines = _model_class_lines(model)
        lines.extend(model_lines)
        generated.append(name)
    if generated:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text("\n".join(lines), encoding="utf-8")
    return generated


def _model_class_lines(model: dict[str, Any]) -> tuple[str, list[str]]:
    name = _identifier(model.get("name"), "El nombre del modelo")
    fields = model.get("fields", [])
    if not isinstance(fields, list) or not fields:
        raise CompileError(f"El modelo {name} debe declarar fields o ref.")
    lines = [f"class {name}(StructuredNLDoc):", f"    __mindmap_spec__ = {model!r}"]
    if "family" in model:
        lines.append(f"    __family__ = {model['family']!r}")
    if "semantics" in model:
        lines.append(f"    __semantics__ = {model['semantics']!r}")
    fields_by_name = [_identifier(_ensure_object(item, f"Campo de {name}").get("name"), "El nombre del campo") for item in fields]
    default_template = "---\n" + "\n".join(
        f"{field}: ⸢rev•{field}⸥" for field in fields_by_name if field != "title"
    ) + "\n---\n" + (
        "# ⸢rev•title⸥" if "title" in fields_by_name else "\n".join(f"## {field}\n⸢rev•{field}⸥" for field in fields_by_name)
    )
    template = model.get("template", default_template)
    if not isinstance(template, str):
        raise CompileError(f"Template inválido para {name}.")
    lines.append(f"    __template__ = {template!r}")
    lines.extend(_model_graph_lines(model, name))
    for raw_field in fields:
        lines.append(_field_source(_ensure_object(raw_field, f"Campo de {name}")))
    lines.append("")
    return name, lines


def _model_graph_lines(model: dict[str, Any], name: str) -> list[str]:
    lines: list[str] = []
    # Metadatos de grafo del contrato: referencias y contención declaradas.
    reference_names = [r.get("field") for r in model.get("references", []) or [] if isinstance(r, dict)]
    if reference_names:
        lines.append(f"    __references__ = {reference_names!r}")
    containment = model.get("containment")
    if containment:
        if not isinstance(containment, dict) or not all(
            isinstance(k, str) and isinstance(v, list) and all(isinstance(t, str) for t in v)
            for k, v in containment.items()
        ):
            raise CompileError(f"containment inválido para {name}: debe ser campo -> [modelos].")
        lines.append(f"    __containment__ = {containment!r}")
    return lines


def _model_ref(model: dict[str, Any], generated_module: str) -> str:
    ref = model.get("ref")
    if ref:
        if not isinstance(ref, str) or ":" not in ref:
            raise CompileError(f"Ref inválida para {model.get('name')!r}.")
        expected = str(model.get("name", ""))
        actual = ref.rsplit(":", 1)[1].split(".")[-1]
        if expected != actual:
            raise CompileError(f"El nombre {expected!r} no coincide con la clase de {ref!r}.")
        return ref
    return f"{generated_module}:{model['name']}"


def validate_source(source: str | Path | dict[str, Any]) -> dict[str, Any]:
    """Modo ``validate``: valida el contrato congelado sin tocar el store."""
    spec = _ensure_object(json.loads(Path(source).read_text(encoding="utf-8")) if isinstance(source, (str, Path)) else source, "El documento raíz")
    try:
        kb_contract.validate(spec)
    except kb_contract.ContractError as exc:
        return {"ok": False, "errors": [str(exc)]}
    return {"ok": True, "version": kb_contract.CONTRACT_VERSION,
            "models": [m.get("name") for m in spec.get("models", [])],
            "documents": [d.get("id", d.get("name")) for d in spec.get("documents", [])]}


def plan_source(source: str | Path | dict[str, Any], store: str | Path) -> dict[str, Any]:
    """Modo ``dry-run``: calcula altas, cambios, conflictos e impacto sin escribir.

    Un store inexistente es un caso válido de planificación: todo son altas y
    modelos nuevos, sin conflictos. Cada payload se valida contra SLDB (por
    ref, sin registrar nada) y los ``updates`` solo incluyen documentos cuyo
    contenido realmente cambia.
    """
    spec = _ensure_object(json.loads(Path(source).read_text(encoding="utf-8")) if isinstance(source, (str, Path)) else source, "El documento raíz")
    kb_contract.validate(spec)
    store_path = Path(store).resolve()
    adapter = SldbAdapter(store_path)
    if is_sldb_store(store_path):
        existing = {d.name: d for d in adapter.documents()}
        registered_models = adapter.model_refs()
        declarations = {m['name']: m for m in adapter.export_models()}
    else:
        existing, registered_models = {}, {}
        declarations = {}

    # Resolución de refs: modelos registrados del store o declarados en el spec.
    # Los modelos inline (fields sin ref) se validan en un módulo temporal.
    spec_models = {m.get("name"): m for m in spec.get("models", [])}
    model_conflicts = [
        {'model': name, 'reason': 'La declaración difiere del modelo registrado; la importación no migra clases.'}
        for name, model in spec_models.items()
        if name in registered_models and (
            model.get('ref') != registered_models[name] if model.get('ref')
            else model != declarations[name]
        )
    ]
    refs, temp_dir = dict(registered_models), None
    try:
        refs, temp_dir = _plan_resolve_refs(spec_models, registered_models, refs)
        invalid_models = _plan_invalid_models(spec_models, refs, temp_dir)
        context = _PlanContext(adapter, existing, refs, spec_models, temp_dir)
        result = _plan_documents(spec.get("documents", []), context)
        return {"ok": True, **result, "model_conflicts": model_conflicts,
                "invalid_models": invalid_models,
                "new_models": [n for n in spec_models if n not in registered_models]}
    finally:
        if temp_dir:
            sys.modules.pop("_plan_models", None)
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)


def _plan_resolve_refs(spec_models, registered_models, refs):
    generated_names, temp_dir = [], None
    for name, model in spec_models.items():
        if name in refs:
            continue
        if model.get("ref"):
            refs[name] = model["ref"]
        elif not generated_names:
            temp_dir = tempfile.mkdtemp(prefix="kb-plan-")
            # El nombre de módulo se reusa entre dry-runs del mismo proceso:
            # sin esto, un segundo dry-run con schemas inline distintos
            # resolvería las clases viejas desde sys.modules.
            sys.modules.pop("_plan_models", None)
            generated_names = generate_models_module(
                {'models': [m for n, m in spec_models.items() if n not in registered_models]},
                Path(temp_dir) / "_plan_models.py")
            for generated in generated_names:
                refs[generated] = f"_plan_models:{generated}"
    return refs, temp_dir


def _plan_invalid_models(spec_models, refs, temp_dir):
    # Un modelo sin documentos también debe ser importable. De otro modo
    # el plan puede aprobarlo y fallar tras registrar otros modelos.
    invalid_models = []
    for name in spec_models:
        try:
            SldbAdapter.resolve_ref(refs[name], str(Path(temp_dir)) if temp_dir else None)
        except AdapterError as exc:
            invalid_models.append({'model': name, 'error': str(exc)})
    return invalid_models


def _plan_documents(documents, context):
    results = _PlanResults()
    for raw in documents:
        _plan_one_document(raw, context, results)
    buckets = results.buckets
    return {"creates": buckets['creates'], "updates": buckets['updates'], "unchanged": results.unchanged,
            "conflicts": buckets['conflicts'], "invalid_payloads": results.invalid,
            "unknown_models": results.unknown_models}


def _plan_one_document(raw, context, results):
    doc = _ensure_object(raw, "Cada document")
    name, model_name = doc.get("id", doc.get("name")), doc.get("model")
    if model_name not in context.refs and model_name not in context.spec_models:
        results.unknown_models.append(name)
        return
    payload = dict(doc.get("payload") or {})
    payload.setdefault("id", name)
    if payload['id'] != name:
        results.invalid.append({'id': name, 'error': 'payload.id debe coincidir con documents[].id.'})
        return
    planned = _PlannedDocument(name, model_name, payload)
    if model_name in context.refs and not _plan_validate_ref(planned, context, results.invalid):
        return
    _plan_classify(planned, context, results)


def _plan_validate_ref(planned, context, invalid):
    # Validación real contra SLDB: por ref si ya está resuelta.
    try:
        valid, details = SldbAdapter.validate_ref(context.refs[planned.model_name], planned.payload, str(Path(context.temp_dir)) if context.temp_dir else None)
    except AdapterError as exc:
        invalid.append({"id": planned.name, "error": str(exc)})
        return False
    if not valid:
        invalid.append({"id": planned.name, "error": f"payload no pasa el round-trip: {details}"})
        return False
    return True


def _plan_classify(planned, context, results):
    name, model_name, payload = planned.name, planned.model_name, planned.payload
    buckets = results.buckets
    current = context.existing.get(name)
    if current is None:
        # Mismo pythonpath (por defecto) con el que se cargó `existing` arriba:
        # los modelos nuevos del temp_dir nunca tienen documentos previos, así
        # que no necesitan resolverse para este chequeo.
        output = context.adapter.default_document_path(model_name, name)
        if output.exists():
            buckets['conflicts'].append({'id': name, 'reason': 'El archivo destino ya existe sin estar registrado.'})
        else:
            buckets['creates'].append(name)
    elif current.model_name != model_name:
        buckets['conflicts'].append({"id": name, "reason": f"ya existe como {current.model_name}"})
    elif current.payload != payload:
        buckets['updates'].append(name)
    else:
        results.unchanged.append(name)


def compile_json(source: str | Path | dict[str, Any], store: str | Path, *, module_path: str | Path | None = None) -> dict[str, Any]:
    """Compile *source* into *store* and return a machine-readable report.

    Aplicación segura: contrato, modelos y TODOS los payloads se validan antes
    de registrar modelos o escribir documentos. Un error de validación deja el
    store intacto (ningún modelo registrado a medias).
    """
    spec = _ensure_object(json.loads(Path(source).read_text(encoding="utf-8")) if isinstance(source, (str, Path)) else source, "El documento raíz")
    kb_contract.validate(spec)
    models = spec.get("models", [])
    documents = spec.get("documents", [])
    store_path = Path(store).resolve()
    root = store_path.parent
    plan = plan_source(spec, store_path)
    if any(plan.get(key) for key in ('conflicts', 'invalid_payloads', 'unknown_models', 'model_conflicts', 'invalid_models')):
        raise CompileError('No se puede compilar: modelo desconocido o inválido, conflicto o payload inválido. ' + json.dumps(plan, ensure_ascii=False))
    # Never overwrite the module backing already registered classes.
    new_spec = {'models': [m for m in models if m['name'] in plan['new_models']]}
    digest = hashlib.sha256(json.dumps(new_spec, sort_keys=True).encode()).hexdigest()[:16]
    module_file = Path(module_path).resolve() if module_path else root / f"_sldb_compiled_{digest}.py"
    generated = generate_models_module(new_spec, module_file)
    pythonpath = str(module_file.parent)
    module_name = module_file.stem
    # El mismo nombre de módulo se reusa entre compilaciones (p.ej. en tests o
    # sucesivos applies); sin esto resolve_model_ref devolvería la versión vieja.
    sys.modules.pop(module_name, None)

    # ---- Fase 1: resolver refs y prevalidar TODO sin tocar el store. ----
    registered, existing = _compile_resolve(models, store_path, pythonpath, module_name)
    prepared = _compile_prepare_documents(documents, registered, existing, pythonpath)
    # ---- Fase 2: todo validado; registrar modelos y escribir documentos. ----
    context = _CompileContext(store_path, spec, plan, registered, existing, prepared, pythonpath)
    written, models_added = _compile_apply(context)
    return {"ok": True, "store": str(store_path), "module": str(module_file), "models": list(registered), "generated_models": generated, "documents": written}


def _compile_resolve(models, store_path, pythonpath, module_name):
    store_existed = is_sldb_store(store_path)
    registered: dict[str, str] = SldbAdapter(store_path).model_refs() if store_existed else {}
    for raw in models:
        model = _ensure_object(raw, "Cada model")
        name = _identifier(model.get("name"), "El nombre del modelo")
        if name not in registered:
            registered[name] = _model_ref(model, module_name)
    existing = {}
    if store_existed:
        existing = {d.name: d for d in SldbAdapter(store_path).documents(pythonpath)}
    return registered, existing


def _compile_prepare_documents(documents, registered, existing, pythonpath):
    prepared: list[tuple[dict[str, Any], str, str, dict[str, Any]]] = []
    seen: set[str] = set()
    for raw in documents:
        prepared.append(_compile_prepare_one(raw, registered, existing, pythonpath, seen))
    return prepared


def _compile_prepare_one(raw, registered, existing, pythonpath, seen):
    doc = _ensure_object(raw, "Cada document")
    name = doc.get("id", doc.get("name"))
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,159}", name) or name in seen:
        raise CompileError(f"ID de documento inválido o duplicado: {name!r}.")
    seen.add(name)
    model_name = doc.get("model")
    if model_name not in registered:
        raise CompileError(f"El documento {name} referencia un modelo desconocido: {model_name!r}.")
    payload = doc.get("payload", {})
    if not isinstance(payload, dict):
        raise CompileError(f"payload inválido en {name}.")
    payload = dict(payload)
    payload.setdefault("id", name)
    # Validación por ref: no requiere que el modelo esté registrado en el store.
    try:
        valid, details = SldbAdapter.validate_ref(registered[model_name], payload, pythonpath)
    except AdapterError as exc:
        raise CompileError(f"{name}: {exc}") from exc
    if not valid:
        raise CompileError(f"{name}: payload no pasa el round-trip de SLDB: {details}")
    current = existing.get(name)
    if current and current.model_name != model_name:
        raise CompileError(f"{name} ya existe como {current.model_name}; no se cambia de clase automáticamente.")
    return (doc, name, model_name, payload)


def _compile_apply(context):
    store_path, spec, plan = context.store_path, context.spec, context.plan
    registered, existing, prepared, pythonpath = context.registered, context.existing, context.prepared, context.pythonpath
    adapter = SldbAdapter(store_path)
    adapter.init_store()
    existing_models = adapter.model_names()
    written: list[str] = []
    models_added: list[str] = []
    try:
        for name, ref in registered.items():
            if name not in existing_models:
                adapter.add_model(ref, pythonpath=pythonpath)
                models_added.append(name)
        for _doc, name, model_name, payload in prepared:
            if name in plan['unchanged']:
                continue
            if name in existing:
                adapter.update_document(existing[name], payload, pythonpath)
            else:
                output = adapter.default_document_path(model_name, name, pythonpath)
                adapter.create_document(name, model_name, payload, output, pythonpath)
            written.append(name)
        view = spec.get("view")
        if view is not None:
            adapter.write_view(view)
    except (Exception, SystemExit) as exc:
        raise CompileError(f'La compilación no se completó: {exc}', completed=written, models_added=models_added) from exc
    return written, models_added


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compila JSON declarativo a un store SLDB.")
    parser.add_argument("source", help="Archivo JSON de entrada")
    parser.add_argument("--store", required=True, help="Ruta al .sldb destino")
    parser.add_argument("--module", help="Ruta del módulo Python generado")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(compile_json(args.source, args.store, module_path=args.module), ensure_ascii=False, indent=2))
    except (CompileError, OSError, SystemExit) as exc:
        print(f"compile error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
