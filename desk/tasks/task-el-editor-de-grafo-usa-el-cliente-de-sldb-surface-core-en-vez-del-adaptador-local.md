---
sldb:
  by: agent
  at: '2026-12-15T13:40:19Z'
  authority: generated
  via: create_document
id: task-el-editor-de-grafo-usa-el-cliente-de-sldb-surface-core-en-vez-del-adaptador-local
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

# el editor de grafo usa el cliente de sldb surface-core en vez del adaptador local

## Rationale

_Explain why this task exists or the business driver behind it._

La pila Polylith de sldb (aprobada por JP, 2026-12-15) trae surface-core, serve /changes (propose/apply/undo con veredicto común) y facts htm.

## Goal

_Describe the concrete result this task must produce._

GraphEditorClient se cumple con el cliente de @sldb/surface-core (documents, notationView, evaluateView); el adaptador local sobre /api/* queda solo para mindmap si aún hace falta.

## Scope

_State what is in scope and what is out of scope._

frontends/graph-editor/lib/client.ts, package.json, demo.

## Implementation Path

_Outline the expected implementation route or affected surface._

Dependencia a surface-core desde sldb (file: o git), tipos EvaluatedView.

## Validation

_List the checks required before this task can close._

- npm test, typecheck, build y node --test del área.

## Done When

_Name the observable condition that makes the task complete._

tsc e integration check --strict en verde; test de cliente contra un sldb serve real de fixture; demo dibuja con el cliente de sldb.
