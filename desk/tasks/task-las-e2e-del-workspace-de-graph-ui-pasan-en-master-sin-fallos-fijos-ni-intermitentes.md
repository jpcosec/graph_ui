---
sldb:
  by: agent
  at: '2026-12-13T18:24:04Z'
  authority: generated
  via: create_document
id: task-las-e2e-del-workspace-de-graph-ui-pasan-en-master-sin-fallos-fijos-ni-intermitentes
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

# las e2e del workspace de graph_ui pasan en master sin fallos fijos ni intermitentes

## Rationale

_Explain why this task exists or the business driver behind it._

En robocop2 con sldb/deskops/specir de main, master da 28 pasadas, 4 fallos y 1 error en e2e_mindmap_workspace/document_dialog/deskops/desk_ui: test_reader_unprepared_store_shows_rejection_in_graph_and_relations, test_explorer_long_paths_differing_only_at_the_end_are_fully_readable_and_open_their_origin, test_workspace_edit_field_conflict_keeps_local_and_reapply, un fallo de respuesta tardía y ERROR en test_document_dialog_creates_an_atomdoc_with_the_model_id_prefix. Además las dos pruebas de respuesta tardía del nodo fallan de forma intermitente (2/8 cada una).

## Goal

_Describe the concrete result this task must produce._

Que esas e2e pasen 5 veces seguidas en master.

## Scope

_State what is in scope and what is out of scope._

Dentro: arreglar la causa (código o prueba desactualizada contra sldb/deskops actuales); esperar condiciones en vez de tiempos fijos en las de respuesta tardía. Fuera: borrar o saltear pruebas.

## Implementation Path

_Outline the expected implementation route or affected surface._

Leer cada mensaje de error, reproducir, arreglar; repetir 5 veces.

## Validation

_List the checks required before this task can close._

- pytest tests/e2e_mindmap_workspace.py tests/e2e_mindmap_document_dialog.py

## Done When

_Name the observable condition that makes the task complete._

Las 5 pruebas y las 2 de respuesta tardía pasan 5/5 y el resto de esas e2e sigue verde.
