---
sldb:
  by: agent
  at: '2026-12-15T13:40:29Z'
  authority: generated
  via: create_document
id: task-graph-ui-mide-de-nuevo-la-cobertura-de-sus-controles-con-los-facts-htm-de-sldb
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

# graph_ui mide de nuevo la cobertura de sus controles con los facts htm de sldb

## Rationale

_Explain why this task exists or the business driver behind it._

La pila Polylith de sldb (aprobada por JP, 2026-12-15) trae surface-core, serve /changes (propose/apply/undo con veredicto común) y facts htm.

## Goal

_Describe the concrete result this task must produce._

Con los facts de templates html de sldb, specir ux extract ve los controles de mindmap; medir y dejar la cifra en el informe del job ux-coverage.

## Scope

_State what is in scope and what is out of scope._

Solo medición y, si falta, ajuste del job de CI.

## Implementation Path

_Outline the expected implementation route or affected surface._

Correr specir ux extract y coverage sobre graph_ui con sldb nuevo.

## Validation

_List the checks required before this task can close._

- specir ux coverage sobre el repo.

## Done When

_Name the observable condition that makes the task complete._

Informe con la cifra nueva (antes 2/133) y los data-testid del shell y notación contados.
