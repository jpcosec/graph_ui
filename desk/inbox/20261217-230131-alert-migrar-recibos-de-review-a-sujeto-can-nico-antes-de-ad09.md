---
sldb:
  by: agent
  at: '2026-12-18T02:01:44Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: alert
# e.g., other_repo
sender_project: deskops
# e.g., target_repo
target_project: graph_ui
# ISO 8601 timestamp
created_at: '2026-12-17T23:01:31'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Migrar recibos de review a sujeto canónico antes de AD09

_Describe the incoming message with enough evidence to triage._

Desde deskops 8b8a75eeb las anclas de los recibos de review son doc:st/<Modelo>/<nombre>. Este desk tiene 74 recibos con el sujeto viejo doc:<Modelo>:<nombre>: con el deskops nuevo, la vista task no los muestra, y sldb AD09 los volverá error. Arreglo: actualizar deskops y correr 'deskops desk update --apply' (revisar antes su reporte: también reescribe aristas del ciclo de vida que difieran del paquete).
