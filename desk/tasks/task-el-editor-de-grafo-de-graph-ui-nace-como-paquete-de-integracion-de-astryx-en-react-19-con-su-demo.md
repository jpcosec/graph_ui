---
sldb:
  by: agent
  at: '2026-12-15T08:02:59Z'
  authority: generated
  via: create_document
id: task-el-editor-de-grafo-de-graph-ui-nace-como-paquete-de-integracion-de-astryx-en-react-19-con-su-demo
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

# el editor de grafo de graph_ui nace como paquete de integracion de Astryx en React 19 con su demo

## Rationale

_Explain why this task exists or the business driver behind it._

Diseño G-A (e8-122, 2026-12-15) sobre el contrato de editores de sldb (docs/architecture/surface-is-an-editor-contract.md) y la prueba surface/dev/astryx-probe; reemplaza G-A1..G-A4 del plan fierros-hacia-afuera, escritas para React 18 sin build.

## Goal

_Describe the concrete result this task must produce._

Paquete frontends/graph-editor (package.json, astryx.integration.mjs, vite, tsconfig) con GraphEditor esqueleto, .doc.mjs y una demo con Theme.

## Scope

_State what is in scope and what is out of scope._

frontends/graph-editor/ nuevo; nada de mindmap.

## Implementation Path

_Outline the expected implementation route or affected surface._

Seguir la prueba de sldb surface/dev/astryx-probe (versiones, integration check/verify).

## Validation

_List the checks required before this task can close._

- Correr los dos comandos y npm run build.

## Done When

_Name the observable condition that makes the task complete._

integration check --strict e integration verify en verde; la demo levanta.
