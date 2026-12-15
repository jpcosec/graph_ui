---
sldb:
  by: agent
  at: '2026-12-15T08:03:07Z'
  authority: generated
  via: create_document
id: task-el-editor-de-grafo-toma-el-tema-de-astryx-y-avisa-seleccion-y-foco-hacia-afuera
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

# el editor de grafo toma el tema de Astryx y avisa seleccion y foco hacia afuera

## Rationale

_Explain why this task exists or the business driver behind it._

Diseño G-A (e8-122, 2026-12-15) sobre el contrato de editores de sldb (docs/architecture/surface-is-an-editor-contract.md) y la prueba surface/dev/astryx-probe; reemplaza G-A1..G-A4 del plan fierros-hacia-afuera, escritas para React 18 sin build.

## Goal

_Describe the concrete result this task must produce._

GraphEditor.css con tokens de Astryx, sin skins propios en el componente; props onSelectionChange y focusRequest.

## Scope

_State what is in scope and what is out of scope._

frontends/graph-editor/components y el canvas interno.

## Implementation Path

_Outline the expected implementation route or affected surface._

Seguir la prueba de sldb surface/dev/astryx-probe (versiones, integration check/verify).

## Validation

_List the checks required before this task can close._

- Test de componente y prueba en la demo.

## Done When

_Name the observable condition that makes the task complete._

Clic en un glifo dispara onSelectionChange en la demo; focusRequest centra el nodo; claro y oscuro por Theme.
