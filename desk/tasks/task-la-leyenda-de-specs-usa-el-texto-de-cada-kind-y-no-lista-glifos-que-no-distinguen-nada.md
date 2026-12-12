---
sldb:
  by: agent
  at: '2026-12-12T21:48:53Z'
  authority: generated
  via: create_document
id: task-la-leyenda-de-specs-usa-el-texto-de-cada-kind-y-no-lista-glifos-que-no-distinguen-nada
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

# la leyenda de Specs usa el texto de cada kind y no lista glifos que no distinguen nada

## Rationale

_Explain why this task exists or the business driver behind it._

Nota 20261209-170254 (leyenda legible): la leyenda lista cada kind por su nombre técnico y además el glifo genérico de la notación aunque todos los nodos lo usen. Origen: nota de una sesión de MEPU del 2026-12-09. Pruebas con un store sintético, nunca con specs de mepu.

## Goal

_Describe the concrete result this task must produce._

Que cada kind de style.kinds pueda traer label y la leyenda lo use, y que un glifo que usan todos los nodos no aparezca.

## Scope

_State what is in scope and what is out of scope._

Dentro: la leyenda de views/specs/notation; prueba con una spec sintética con style.kinds.<k>.label y un glifo común a todos. Fuera: si sldb rechaza label en style.kinds, nota a su inbox en vez de saltarse el modelo.

## Implementation Path

_Outline the expected implementation route or affected surface._

Ver de dónde sale hoy la leyenda (notation.mjs) y qué trae la vista resuelta de style.kinds.

## Validation

_List the checks required before this task can close._

- node --test de la prueba nueva

## Done When

_Name the observable condition that makes the task complete._

La leyenda muestra el label de cada kind y no muestra el glifo común.
