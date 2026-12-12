---
sldb:
  by: agent
  at: '2026-12-12T21:48:54Z'
  authority: generated
  via: create_document
id: task-partition-lanes-toma-el-carril-de-la-caja-que-contiene-al-nodo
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

# partition-lanes toma el carril de la caja que contiene al nodo

## Rationale

_Explain why this task exists or the business driver behind it._

Nota 20261209-170254 (carriles desde zonas): un diagrama de componentes de un lazo con cajas boundary (contains) por lugar sale enredado con layout graph; con partition-lanes, una columna por lugar, queda ordenado, pero hoy obliga a convertir la spec a activity porque un nodo de componente no puede tener partition. Origen: nota de una sesión de MEPU del 2026-12-09. Pruebas con un store sintético, nunca con specs de mepu.

## Goal

_Describe the concrete result this task must produce._

Que una notación con layout partition-lanes pueda declarar que el carril sale de la caja contenedora (layout.by: parent), y una spec de componentes con zonas se dibuje en carriles sin convertir nada.

## Scope

_State what is in scope and what is out of scope._

Dentro: notation-swimlanes.mjs y la lectura de layout.by en la notación; prueba con una spec component sintética con dos boundary y un ciclo. Fuera: elegir carriles automáticamente según bestLayout (queda para después).

## Implementation Path

_Outline the expected implementation route or affected surface._

Ver cómo partition-lanes obtiene hoy la partición de cada nodo y cómo llega contains en la vista resuelta. Si la notación de sldb no admite layout.by, nota a sldb.

## Validation

_List the checks required before this task can close._

- node --test de la prueba nueva

## Done When

_Name the observable condition that makes the task complete._

La spec sintética sale con una columna por boundary y cada miembro en la suya.
