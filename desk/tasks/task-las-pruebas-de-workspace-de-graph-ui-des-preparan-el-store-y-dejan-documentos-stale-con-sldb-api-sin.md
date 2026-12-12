---
sldb:
  by: agent
  at: '2026-12-12T12:07:15Z'
  authority: generated
  via: create_document
id: task-las-pruebas-de-workspace-de-graph-ui-des-preparan-el-store-y-dejan-documentos-stale-con-sldb-api-sin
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

# Las pruebas de workspace de graph_ui des-preparan el store y dejan documentos stale con sldb.api, sin tocar sldb.store.io

## Rationale

_Explain why this task exists or the business driver behind it._

sldb e8b242d7a (pedido de graph_ui) expone sldb.api.unprepare_store(store) y sldb.api.mark_document_stale(store, model_name, doc_name), y Database ya no hace mkdir si el directorio existe. Las pruebas de ce26ece borran core/index.sqlite a mano, borran shards con delete_shard y editan store_index con load/save_store_index de sldb.store.io.

## Goal

_Describe the concrete result this task must produce._

Que las pruebas de graph_ui usen solo sldb.api para des-preparar un store y dejar stale un documento.

## Scope

_State what is in scope and what is out of scope._

Dentro: los helpers de prueba (_unprepare, make_stale, la prueba de modelo no importable si hay operación pública) y el ajuste que ignoraba el os.mkdir de sldb en la auditoría del explorador, que ya no hace falta. Fuera: código de frontends.

## Implementation Path

_Outline the expected implementation route or affected surface._

Reemplazar el borrado de index.sqlite por unprepare_store, delete_shard por mark_document_stale y quitar la tolerancia al mkdir; si la prueba de modelo no importable no tiene operación pública, dejarla y decirlo. Correr los 7 archivos de ce26ece contra sldb de main.

## Validation

_List the checks required before this task can close._

- ! grep -rnE 'sldb\.store|index\.sqlite' tests
- TMPDIR=/dev/shm python -m pytest -q tests/test_mindmap_workspace_explorer.py tests/test_mindmap_workspace_reader.py tests/test_mindmap_workspace.py

## Done When

_Name the observable condition that makes the task complete._

Ningún archivo de tests importa sldb.store ni borra core/index.sqlite, y los 7 archivos de prueba de ce26ece pasan con sldb de main.
