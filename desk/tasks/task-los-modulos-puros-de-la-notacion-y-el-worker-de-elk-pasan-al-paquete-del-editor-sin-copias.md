---
sldb:
  by: agent
  at: '2026-12-15T08:03:05Z'
  authority: generated
  via: create_document
id: task-los-modulos-puros-de-la-notacion-y-el-worker-de-elk-pasan-al-paquete-del-editor-sin-copias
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

# los modulos puros de la notacion y el worker de ELK pasan al paquete del editor sin copias

## Rationale

_Explain why this task exists or the business driver behind it._

Diseño G-A (e8-122, 2026-12-15) sobre el contrato de editores de sldb (docs/architecture/surface-is-an-editor-contract.md) y la prueba surface/dev/astryx-probe; reemplaza G-A1..G-A4 del plan fierros-hacia-afuera, escritas para React 18 sin build.

## Goal

_Describe the concrete result this task must produce._

lib/notation/*.mjs con git mv desde views/specs/notation, imports de mindmap actualizados, worker via Vite.

## Scope

_State what is in scope and what is out of scope._

frontends/graph-editor/lib/notation y frontends/mindmap.

## Implementation Path

_Outline the expected implementation route or affected surface._

Seguir la prueba de sldb surface/dev/astryx-probe (versiones, integration check/verify).

## Validation

_List the checks required before this task can close._

- node --test y la demo.

## Done When

_Name the observable condition that makes the task complete._

node --test de notacion verde en la ruta nueva; grep de sceneFor da un solo origen; la demo dibuja un spec de fixture.
