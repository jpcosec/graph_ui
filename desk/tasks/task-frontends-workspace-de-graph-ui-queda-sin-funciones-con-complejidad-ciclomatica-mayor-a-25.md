---
sldb:
  by: agent
  at: '2026-12-13T15:31:00Z'
  authority: generated
  via: create_document
id: task-frontends-workspace-de-graph-ui-queda-sin-funciones-con-complejidad-ciclomatica-mayor-a-25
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

# frontends/workspace de graph_ui queda sin funciones con complejidad ciclomática mayor a 25

## Rationale

_Explain why this task exists or the business driver behind it._

lizard -C 25 -w frontends/workspace marca 4 funciones fuera del alcance de la tarea de frontends/mindmap: _build_changes_projection (CCN 32) y _extract_sections_prose (27) en serve.py; updateChromeFromOverview (28) y renderContextSidebar (26) en app.js. radon mi pone serve.py en rango C.

## Goal

_Describe the concrete result this task must produce._

Que lizard -C 25 -w frontends/workspace no marque nada, sin cambiar respuestas ni DOM.

## Scope

_State what is in scope and what is out of scope._

Dentro: partir por fases. Fuera: cambiar rutas, payloads o textos.

## Implementation Path

_Outline the expected implementation route or affected surface._

lizard y radon para medir; pruebas Python y e2e del workspace como red.

## Validation

_List the checks required before this task can close._

- lizard -C 25 -w frontends/workspace

## Done When

_Name the observable condition that makes the task complete._

lizard vacío y las pruebas del workspace dan igual que en la base.
