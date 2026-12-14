---
sldb:
  by: agent
  at: '2026-12-14T00:08:32Z'
  authority: generated
  via: create_document
id: task-las-e2e-de-conflicto-de-edicion-y-de-alta-de-atomdoc-pasan-en-master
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

# las e2e de conflicto de edición y de alta de AtomDoc pasan en master

## Rationale

_Explain why this task exists or the business driver behind it._

En robocop2 (sldb/deskops/specir de main) fallan en master, 2 de 2 veces: e2e_mindmap_workspace.py::test_workspace_edit_field_conflict_keeps_local_and_reapply (queda un edit-conflict visible después de Reaplicar) y e2e_mindmap_document_dialog.py::test_document_dialog_creates_an_atomdoc_with_the_model_id_prefix.

## Goal

_Describe the concrete result this task must produce._

Que las dos pasen 5 veces seguidas.

## Scope

_State what is in scope and what is out of scope._

Dentro: arreglar la causa en la vista o en la prueba desactualizada contra sldb/deskops actuales. Fuera: saltear pruebas; reimplementar sldb.

## Implementation Path

_Outline the expected implementation route or affected surface._

Leer cada mensaje completo, reproducir, arreglar, repetir 5 veces.

## Validation

_List the checks required before this task can close._

- pytest tests/e2e_mindmap_workspace.py tests/e2e_mindmap_document_dialog.py

## Done When

_Name the observable condition that makes the task complete._

Las dos pasan 5/5 y las demás e2e de esos archivos siguen verdes.
