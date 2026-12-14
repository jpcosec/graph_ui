---
sldb:
  by: agent
  at: '2026-12-14T02:03:11Z'
  authority: generated
  via: create_document
id: task-las-funciones-js-de-graph-ui-fuera-de-la-notacion-y-del-workspace-no-superan-ccn-15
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

# las funciones JS de graph_ui fuera de la notación y del workspace no superan CCN 15

## Rationale

_Explain why this task exists or the business driver behind it._

lizard -C 15 marca 22 funciones en workspace/app.js, diagram-view, map-view, class-dialog, explorer, shell, mount-core, flow_editor y desk/*. La notación y la vista de nodo del workspace tienen tareas propias.

## Goal

_Describe the concrete result this task must produce._

lizard -C 15 vacío en esos archivos sin cambiar comportamiento.

## Scope

_State what is in scope and what is out of scope._

Dentro: los archivos listados. Fuera: views/specs/notation, views/workspace/node, document-dialog.js y Python.

## Implementation Path

_Outline the expected implementation route or affected surface._

Medir; partir con helpers y tablas; pruebas de Node y e2e de cada vista tocada en rama y base.

## Validation

_List the checks required before this task can close._

- node --test tests/*.test.mjs

## Done When

_Name the observable condition that makes the task complete._

lizard -C 15 vacío ahí; Node y e2e de las vistas tocadas iguales a la base.
