---
sldb:
  by: agent
  at: '2026-12-15T01:43:44Z'
  authority: generated
  via: create_document
id: task-graph-ui-traduce-store-no-encontrado-y-no-preparado-de-sldb-a-503-en-una-sola-funcion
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

# graph_ui traduce store no encontrado y no preparado de sldb a 503 en una sola funcion

## Rationale

_Explain why this task exists or the business driver behind it._

Un SLDBStoreError 'store not found' de read_store cae hoy en 500, y 'store not prepared' se compara por texto en cinco modulos (drawer: task-graph-ui-traduce-store-not-found-de-read-store-a-503-hoy-cae-en-500).

## Goal

_Describe the concrete result this task must produce._

Una funcion de graph_ui traduce SLDBStoreError de store no encontrado o no preparado a WorkspaceError 503 con su codigo (store_no_encontrado, store_no_preparado); los cinco modulos la usan.

## Scope

_State what is in scope and what is out of scope._

frontends/mindmap/persistence.py, workspace_explorer.py, workspace_marks.py, views_routes.py, workspace_core.py, sldb_adapter.py y sus tests; nada de sldb.

## Implementation Path

_Outline the expected implementation route or affected surface._

Helper en sldb_adapter.py (o workspace_core) que reconoce los dos casos; si sldb.api exporta subclases o constantes (nota enviada a sldb) usarlas, si no comparar contra el prefijo una sola vez ahi. Reemplazar los cinco if 'store not prepared' in str(exc).

## Validation

_List the checks required before this task can close._

- pytest de los tests de rutas tocados en la rama y en una base aparte.

## Done When

_Name the observable condition that makes the task complete._

grep -rn "'store not prepared' in" frontends da solo el helper; un test pide una ruta con un store inexistente y recibe 503 store_no_encontrado.
