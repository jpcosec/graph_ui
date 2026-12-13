---
sldb:
  by: agent
  at: '2026-12-13T19:30:36Z'
  authority: generated
  via: create_document
id: task-las-e2e-de-notacion-de-graph-ui-pasan-en-master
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

# las e2e de notación de graph_ui pasan en master

## Rationale

_Explain why this task exists or the business driver behind it._

En robocop2 con sldb/deskops/specir de main, master falla 2 de 20 e2e de notación: e2e_notation_class.py::test_r10_unrelated_classes_go_in_a_grid_and_the_whole_reads (zoom 0.78, texto mínimo 9.77 px) y e2e_embed_notation.py::test_embedded_notation_view_lists_draws_switches_and_fits_without_shell.

## Goal

_Describe the concrete result this task must produce._

Que las dos pasen 5 veces seguidas sin bajar lo que exigen.

## Scope

_State what is in scope and what is out of scope._

Dentro: arreglar el layout o la vista si no cumple, o la prueba si quedó desactualizada contra sldb/specir actuales (justificándolo). Fuera: bajar umbrales de legibilidad sin motivo.

## Implementation Path

_Outline the expected implementation route or affected surface._

Leer el mensaje, reproducir, arreglar; repetir 5 veces.

## Validation

_List the checks required before this task can close._

- pytest tests/e2e_notation_class.py tests/e2e_embed_notation.py

## Done When

_Name the observable condition that makes the task complete._

Las dos pasan 5/5 y las demás e2e de notación siguen verdes.
