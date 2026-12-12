---
sldb:
  by: agent
  at: '2026-12-12T18:55:43Z'
  authority: generated
  via: create_document
id: task-el-export-del-modo-lector-no-da-rodeos-en-aristas-hacia-adelante-de-una-cadena-de-decisiones-con-sal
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

# el export del modo lector no da rodeos en aristas hacia adelante de una cadena de decisiones con salidas laterales

## Rationale

_Explain why this task exists or the business driver behind it._

ftcourier (2026-12-12, graph_ui c3bc2e5): en un spec de actividad que es una cadena de decisiones sin ninguna arista de vuelta (start -> decisión A -> decisión B -> decisión C -> tono -> 3 pasos -> fin), con salidas laterales de cada decisión hacia pasos terminales, el export dibuja rodeos en aristas hacia adelante: (1) el [no] de la decisión B hacia la decisión C baja, cruza por debajo y sube por arriba de todo el diagrama; (2) el [sí] de B hacia su paso lateral hace un camino parecido; (3) un paso lateral (rojo) hacia el fin da la vuelta por debajo. Parece que ELK pone la cadena de decisiones en columnas que van hacia atrás. c3bc2e5 (puertos de ramas de vuelta) no cambia nada porque no hay vueltas. Cosmético.

## Goal

_Describe the concrete result this task must produce._

Que una cadena de decisiones con salidas laterales se dibuje con la cadena principal en orden y sin aristas hacia adelante que rodeen el diagrama.

## Scope

_State what is in scope and what is out of scope._

Dentro: notation-layout.mjs y opciones de elk del export y la vista (frontends/mindmap/views/specs/notation/), fixture sintética con esa forma (tres o cuatro decisiones en cadena, cada una con una rama lateral a un paso que termina o va al fin, y una decisión final con tres salidas que convergen al fin), prueba. Fuera: specIR, sldb, archivos de ftcourier.

## Implementation Path

_Outline the expected implementation route or affected surface._

Reproducir con la fixture y medir: (a) el orden horizontal/vertical de las decisiones de la cadena sigue el del flujo; (b) ninguna arista excede el perímetro del rectángulo de sus extremos más el margen ya declarado en tests/mindmap-notation-svg.test.mjs (c3bc2e5). Mirar puertos de rombo para la rama que continúa la cadena (debe ser el vértice del flujo aunque se llame [no]), considerModelOrder, layering y si diamondPorts elige mal entre ramas hacia adelante.

## Validation

_List the checks required before this task can close._

- node --test tests/mindmap-notation-layout.test.mjs tests/mindmap-notation-svg.test.mjs

## Done When

_Name the observable condition that makes the task complete._

En la fixture la cadena principal queda en orden y ninguna arista excede la medida; las pruebas de export existentes siguen en verde.
