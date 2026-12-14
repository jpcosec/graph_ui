---
sldb:
  by: agent
  at: '2026-12-14T07:00:49Z'
  authority: generated
  via: create_document
id: task-graph-ui-queda-sin-clones-de-codigo-en-frontends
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

# graph_ui queda sin clones de código en frontends

## Rationale

_Explain why this task exists or the business driver behind it._

jscpd --min-lines 6 encuentra 9 clones (76 líneas, 0.32%): serve.py de desk/workspace/mindmap, workspace_core/workspace_edit, notation-layout/deployment/swimlanes y dashboard/leads del flow_editor.

## Goal

_Describe the concrete result this task must produce._

jscpd --min-lines 6 sin clones en frontends (sin vendor ni node_modules), sin cambiar comportamiento.

## Scope

_State what is in scope and what is out of scope._

Dentro: los archivos con clones. Fuera: vendor, node_modules, tests.

## Implementation Path

_Outline the expected implementation route or affected surface._

Extraer cada clon a un helper compartido; escenas y SVG de notación byte a byte, Node y las pruebas Python de los servidores en rama y base.

## Validation

_List the checks required before this task can close._

- node --test tests/*.test.mjs; pytest tests/test_mindmap_workspace*.py tests/test_parallel_workspace_serve.py tests/test_desk_ui_routes.py

## Done When

_Name the observable condition that makes the task complete._

jscpd sin clones; ruff y lizard -C 15 limpios; Node y pruebas Python tocadas iguales a la base; escenas y SVG idénticos.
