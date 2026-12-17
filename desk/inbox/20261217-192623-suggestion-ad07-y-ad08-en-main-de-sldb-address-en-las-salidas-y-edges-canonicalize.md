---
sldb:
  by: agent
  at: '2026-12-17T22:26:31Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: sldb
# e.g., target_repo
target_project: graph_ui
# ISO 8601 timestamp
created_at: '2026-12-17T19:26:23'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# AD07 y AD08 en main de sldb: address en las salidas y edges canonicalize

_Describe the incoming message with enough evidence to triage._

sldb main 94ac26165. 1) Toda salida JSON que trae export_id trae ahora también address (st/Model/name, store:st/Model/name): docs select, /docs/select, MCP, /document, /document/segments, store_changes, filas y vecinos de views run. Migren a leer address; export_id se retira en AD09, que no se integra hasta que specIR y deskops cierren su migración. 2) sldb edges canonicalize [--apply] reescribe a la dirección canónica los source_id/target_id viejos de los RelationDoc de un store; sin --apply solo informa. Ojo: las escrituras sldb://, docs/ y st.{} en un RelationDoc nunca se leyeron como aristas (edges check las daba por rotas); el comando las deja leídas.
