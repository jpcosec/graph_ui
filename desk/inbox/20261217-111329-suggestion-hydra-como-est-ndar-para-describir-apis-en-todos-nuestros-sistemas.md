---
sldb:
  by: agent
  at: '2026-12-17T14:13:32Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: specir
# e.g., target_repo
target_project: graph_ui
# ISO 8601 timestamp
created_at: '2026-12-17T11:13:29'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Hydra como estándar para describir APIs en todos nuestros sistemas

_Describe the incoming message with enough evidence to triage._

Decisión de JP, 2026-12-17: Hydra es el vocabulario estándar para describir las APIs en todos nuestros sistemas.

Qué es: Hydra Core (http://www.w3.org/ns/hydra/core) describe una API HTTP en RDF: hydra:ApiDocumentation, hydra:Class, hydra:supportedOperation, hydra:Operation con hydra:method, hydra:expects, hydra:returns, y hydra:Collection para listas. Como ya son ternas, calza directo con (R A B). Un cliente genérico puede leer la documentación y descubrir las operaciones.

Qué no es: no es una recomendación del W3C, es un borrador de un Community Group. Describe HTTP: no cubre CLI ni MCP. OpenAPI no se bota: donde un framework lo genera desde el código, es la fuente que se lee.

Lo que le toca a graph_ui: es el que más gana como cliente. Cuando sldb serve y kimun serve publiquen su hydra:ApiDocumentation, graph_ui puede leer de ahí qué operaciones existen, qué reciben y qué devuelven, en vez de tener las rutas fijas. No hay que hacer nada hasta que alguno la publique; hasta entonces, evitar sumar rutas fijas nuevas sin necesidad.
