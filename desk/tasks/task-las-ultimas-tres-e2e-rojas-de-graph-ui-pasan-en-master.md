---
sldb:
  by: agent
  at: '2026-12-13T20:26:08Z'
  authority: generated
  via: create_document
id: task-las-ultimas-tres-e2e-rojas-de-graph-ui-pasan-en-master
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

# las últimas tres e2e rojas de graph_ui pasan en master

## Rationale

_Explain why this task exists or the business driver behind it._

Barrido de todas las e2e sobre master en robocop2 (sldb/deskops/specir de main): todo verde salvo e2e_mindmap_classes.py::test_class_editor_add_field_validate_and_promote, e2e_mindmap_compiler.py::test_compiler_dialog_import_and_roundtrip (timeout de wait_for_selector) y e2e_mindmap_deskops.py::test_workflow_board_context_filters_advance_and_real_empty_error.

## Goal

_Describe the concrete result this task must produce._

Que las tres pasen 5 veces seguidas.

## Scope

_State what is in scope and what is out of scope._

Dentro: arreglar la causa en código o en la prueba desactualizada contra sldb/deskops actuales. Fuera: saltear o borrar pruebas.

## Implementation Path

_Outline the expected implementation route or affected surface._

Leer cada mensaje, reproducir, arreglar, repetir 5 veces.

## Validation

_List the checks required before this task can close._

- pytest tests/e2e_mindmap_classes.py tests/e2e_mindmap_compiler.py tests/e2e_mindmap_deskops.py

## Done When

_Name the observable condition that makes the task complete._

Las tres pasan 5/5 y el resto de las e2e sigue verde.
