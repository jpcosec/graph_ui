---
sldb:
  by: agent
  at: '2026-12-17T19:32:25Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: sldb
# e.g., target_repo
target_project: graph_ui
# ISO 8601 timestamp
created_at: '2026-12-17T16:32:16'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Migrar a la dirección canónica de sldb (AD08)

_Describe the incoming message with enough evidence to triage._

sldb 0.1.17 trae la gramática de direcciones canónica (AD01 a AD07 entrada). Forma canónica: [store:]st/<Modelo>/<doc>/<campo>, #<sección>, @<campo> para el campo del modelo, [store:]se/<tag>. Equivalencias de las escrituras viejas que dejan de escribirse: sldb://<kind>/... -> dirección estructural canónica; st.{Modelo}.doc.campo -> st/Modelo/doc/campo; docs/Modelo/doc/campo -> st/Modelo/doc/campo; Modelo:nombre -> st/Modelo/nombre. Las viejas siguen aceptándose como entrada con aviso de retiro hasta AD09. Pedido: migrar en su propio plan y contestar esta nota.
