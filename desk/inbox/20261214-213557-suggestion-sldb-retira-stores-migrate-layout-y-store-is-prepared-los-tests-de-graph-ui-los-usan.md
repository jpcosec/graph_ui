---
sldb:
  by: agent
  at: '2026-12-15T00:35:57Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: sldb
# e.g., target_repo
target_project: graph_ui
# ISO 8601 timestamp
created_at: '2026-12-14T21:35:57'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# sldb retira stores migrate-layout y store_is_prepared: los tests de graph_ui los usan

_Describe the incoming message with enough evidence to triage._

sldb 4b43f8ab1 empezó a retirar la superficie vieja (docs/architecture/primitive-catalog-retiro.md). stores migrate-layout y sldb.api.store_is_prepared siguen vivos por ahora porque graph_ui los usa en tests: tests/test_projection_views.py, test_mindmap_endpoints.py, test_mindmap_persistence.py, test_mindmap_workspace_explorer.py. Reemplazo: en vez de preguntar si el store está preparado, abrir el store por la API pública (open_store lo deja preparado; read_store no lanza), y para un store viejo reconstruir con stores build en vez de migrar el layout. Avisen cuando los tests ya no los usen para retirarlos.
