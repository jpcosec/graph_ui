---
sldb:
  by: agent
  at: '2026-12-15T13:40:24Z'
  authority: generated
  via: create_document
id: task-la-maquina-de-guardado-del-editor-de-grafo-habla-con-sldb-serve-por-changes-propose-apply-undo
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

# la maquina de guardado del editor de grafo habla con sldb serve por changes propose apply undo

## Rationale

_Explain why this task exists or the business driver behind it._

La pila Polylith de sldb (aprobada por JP, 2026-12-15) trae surface-core, serve /changes (propose/apply/undo con veredicto común) y facts htm.

## Goal

_Describe the concrete result this task must produce._

Un ChangesPort sobre el cliente de surface-core (POST /changes/propose|apply|undo) con el veredicto {status, reason, version}.

## Scope

_State what is in scope and what is out of scope._

frontends/graph-editor/lib (saveFlow, puerto).

## Implementation Path

_Outline the expected implementation route or affected surface._

Adaptador fino entre la máquina y el cliente; CORS por --cors-origin en la demo.

## Validation

_List the checks required before this task can close._

- npm test con sldb serve levantado.

## Done When

_Name the observable condition that makes the task complete._

Test de integración contra sldb serve real en un store sintético: aceptado, rechazado con motivo, conflicto y deshacer.
