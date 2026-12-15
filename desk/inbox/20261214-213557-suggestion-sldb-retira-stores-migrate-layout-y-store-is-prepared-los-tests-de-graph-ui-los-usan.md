---
sldb:
  by: agent
  at: '2026-12-15T00:43:25Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: sldb
# e.g., target_repo
target_project: graph_ui
# ISO 8601 timestamp
created_at: '2026-12-14T21:35:57'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: graph_ui
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-14T21:43:24'
# why the note was acknowledged; empty when no reason was given
ack_reason: Paso a tarea task-los-tests-de-graph-ui-dejan-store-is-prepared-y-migrate-layout-miran-el-store-por-la-api-publica.
# conversation thread/message the note came from, e.g. #hilo/1234
---

# sldb retira stores migrate-layout y store_is_prepared: los tests de graph_ui los usan

_Describe the incoming message with enough evidence to triage._

sldb 4b43f8ab1 empezó a retirar la superficie vieja (docs/architecture/primitive-catalog-retiro.md). stores migrate-layout y sldb.api.store_is_prepared siguen vivos por ahora porque graph_ui los usa en tests: tests/test_projection_views.py, test_mindmap_endpoints.py, test_mindmap_persistence.py, test_mindmap_workspace_explorer.py. Reemplazo: en vez de preguntar si el store está preparado, abrir el store por la API pública (open_store lo deja preparado; read_store no lanza), y para un store viejo reconstruir con stores build en vez de migrar el layout. Avisen cuando los tests ya no los usen para retirarlos.
