---
sldb:
  by: agent
  at: '2026-12-12T21:48:53Z'
  authority: generated
  via: create_document
id: task-la-vista-specs-abre-la-spec-que-nombra-la-direccion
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

# la vista Specs abre la spec que nombra la dirección

## Rationale

_Explain why this task exists or the business driver behind it._

Nota 20261209-170253 (abrir una spec por su dirección): con /specs/notation?spec=<id> se abre la spec seleccionada, no la pedida; no se puede enlazar un diagrama en una nota ni exportarlo en lote. Origen: nota de una sesión de MEPU del 2026-12-09. Pruebas con un store sintético, nunca con specs de mepu.

## Goal

_Describe the concrete result this task must produce._

Que /specs/notation?spec=<id> (y la ruta equivalente) abra esa spec, como las demás vistas toman su ruta.

## Scope

_State what is in scope and what is out of scope._

Dentro: views/specs/notation (lectura del parámetro al montar y al cambiar la dirección), prueba node o e2e con dos specs sintéticas. Fuera: cambios en sldb.

## Implementation Path

_Outline the expected implementation route or affected surface._

Ver cómo las otras vistas leen su ruta en shell/registry.js y router.

## Validation

_List the checks required before this task can close._

- node --test de la prueba nueva

## Done When

_Name the observable condition that makes the task complete._

Dos direcciones con dos specs distintas abren cada una la suya; cambiar la selección actualiza la dirección.
