---
sldb:
  by: agent
  at: '2026-12-14T00:23:10Z'
  authority: generated
  via: create_document
id: task-las-pruebas-de-graph-ui-quedan-sin-avisos-de-ruff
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

# las pruebas de graph_ui quedan sin avisos de ruff

## Rationale

_Explain why this task exists or the business driver behind it._

ruff check tests da 98 avisos: 69 E402 imports fuera del principio, 16 E741 nombres ambiguos, 7 F401, 5 F841 y 1 E731. frontends ya está limpio.

## Goal

_Describe the concrete result this task must produce._

ruff check tests limpio sin cambiar lo que comprueba ninguna prueba.

## Scope

_State what is in scope and what is out of scope._

Dentro: mover imports arriba o declarar el sys.path de forma que ruff lo acepte, renombrar ambiguos, quitar sin uso. Fuera: cambiar aserciones o borrar pruebas.

## Implementation Path

_Outline the expected implementation route or affected surface._

ruff --fix donde es seguro; a mano el resto; pruebas tocadas en rama y base.

## Validation

_List the checks required before this task can close._

- ruff check tests

## Done When

_Name the observable condition that makes the task complete._

ruff check tests limpio y las pruebas tocadas dan lo mismo que la base.
