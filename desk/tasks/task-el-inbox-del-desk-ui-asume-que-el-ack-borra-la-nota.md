---
sldb:
  by: agent
  at: '2026-12-16T17:27:55Z'
  authority: generated
  via: create_document
id: task-el-inbox-del-desk-ui-asume-que-el-ack-borra-la-nota
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on: []
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# el inbox del desk ui asume que el ack borra la nota

## Rationale

_Explain why this task exists or the business driver behind it._

deskops de3a9f4be (JP 2026-12-16: cerrado no es estado del desk): message ack borra la nota. tests/test_desk_ui_routes.py da KeyError 'acknowledged' en 3 tests (también en master) y la UI todavía filtra y muestra notas reconocidas.

## Goal

_Describe the concrete result this task must produce._

La ruta de ack del desk UI y la pantalla Inbox tratan el ack como borrado: la respuesta del ack no espera la nota con acknowledged, la lista ya no ofrece el filtro Reconocidas ni el aviso Ya reconocida, y canAck/canPromote no dependen de acknowledged.

## Scope

_State what is in scope and what is out of scope._

frontends/desk (rutas Python del inbox y app/src: api.ts, actions.ts, screens/Inbox.tsx) y sus tests.

## Implementation Path

_Outline the expected implementation route or affected surface._

Leer la salida actual de deskops message ack (deskops main de3a9f4be); ajustar la ruta y el modelo de nota; quitar acknowledged de la UI; actualizar tests/test_desk_ui_routes.py y app/tests/actions.test.ts.

## Validation

_List the checks required before this task can close._

- pytest tests/test_desk_ui_routes.py y npm test en frontends/desk/app.

## Done When

_Name the observable condition that makes the task complete._

tests/test_desk_ui_routes.py y los vitest del app del desk pasan; git grep acknowledged en frontends/desk sin usos de estado.
