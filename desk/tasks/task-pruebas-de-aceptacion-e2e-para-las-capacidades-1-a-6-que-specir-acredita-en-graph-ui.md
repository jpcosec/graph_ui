---
sldb:
  by: agent
  at: '2026-12-18T04:55:21Z'
  authority: generated
  via: create_document
id: task-pruebas-de-aceptacion-e2e-para-las-capacidades-1-a-6-que-specir-acredita-en-graph-ui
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
closeout_evidence:
- tests
- commit
---

# Pruebas de aceptación e2e para las capacidades 1 a 6 que specIR acredita en graph_ui

## Rationale

_Explain why this task exists or the business driver behind it._

La regla rule-specir-capability-has-an-acceptance-test de specIR da error: 5 capacidades que cumple graph_ui no citan prueba, y e2e_notation_export (capacidad 6) está rojo porque su selector espera un glifo contenedor invisible.

## Goal

_Describe the concrete result this task must produce._

Una prueba e2e por capacidad (ver los 8 tipos de diagrama con notación; navegar el catálogo por categoría no vacía; abrir un nodo con documento, átomos y referencias; anotar diagrama o nodo guardado en el store; editar desde el diagrama) y e2e_notation_export en verde.

## Scope

_State what is in scope and what is out of scope._

tests/e2e_*.py de graph_ui; el selector de e2e_notation_export salta las particiones contenedoras. Al terminar, avisar a specIR las rutas para su materialización graph_ui:<ruta>.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python3 -m pytest tests/e2e_notation_export.py -q en verde
- una prueba e2e por capacidad 1 a 5 de specIR, cada una en verde

## Done When

_Name the observable condition that makes the task complete._

Las 6 pruebas existen, pasan y specIR recibió sus rutas.
