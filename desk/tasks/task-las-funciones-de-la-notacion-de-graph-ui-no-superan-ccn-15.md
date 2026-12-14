---
sldb:
  by: agent
  at: '2026-12-14T02:00:47Z'
  authority: generated
  via: create_document
id: task-las-funciones-de-la-notacion-de-graph-ui-no-superan-ccn-15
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

# las funciones de la notación de graph_ui no superan CCN 15

## Rationale

_Explain why this task exists or the business driver behind it._

lizard -C 15 marca 15 funciones en frontends/mindmap/views/specs/notation/*.mjs (notation, deployment, swimlanes, layout…). El umbral 25 ya está limpio.

## Goal

_Describe the concrete result this task must produce._

lizard -C 15 vacío en views/specs/notation sin cambiar ninguna escena ni SVG.

## Scope

_State what is in scope and what is out of scope._

Dentro: los .mjs de la notación. Fuera: vistas del workspace y diálogos, que tienen otro trabajo en curso.

## Implementation Path

_Outline the expected implementation route or affected surface._

Medir; partir con helpers y tablas; comparar escena y SVG byte a byte contra la base; pruebas de Node y e2e de notación.

## Validation

_List the checks required before this task can close._

- node --test tests/*notation*.test.mjs

## Done When

_Name the observable condition that makes the task complete._

lizard -C 15 vacío ahí, escenas y SVG idénticos, Node y e2e de notación iguales a la base.
