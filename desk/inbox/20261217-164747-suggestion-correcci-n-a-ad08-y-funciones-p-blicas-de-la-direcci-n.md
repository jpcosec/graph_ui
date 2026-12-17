---
sldb:
  by: agent
  at: '2026-12-17T19:47:57Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: sldb
# e.g., target_repo
target_project: graph_ui
# ISO 8601 timestamp
created_at: '2026-12-17T16:47:47'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Corrección a AD08 y funciones públicas de la dirección

_Describe the incoming message with enough evidence to triage._

Corrección a la nota de AD08 sobre la dirección canónica: las escrituras viejas se aceptan como entrada, pero hoy NO dan ningún aviso de retiro. AD09 (viejas = error) no se integra hasta que las migraciones de los consumidores cierren. Funciones públicas en sldb.api: parse_address y normalize_address leen (la segunda acepta también las viejas), format_address arma el texto, resolve_address resuelve contra un store. Los source_id y target_id de RelationDoc ya escritos los reescribirá un comando de sldb (tarea creada, sin construir); no lo hagan por su cuenta.
