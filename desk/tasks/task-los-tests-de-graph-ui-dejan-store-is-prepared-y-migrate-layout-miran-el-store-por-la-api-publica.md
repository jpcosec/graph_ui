---
sldb:
  by: agent
  at: '2026-12-15T00:43:23Z'
  authority: generated
  via: create_document
id: task-los-tests-de-graph-ui-dejan-store-is-prepared-y-migrate-layout-miran-el-store-por-la-api-publica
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

# los tests de graph_ui dejan store_is_prepared y migrate-layout: miran el store por la API publica

## Rationale

_Explain why this task exists or the business driver behind it._

sldb retira stores migrate-layout y sldb.api.store_is_prepared (4b43f8ab1, docs/architecture/primitive-catalog-retiro.md) y los mantiene vivos solo porque los tests de graph_ui los usan (nota 20261214-213557-suggestion-sldb-retira-stores-migrate-layout-y-store-is-prepared-los-tests-de-graph-ui-los-usan).

## Goal

_Describe the concrete result this task must produce._

Ningun test ni codigo de graph_ui importa store_is_prepared ni llama stores migrate-layout; lo que esos tests comprueban (un store sin preparar no se prepara por leer; abrirlo lo prepara) se expresa con la API publica.

## Scope

_State what is in scope and what is out of scope._

tests/test_mindmap_persistence.py, test_mindmap_workspace_explorer.py, test_mindmap_adapter.py, test_mindmap_endpoints.py, test_projection_views.py; nada de sldb.

## Implementation Path

_Outline the expected implementation route or affected surface._

Reemplazar store_is_prepared por lo que la API publica distingue: read_store sobre un store sin preparar lanza SLDBStoreError NOT_PREPARED (o el endpoint responde 503 store_no_preparado); open_store lo prepara. Store viejo: stores build en vez de migrate-layout.

## Validation

_List the checks required before this task can close._

- grep vacio; pytest de los cinco archivos en la rama y en una base aparte.

## Done When

_Name the observable condition that makes the task complete._

grep -rn 'store_is_prepared\|migrate-layout\|migrate_layout' tests frontends no da nada y los cinco archivos pasan.
