---
sldb:
  by: agent
  at: '2026-12-15T12:30:43Z'
  authority: generated
  via: create_document
id: task-el-paquete-del-editor-de-grafo-queda-sin-funciones-sobre-ccn-15-en-lizard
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

# el paquete del editor de grafo queda sin funciones sobre CCN 15 en lizard

## Rationale

_Explain why this task exists or the business driver behind it._

lizard -C 15 -w sobre frontends/graph-editor/lib (2026-12-15) marca 4 funciones: selectionFromFlowNodes 20, drawNode 18, notationCanvasContent 17, NotationCanvas 22 (179 líneas).

## Goal

_Describe the concrete result this task must produce._

Partir esas 4 funciones por responsabilidad sin cambiar comportamiento.

## Scope

_State what is in scope and what is out of scope._

frontends/graph-editor/lib/notation/notation-selection.mjs, notation-svg.mjs, notation-view.js.

## Implementation Path

_Outline the expected implementation route or affected surface._

Extraer funciones puras con nombre; NotationCanvas en hooks o subcomponentes.

## Validation

_List the checks required before this task can close._

- lizard, comparación de SVG y node --test.

## Done When

_Name the observable condition that makes the task complete._

lizard -C 15 -w -l javascript frontends/graph-editor/lib frontends/graph-editor/components sin avisos; SVG exportado de los fixtures idéntico byte a byte; node --test de notación y graph-editor igual que la base.
