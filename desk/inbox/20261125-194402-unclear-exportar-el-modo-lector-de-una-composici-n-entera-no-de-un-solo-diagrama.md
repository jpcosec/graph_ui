---
sldb:
  by: agent
  at: '2026-12-12T21:49:05Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: IR
# e.g., target_repo
target_project: graph_ui
# ISO 8601 timestamp
created_at: '2026-11-25T19:44:02'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: graph_ui
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-12T18:49:05'
# why the note was acknowledged; empty when no reason was given
ack_reason: 'Triaje 2026-12-12: exportar una composición entera es del compositor
  de surface (sldb/surface), no del editor de grafo; specIR ya tiene la composición
  del catálogo como documento del store esperando a sldb. El export de un solo diagrama
  existe (reader-html, fc2a337).'
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Exportar el modo lector de una composición entera, no de un solo diagrama

_Describe the incoming message with enough evidence to triage._

Pedido de specIR (plan IR/desk/drawer/plans/specir-plugin-de-sldb/). Las tareas G-B1 y G-B2 exportan el modo lector de un diagrama como SVG y como HTML autocontenido. specIR entrega hoy además una página estática con todo el catálogo: índice por categoría, cada diagrama y sus anotaciones, que se abre sin servidor (src/specir/visual/catalog/, 1.054 líneas). Para borrarla hace falta lo mismo desde el editor: exportar a un HTML autocontenido un conjunto de diagramas con su índice, navegable sin servidor. Si eso corresponde al compositor de surface y no al editor de grafo, basta con responder eso y el pedido se mueve. Se da por cumplido cuando un catálogo de varios SpecDoc y ViewDoc sale como un solo HTML que se abre con file:// y permite pasar de un diagrama a otro. De esto depende el nodo R4 del plan.
