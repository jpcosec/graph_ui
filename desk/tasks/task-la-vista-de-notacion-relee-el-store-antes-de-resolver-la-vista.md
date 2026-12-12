---
sldb:
  by: agent
  at: '2026-12-12T21:48:53Z'
  authority: generated
  via: create_document
id: task-la-vista-de-notacion-relee-el-store-antes-de-resolver-la-vista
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

# la vista de notación relee el store antes de resolver la vista

## Rationale

_Explain why this task exists or the business driver behind it._

Nota 20261209-170253 (Specs no ve lo sincronizado): con graph-ui corriendo, un sldb notations sync que cambia la notación o las specs no aparece en /api/notation/view hasta reiniciar el proceso; el guardado relee el store (refresh_for_concurrent_sessions) pero notation_view no. Origen: nota de una sesión de MEPU del 2026-12-09. Pruebas con un store sintético, nunca con specs de mepu.

## Goal

_Describe the concrete result this task must produce._

Que /api/notation/view devuelva lo que hay en el store ahora, sin reiniciar.

## Scope

_State what is in scope and what is out of scope._

Dentro: la ruta notation_view (y la lista de specs) llama al mismo refresco que persistence.save antes de resolver; prueba con un store sintético: resolver, sincronizar otra notación por sldb.api, resolver de nuevo. Fuera: un botón de recarga si el refresco basta.

## Implementation Path

_Outline the expected implementation route or affected surface._

Buscar refresh_for_concurrent_sessions y notation_view en frontends/mindmap.

## Validation

_List the checks required before this task can close._

- pytest de la prueba nueva

## Done When

_Name the observable condition that makes the task complete._

La segunda resolución trae la notación nueva sin reiniciar el servidor.
