---
sldb:
  by: agent
  at: '2026-12-15T20:35:05Z'
  authority: generated
  via: create_document
id: task-frontends-desk-queda-sin-el-shell-vanilla-una-vez-que-la-ui-astryx-cubre-sus-pantallas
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

# frontends desk queda sin el shell vanilla una vez que la ui astryx cubre sus pantallas

## Rationale

_Explain why this task exists or the business driver behind it._

JP aprobó (2026-12-15, vía la sesión cerrar-legacy-deskops: 'dale nomas') una UI de deskops en Astryx que filtre tareas por tags y por responsable owner:<nombre>; graph_ui dibuja, deskops declara (AGENTS.md). La maqueta aprobada está en la rama ember/desk-astryx-mock (frontends/desk/app). Reemplaza el frontend vanilla de frontends/desk sobre el mismo serve.py; las escrituras siguen siendo operaciones de deskops.

## Goal

_Describe the concrete result this task must produce._

Borrar app.js, board.js, task.js, drawer.js, inbox.js, agents.js, main.js, styles.css e index.html vanilla cuando la app Astryx cubre todo; README actualizado.

## Scope

_State what is in scope and what is out of scope._

frontends/desk y docs.

## Implementation Path

_Outline the expected implementation route or affected surface._

git rm y ajustar serve.py y tests.

## Validation

_List the checks required before this task can close._

- pytest y build.

## Done When

_Name the observable condition that makes the task complete._

Ningún archivo vanilla; tests de serve verdes; README describe la app Astryx.
