---
sldb:
  by: agent
  at: '2026-12-12T18:31:11Z'
  authority: generated
  via: create_document
id: task-el-export-del-modo-lector-no-da-rodeos-largos-en-aristas-de-vuelta-de-una-actividad-con-decisiones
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

# el export del modo lector no da rodeos largos en aristas de vuelta de una actividad con decisiones

## Rationale

_Explain why this task exists or the business driver behind it._

ftcourier (2026-12-12) publica los .reader.html de specir (notation-export.mjs de graph_ui). En un spec de actividad con varias decisiones, algunas aristas dan un rodeo largo: la rama [no] de una decisión que vuelve a un paso anterior sube por arriba de todo el diagrama. Cosmético, sin apuro.

## Goal

_Describe the concrete result this task must produce._

Que en el export del modo lector una arista de vuelta (hacia un paso anterior) de una actividad con decisiones vaya por el camino corto, sin rodear todo el diagrama.

## Scope

_State what is in scope and what is out of scope._

Dentro: las opciones de layout de elk del export de la vista de notación (frontends/mindmap/views/specs/notation/, notation-export.mjs y lo que comparta con la vista), una fixture sintética de actividad con dos o tres decisiones y una rama de vuelta, prueba. Fuera: cambiar sldb o specIR; usar los archivos de ftcourier.

## Implementation Path

_Outline the expected implementation route or affected surface._

Reproducir con una actividad sintética. Mirar las opciones de elk (layered: feedback edges, edgeRouting ORTHOGONAL/POLYLINE/SPLINES, considerModelOrder, crossingMinimization). Medir con el bbox de cada arista del SVG: el largo de la arista de vuelta contra el alto/ancho del diagrama.

## Validation

_List the checks required before this task can close._

- node --test de la prueba nueva del export

## Done When

_Name the observable condition that makes the task complete._

En la fixture, ninguna arista mide más que el perímetro del menor rectángulo que contiene sus dos extremos más un margen declarado; el resto de las pruebas de export siguen en verde.
