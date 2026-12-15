---
sldb:
  by: agent
  at: '2026-12-15T20:35:02Z'
  authority: generated
  via: create_document
id: task-la-ui-de-deskops-en-astryx-muestra-tarea-drawer-inbox-fases-y-revision-con-datos-reales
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

# la ui de deskops en astryx muestra tarea drawer inbox fases y revision con datos reales

## Rationale

_Explain why this task exists or the business driver behind it._

JP aprobó (2026-12-15, vía la sesión cerrar-legacy-deskops: 'dale nomas') una UI de deskops en Astryx que filtre tareas por tags y por responsable owner:<nombre>; graph_ui dibuja, deskops declara (AGENTS.md). La maqueta aprobada está en la rama ember/desk-astryx-mock (frontends/desk/app). Reemplaza el frontend vanilla de frontends/desk sobre el mismo serve.py; las escrituras siguen siendo operaciones de deskops.

## Goal

_Describe the concrete result this task must produce._

Las demás pantallas de la maqueta leen /api/view/* reales; la de Tarea dibuja task.receipts de deskops view task (id, kind... según el contrato) y gates; las escrituras usan los POST que serve.py ya delega a deskops (advance, ack, promote).

## Scope

_State what is in scope and what is out of scope._

frontends/desk/app/src y tests.

## Implementation Path

_Outline the expected implementation route or affected surface._

Una pantalla por componente; tipos desde src/api.ts.

## Validation

_List the checks required before this task can close._

- npm test, typecheck, build y pytest de serve.

## Done When

_Name the observable condition that makes the task complete._

Cada pantalla con datos de un desk sintético; receipts visibles en Tarea; avanzar y ack funcionan contra serve.py real.
