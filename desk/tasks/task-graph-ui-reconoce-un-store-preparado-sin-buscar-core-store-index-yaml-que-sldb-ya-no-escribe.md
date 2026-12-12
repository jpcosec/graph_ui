---
sldb:
  by: agent
  at: '2026-12-12T09:25:35Z'
  authority: generated
  via: create_document
id: task-graph-ui-reconoce-un-store-preparado-sin-buscar-core-store-index-yaml-que-sldb-ya-no-escribe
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

# graph_ui reconoce un store preparado sin buscar core/store_index.yaml, que sldb ya no escribe

## Rationale

_Explain why this task exists or the business driver behind it._

Desde sldb 17e729e5c el índice vive en core/index.sqlite y core/store_index.yaml ya no se escribe. graph_ui decide si un store está preparado mirando ese archivo en frontends/mindmap/views_routes.py:32, compiler.py:163 y :291, compilation.py:21 y persistence.py:31. Por eso test_mindmap_workspace_explorer (5), test_mindmap_workspace_reader (1) y test_mindmap_workspace (5) fallan (lo detectó ember al integrar 9b132dc, que ya arregló sldb_adapter mirando store.yaml).

## Goal

_Describe the concrete result this task must produce._

Que graph_ui sepa si un store está preparado por la misma señal en todos lados, de preferencia una de sldb.api, sin depender de un archivo interno de sldb.

## Scope

_State what is in scope and what is out of scope._

Dentro: los cinco puntos de frontends/mindmap nombrados y sldb_adapter._initialized/init_store, con sus pruebas. Fuera: cambios en sldb; si sldb.api no expone una forma de preguntar si un store existe, se usa store.yaml (lo que escribe init_store) y se manda nota a sldb pidiendo la operación.

## Implementation Path

_Outline the expected implementation route or affected surface._

Buscar en sldb.api una operación para saber si una ruta es un store; si existe, usarla en un helper único de graph_ui; si no, centralizar el chequeo de store.yaml en ese helper y mandar nota a sldb. Correr las tres pruebas que hoy fallan.

## Validation

_List the checks required before this task can close._

- ! grep -rn store_index.yaml frontends
- TMPDIR=/dev/shm python -m pytest -q tests/test_mindmap_workspace_explorer.py tests/test_mindmap_workspace_reader.py tests/test_mindmap_workspace.py

## Done When

_Name the observable condition that makes the task complete._

grep store_index.yaml frontends devuelve vacío y test_mindmap_workspace_explorer, test_mindmap_workspace_reader y test_mindmap_workspace pasan con sldb y deskops de main.
