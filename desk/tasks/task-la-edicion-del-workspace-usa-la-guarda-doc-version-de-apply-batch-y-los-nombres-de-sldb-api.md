---
sldb:
  by: agent
  at: '2026-12-13T04:01:05Z'
  authority: generated
  via: create_document
id: task-la-edicion-del-workspace-usa-la-guarda-doc-version-de-apply-batch-y-los-nombres-de-sldb-api
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# la edición del workspace usa la guarda doc_version de apply_batch y los nombres de sldb.api

## Rationale

_Explain why this task exists or the business driver behind it._

sldb 707c69ddd: apply_batch guarda contra doc_version (la revisión de bytes que ve el consumidor), rechaza nombres pelados ambiguos y sldb.api reexporta SLDBStoreError, SLDBValidationError, RelationDoc y doc_version. La edición del workspace (626ef69) tenía un rodeo: contrastaba la revisión contra los bytes y pasaba como guarda el payload vigente, e importaba esos nombres de internos.

## Goal

_Describe the concrete result this task must produce._

Que las rutas de edición pasen la revisión del cliente como guarda de apply_batch e importen solo de sldb.api, con el mismo comportamiento (409 conservando el valor local).

## Scope

_State what is in scope and what is out of scope._

Dentro: workspace_routes.py (rutas field y relation) y los imports de sldb en frontends/mindmap; pruebas existentes de edición. Fuera: cambiar la UI.

## Implementation Path

_Outline the expected implementation route or affected surface._

Leer sldb 707c69ddd (CHANGELOG y tests) en origin/main.

## Validation

_List the checks required before this task can close._

- pytest tests/test_mindmap_workspace_edit.py

## Done When

_Name the observable condition that makes the task complete._

Las pruebas de edición y la e2e de 409 pasan con la guarda doc_version y sin imports de sldb.core/sldb.models en el código nuevo.
