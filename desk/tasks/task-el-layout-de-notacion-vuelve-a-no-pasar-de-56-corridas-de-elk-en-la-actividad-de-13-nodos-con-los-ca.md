---
sldb:
  by: agent
  at: '2026-12-13T08:03:59Z'
  authority: generated
  via: create_document
id: task-el-layout-de-notacion-vuelve-a-no-pasar-de-56-corridas-de-elk-en-la-actividad-de-13-nodos-con-los-ca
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

# el layout de notación vuelve a no pasar de 56 corridas de ELK en la actividad de 13 nodos con los candidatos ordered

## Rationale

_Explain why this task exists or the business driver behind it._

tests/mindmap-notation-layout.test.mjs 'G-D' falla en master: 61 corridas contra el tope de 56. Lo subieron los candidatos ordered (sin wrapping primero) que entraron por los rodeos de ftcourier (fbe07e7, 94d4a2c).

## Goal

_Describe the concrete result this task must produce._

Volver a ≤56 corridas sin perder lo que arreglaron fbe07e7 y 94d4a2c (cadena en una columna, sin rodeos).

## Scope

_State what is in scope and what is out of scope._

Dentro: bestLayout/candidatos en el layout de notación y sus pruebas. Fuera: subir el tope sin justificar con medida.

## Implementation Path

_Outline the expected implementation route or affected surface._

Medir qué candidatos corren de más (p. ej. ordered duplica sentidos o el rescate); cortar en el primer candidato limpio.

## Validation

_List the checks required before this task can close._

- node --test tests/mindmap-notation-layout.test.mjs

## Done When

_Name the observable condition that makes the task complete._

G-D pasa con ≤56 corridas y las pruebas de rodeos de fbe07e7/94d4a2c siguen verdes.
