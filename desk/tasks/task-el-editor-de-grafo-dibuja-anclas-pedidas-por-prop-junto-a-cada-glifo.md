---
sldb:
  by: agent
  at: '2026-12-15T08:03:11Z'
  authority: generated
  via: create_document
id: task-el-editor-de-grafo-dibuja-anclas-pedidas-por-prop-junto-a-cada-glifo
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

# el editor de grafo dibuja anclas pedidas por prop junto a cada glifo

## Rationale

_Explain why this task exists or the business driver behind it._

Diseño G-A (e8-122, 2026-12-15) sobre el contrato de editores de sldb (docs/architecture/surface-is-an-editor-contract.md) y la prueba surface/dev/astryx-probe; reemplaza G-A1..G-A4 del plan fierros-hacia-afuera, escritas para React 18 sin build.

## Goal

_Describe the concrete result this task must produce._

Prop anchors que marca nodos reutilizando el render de markers; sceneFor y el exportador sin cambios.

## Scope

_State what is in scope and what is out of scope._

frontends/graph-editor/components.

## Implementation Path

_Outline the expected implementation route or affected surface._

Seguir la prueba de sldb surface/dev/astryx-probe (versiones, integration check/verify).

## Validation

_List the checks required before this task can close._

- node --test de export.

## Done When

_Name the observable condition that makes the task complete._

La demo muestra las anclas; el SVG exportado no cambia (test de export existente).
