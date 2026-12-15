---
sldb:
  by: agent
  at: '2026-12-15T08:03:09Z'
  authority: generated
  via: create_document
id: task-el-editor-de-grafo-trae-la-maquina-de-guardado-xstate-de-la-prueba-y-se-monta-con-mount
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

# el editor de grafo trae la maquina de guardado XState de la prueba y se monta con mount

## Rationale

_Explain why this task exists or the business driver behind it._

Diseño G-A (e8-122, 2026-12-15) sobre el contrato de editores de sldb (docs/architecture/surface-is-an-editor-contract.md) y la prueba surface/dev/astryx-probe; reemplaza G-A1..G-A4 del plan fierros-hacia-afuera, escritas para React 18 sin build.

## Goal

_Describe the concrete result this task must produce._

lib/saveFlow.ts adaptado de astryx-probe (proponer, aplicar, deshacer; sin gestos aun), mount() en lib/mount.tsx, files del paquete declarados.

## Scope

_State what is in scope and what is out of scope._

frontends/graph-editor/lib.

## Implementation Path

_Outline the expected implementation route or affected surface._

Seguir la prueba de sldb surface/dev/astryx-probe (versiones, integration check/verify).

## Validation

_List the checks required before this task can close._

- npm test del paquete.

## Done When

_Name the observable condition that makes the task complete._

6 tests de la maquina en node sin navegador; integration verify empaqueta solo components y lib.
