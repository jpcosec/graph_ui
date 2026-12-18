---
sldb:
  by: agent
  at: '2026-12-18T06:32:58Z'
  authority: generated
  via: save_document_payload
id: task-graph-ui-descubre-las-operaciones-de-sldb-serve-desde-su-hydra-apidocumentation
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references:
- sldb:task-sldb-serve-documenta-todas-sus-rutas-en-api-doc-y-el-cliente-de-surface-core-las-descubre-ahi
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
closeout_evidence:
- tests
- commit
---

# graph_ui descubre las operaciones de sldb serve desde su hydra:ApiDocumentation

## Rationale

_Explain why this task exists or the business driver behind it._

Decisión de JP 2026-12-17: Hydra es el estándar para describir las APIs. sldb serve ya publica su ApiDocumentation (bases/sldb/cli/serve/hydra_doc.py); graph_ui tiene sus rutas a sldb fijas.

## Goal

_Describe the concrete result this task must produce._

El cliente de graph_ui hacia sldb serve lee qué operaciones existen, qué reciben y qué devuelven de la ApiDocumentation en vez de rutas fijas.

## Scope

_State what is in scope and what is out of scope._

Clientes de sldb serve en graph_ui (frontends/mindmap). Sin rutas fijas nuevas.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- un test real que lee la hydra:ApiDocumentation de sldb serve y usa una operación descubierta

## Done When

_Name the observable condition that makes the task complete._

Las llamadas de graph_ui a sldb serve salen de la ApiDocumentation y un test real lo prueba.
