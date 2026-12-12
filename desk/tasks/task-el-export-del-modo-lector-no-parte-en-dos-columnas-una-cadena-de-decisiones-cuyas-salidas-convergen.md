---
sldb:
  by: agent
  at: '2026-12-12T19:24:40Z'
  authority: generated
  via: create_document
id: task-el-export-del-modo-lector-no-parte-en-dos-columnas-una-cadena-de-decisiones-cuyas-salidas-convergen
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

# el export del modo lector no parte en dos columnas una cadena de decisiones cuyas salidas convergen todas en un único fin

## Rationale

_Explain why this task exists or the business driver behind it._

ftcourier#121 (graph_ui fbe07e7): mejoró, pero el layout parte la cadena en dos columnas y quedan 3 aristas que rodean el diagrama por afuera: la que continúa la cadena desde la segunda decisión, la lateral de esa misma decisión y la de un paso lateral hacia el fin. Las fixtures de c3bc2e5 y fbe07e7 no tenían la forma real: todas las salidas (laterales y finales) convergen en UN solo nodo fin.

## Goal

_Describe the concrete result this task must produce._

Que una cadena de decisiones con salidas laterales que convergen todas en un único fin se dibuje en una sola columna (o fila) principal, sin aristas que rodeen el diagrama.

## Scope

_State what is in scope and what is out of scope._

Dentro: notation-layout.mjs y las opciones de elk del export y la vista, una fixture sintética con la topología exacta de abajo, prueba. Fuera: specIR, sldb, archivos de ftcourier.

## Implementation Path

_Outline the expected implementation route or affected surface._

Topología (anonimizada, misma forma que el caso real): start(kind start) -> d1(decision, branches: sí->l1, no->d2); l1 -> fin; d2(decision, sí->l2, no->d3); l2 -> fin; d3(decision, sí->l3, no->d4); l3 -> fin; d4(decision, branches a->v1, b->v2, c->v3); v1,v2,v3 -> fin; fin(kind end); data.start=start, data.end=fin; las ramas sí van listadas primero. Medir: la cadena start,d1,d2,d3,d4,fin en orden monótono sobre el eje del flujo y en una sola columna (desvío lateral acotado); ninguna arista excede el perímetro de sus extremos + 120 px. Probar qué decide ELK: layering de los nodos que van al fin (l1..l3 en capas tempranas y fin al final hace aristas largas: considerar nodePlacement, layering por longest path vs network simplex, separar el fin, o rutear por los laterales).

## Validation

_List the checks required before this task can close._

- node --test tests/mindmap-notation-layout.test.mjs tests/mindmap-notation-svg.test.mjs

## Done When

_Name the observable condition that makes the task complete._

En la fixture la cadena queda en una sola columna y ninguna arista excede la medida; las pruebas de export existentes siguen en verde.
