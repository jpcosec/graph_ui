---
sldb:
  by: agent
  at: '2026-12-13T17:20:25Z'
  authority: generated
  via: create_document
id: task-las-funciones-de-graph-ui-con-mas-de-5-parametros-reciben-un-objeto-de-parametros-sin-cambiar-su-com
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

# las funciones de graph_ui con más de 5 parámetros reciben un objeto de parámetros sin cambiar su comportamiento

## Rationale

_Explain why this task exists or the business driver behind it._

ruff PLR0913 marca 7 funciones en frontends: 4 en workspace_routes.py, y una en sldb_adapter.py, projection_views.py y models_service.py. Listas largas repetidas: síntoma de Fowler para Introduce Parameter Object.

## Goal

_Describe the concrete result this task must produce._

ruff check --select PLR0913 frontends limpio sin cambiar rutas ni respuestas.

## Scope

_State what is in scope and what is out of scope._

Dentro: dataclasses de contexto para parámetros que viajan juntos. Fuera: cambiar rutas HTTP o payloads.

## Implementation Path

_Outline the expected implementation route or affected surface._

ruff PLR0913 para la lista; pruebas Python del workspace, compiler y endpoints como red.

## Validation

_List the checks required before this task can close._

- ruff check --select PLR0913 frontends

## Done When

_Name the observable condition that makes the task complete._

PLR0913 limpio y las pruebas del área dan igual que en la base.
