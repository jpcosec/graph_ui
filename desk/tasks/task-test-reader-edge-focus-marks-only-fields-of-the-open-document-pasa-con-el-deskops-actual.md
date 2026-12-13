---
sldb:
  by: agent
  at: '2026-12-13T18:52:16Z'
  authority: generated
  via: create_document
id: task-test-reader-edge-focus-marks-only-fields-of-the-open-document-pasa-con-el-deskops-actual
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

# test_reader_edge_focus_marks_only_fields_of_the_open_document pasa con el deskops actual

## Rationale

_Explain why this task exists or the business driver behind it._

En robocop2 con deskops de main falla en master: la vista ya no muestra la procedencia entrante BoardDoc:Board. que la prueba espera (visto por e8-81, igual en base y rama).

## Goal

_Describe the concrete result this task must produce._

Que la prueba pase 5 veces seguidas sin perder lo que verifica (el foco de arista marca solo los campos del documento abierto).

## Scope

_State what is in scope and what is out of scope._

Dentro: averiguar si cambió deskops (la arista ya no existe) o graph_ui (no la muestra); ajustar la fixture al deskops actual o arreglar la vista. Fuera: borrar la prueba.

## Implementation Path

_Outline the expected implementation route or affected surface._

Reproducir, mirar qué aristas entrantes devuelve el nodo, comparar con lo que espera la prueba.

## Validation

_List the checks required before this task can close._

- pytest tests/e2e_mindmap_workspace.py::test_reader_edge_focus_marks_only_fields_of_the_open_document

## Done When

_Name the observable condition that makes the task complete._

La prueba pasa 5/5 y el resto de e2e_mindmap_workspace.py no empeora.
