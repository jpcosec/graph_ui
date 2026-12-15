---
sldb:
  by: agent
  at: '2026-12-15T21:33:22Z'
  authority: generated
  via: create_document
id: task-la-ui-astryx-de-deskops-recupera-lo-que-tenia-el-shell-vanilla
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

# la ui astryx de deskops recupera lo que tenia el shell vanilla

## Rationale

_Explain why this task exists or the business driver behind it._

Al borrar el shell vanilla de frontends/desk (e8-139, rama ember/desk-drop-vanilla) quedaron fuera, documentadas en frontends/desk/README.md: selector de desks, enlaces a Workbench e Inspect, inspector del Board, confirmaciones antes de escribir, filtro Reconocidas del inbox, herencia, átomos y referencias en Tarea, y refresco manual.

## Goal

_Describe the concrete result this task must produce._

La app Astryx tiene esas capacidades, cada una con su prueba.

## Scope

_State what is in scope and what is out of scope._

frontends/desk/app/src y tests.

## Implementation Path

_Outline the expected implementation route or affected surface._

Una por una sobre los datos que ya entrega serve.py; lo que falte en deskops view se pide a deskops por nota.

## Validation

_List the checks required before this task can close._

- npm test, typecheck, build y pytest de tests/test_desk_ui_routes.py.

## Done When

_Name the observable condition that makes the task complete._

Cada capacidad de la lista funciona en la app con su test; la sección de brechas del README queda vacía.
