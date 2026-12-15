---
sldb:
  by: agent
  at: '2026-12-15T08:03:03Z'
  authority: generated
  via: create_document
id: task-el-editor-de-grafo-recibe-sus-datos-por-un-cliente-y-la-vista-de-notacion-acepta-datos-por-props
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

# el editor de grafo recibe sus datos por un cliente y la vista de notacion acepta datos por props

## Rationale

_Explain why this task exists or the business driver behind it._

Diseño G-A (e8-122, 2026-12-15) sobre el contrato de editores de sldb (docs/architecture/surface-is-an-editor-contract.md) y la prueba surface/dev/astryx-probe; reemplaza G-A1..G-A4 del plan fierros-hacia-afuera, escritas para React 18 sin build.

## Goal

_Describe the concrete result this task must produce._

lib/client.ts (interfaz de cliente + adaptador desde documents/notationView); NotationCanvas acepta datos por props; mindmap sigue igual.

## Scope

_State what is in scope and what is out of scope._

frontends/graph-editor/lib/client.ts y frontends/mindmap/views/specs/notation/notation-view.js.

## Implementation Path

_Outline the expected implementation route or affected surface._

Seguir la prueba de sldb surface/dev/astryx-probe (versiones, integration check/verify).

## Validation

_List the checks required before this task can close._

- node --test de notacion en rama y base.

## Done When

_Name the observable condition that makes the task complete._

Test node con cliente falso que carga catalogo y una vista de fixture; tests de mindmap sin cambios.
