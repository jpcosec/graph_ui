---
sldb:
  by: agent
  at: '2026-12-14T02:17:07Z'
  authority: generated
  via: create_document
id: task-las-funciones-python-de-graph-ui-no-superan-ccn-15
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

# las funciones Python de graph_ui no superan CCN 15

## Rationale

_Explain why this task exists or the business driver behind it._

lizard -C 15 marca 6: workspace/service.py node_detail (16), workspace/overview_service.py overview (18), mindmap/workspace_marks.py _anchor_target (17), workspace_graph.py workspace_node (20), deskops_routes.py board (21), workspace_relations.py _check_relation_cardinality (16).

## Goal

_Describe the concrete result this task must produce._

lizard -C 15 vacío en el Python de frontends sin cambiar respuestas.

## Scope

_State what is in scope and what is out of scope._

Dentro: esas 6 funciones. Fuera: workspace_core.py y los e2e, que tienen otro trabajo en curso.

## Implementation Path

_Outline the expected implementation route or affected surface._

Partir con helpers y tablas; pruebas Python de las rutas tocadas en rama y base.

## Validation

_List the checks required before this task can close._

- pytest tests/test_mindmap_workspace*.py tests/test_desk_ui_routes.py tests/test_mindmap_deskops.py

## Done When

_Name the observable condition that makes the task complete._

lizard -C 15 vacío en Python, ruff limpio, pruebas iguales a la base.
