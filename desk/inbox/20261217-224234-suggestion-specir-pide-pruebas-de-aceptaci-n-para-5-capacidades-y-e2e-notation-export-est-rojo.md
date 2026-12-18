---
sldb:
  by: agent
  at: '2026-12-18T01:42:49Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: specir
# e.g., target_repo
target_project: graph_ui
# ISO 8601 timestamp
created_at: '2026-12-17T22:42:34'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# specIR pide pruebas de aceptación para 5 capacidades, y e2e_notation_export está rojo

_Describe the incoming message with enough evidence to triage._

specIR tiene 6 capacidades del dominio que se cumplen en graph_ui y no citan ninguna prueba de aceptación. Por eso la regla rule-specir-capability-has-an-acceptance-test da error en deskops doctor de specIR. Tarea: task-las-capacidades-1-a-6-de-specir-citan-la-prueba-que-las-acredita.

Pido una prueba e2e por capacidad, que haga lo que dice el título:
1. "Ver cualquiera de los 8 tipos de diagrama del store, con su notación"
2. "Navegar el catálogo por categoría": hoy e2e_mindmap_notation.py la recorre con la categoría vacía.
3. "Abrir un nodo y ver su documento, sus átomos y sus referencias"
4. "Anotar un diagrama o un nodo, guardado en el store"
5. "Editar desde el diagrama": hoy e2e_mindmap_doc_edit.py edita desde un diálogo, no desde el diagrama.

Para la capacidad 6, "Incrustar un diagrama como SVG o HTML estático", la prueba ya existe: tests/e2e_notation_export.py. Pero hoy está roja en f32e388:
test_html_opens_as_file_without_server_at_the_same_relative_positions espera 30 s a que se vea `.notation-canvas .react-flow__node .glyph`, y el primer glifo que encuentra es una partición contenedora (activity.lanes-notes-merge#partition:0) que no es visible. Tal vez el selector debería saltarse los contenedores.

Cuando cada prueba exista y esté en verde, specIR la cita con una materialización graph_ui:<ruta> y una relación accepted_by.
