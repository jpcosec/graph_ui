---
sldb:
  by: agent
  at: '2026-12-15T20:34:57Z'
  authority: generated
  via: create_document
id: task-la-ui-de-deskops-en-astryx-sirve-el-board-con-filtros-por-tags-owner-y-host-desde-serve-py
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

# la ui de deskops en astryx sirve el board con filtros por tags owner y host desde serve py

## Rationale

_Explain why this task exists or the business driver behind it._

JP aprobó (2026-12-15, vía la sesión cerrar-legacy-deskops: 'dale nomas') una UI de deskops en Astryx que filtre tareas por tags y por responsable owner:<nombre>; graph_ui dibuja, deskops declara (AGENTS.md). La maqueta aprobada está en la rama ember/desk-astryx-mock (frontends/desk/app). Reemplaza el frontend vanilla de frontends/desk sobre el mismo serve.py; las escrituras siguen siendo operaciones de deskops.

## Goal

_Describe the concrete result this task must produce._

frontends/desk/app (vite + Astryx, desde la maqueta) se construye y serve.py la sirve en / en lugar del shell vanilla; el Board lee /api/view/board real y filtra por tags, owner: y host: (campos de la tarjeta desde deskops a47a70870).

## Scope

_State what is in scope and what is out of scope._

frontends/desk/app, frontends/desk/serve.py (servir dist), tests.

## Implementation Path

_Outline the expected implementation route or affected surface._

Partir de ember/desk-astryx-mock; integration check de Astryx como en frontends/graph-editor; serve.py sirve app/dist si existe.

## Validation

_List the checks required before this task can close._

- pytest de serve, npm test/typecheck/build de la app.

## Done When

_Name the observable condition that makes the task complete._

serve.py levanta y / da la app; el Board muestra tareas reales de un desk sintético y el filtro owner:x deja solo las de ese responsable (test e2e o de componente); typecheck y build verdes.
