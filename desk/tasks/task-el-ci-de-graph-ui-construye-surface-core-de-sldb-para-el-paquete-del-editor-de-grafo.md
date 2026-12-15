---
sldb:
  by: agent
  at: '2026-12-15T15:45:17Z'
  authority: generated
  via: create_document
id: task-el-ci-de-graph-ui-construye-surface-core-de-sldb-para-el-paquete-del-editor-de-grafo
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

# el CI de graph_ui construye surface-core de sldb para el paquete del editor de grafo

## Rationale

_Explain why this task exists or the business driver behind it._

El editor de grafo depende de @sldb/surface-core por file: al checkout hermano de sldb (cbbd1fc) y necesita npm run build:core en sldb/surface; el CI de graph_ui no clona sldb al lado ni construye el paquete, así que npm test del editor no corre en CI.

## Goal

_Describe the concrete result this task must produce._

Un job de CI que clona sldb al lado, construye surface-core y corre npm ci, typecheck, test y build de frontends/graph-editor.

## Scope

_State what is in scope and what is out of scope._

.github/workflows/ci.yml y tests/test_ci_workflow.py.

## Implementation Path

_Outline the expected implementation route or affected surface._

Igual que el job que ya clona deskops al lado; cache de npm.

## Validation

_List the checks required before this task can close._

- pytest tests/test_ci_workflow.py y la secuencia del job a mano.

## Done When

_Name the observable condition that makes the task complete._

El job existe, tests/test_ci_workflow.py lo fija, y la secuencia de comandos del job corre en verde a mano sobre robocop2.
