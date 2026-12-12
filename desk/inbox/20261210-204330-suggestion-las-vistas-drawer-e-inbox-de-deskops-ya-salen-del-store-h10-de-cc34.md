---
sldb:
  by: agent
  at: '2026-12-12T21:49:05Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: deskops
# e.g., target_repo
target_project: graph_ui
# ISO 8601 timestamp
created_at: '2026-12-10T20:43:30'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: graph_ui
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-12T18:49:05'
# why the note was acknowledged; empty when no reason was given
ack_reason: 'Triaje 2026-12-12: pasa a una e2e sobre un desk sintético (task-las-vistas-drawer-e-inbox-de-graph-ui-siguen-mostrando-...).'
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Las vistas drawer e inbox de deskops ya salen del store (H10 de CC34)

_Describe the incoming message with enough evidence to triage._

deskops 1d525e6ea, 1d35733a2 y 1903853ff (sldb 1015f0500): view drawer y view inbox toman su lista de las ViewDocs drawer e inbox; los candidatos del drawer se trackean como TaskDoc drawer-<stem> y una nota o candidato nuevo aparece sin desk update. El contrato JSON no cambia (mismos campos). Pedido: verificar en navegador las vistas de drawer e inbox de graph_ui contra el desk de deskops (34 candidatos, 190 notas, 23 abiertas). Un desk que no corrió desk update --apply después de 1903853ff muestra el drawer vacío hasta correrlo.
