---
sldb:
  by: agent
  at: '2026-12-13T21:06:49Z'
  authority: generated
  via: create_document
id: task-la-suite-python-completa-de-graph-ui-pasa-entera-en-master-sin-contaminacion-entre-pruebas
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
task_type: task.debug
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# la suite Python completa de graph_ui pasa entera en master sin contaminación entre pruebas

## Rationale

_Explain why this task exists or the business driver behind it._

En robocop2 (sldb/deskops/specir de main) la suite completa sin e2e da 254 passed, 6 failed, 14 errors. test_mindmap_deskops.py (7), test_desk_ui_routes.py (14) y test_mindmap_changes.py (2) pasan enteros corridos solos: alguna prueba anterior deja estado (store, residente de sldb, servidor, variable de entorno o cwd) que rompe a las siguientes. Los 3 errores de test_review_workbench.py piden npm ci en apps/review-workbench.

## Goal

_Describe the concrete result this task must produce._

Encontrar la prueba que contamina y arreglar la causa; la suite completa da 0 fallos y 0 errores (con npm ci hecho).

## Scope

_State what is in scope and what is out of scope._

Dentro: bisección por archivos, arreglo en la prueba o fixture que deja estado. Fuera: saltear pruebas o forzar orden; si la causa es de sldb o deskops, nota en vez de reimplementar.

## Implementation Path

_Outline the expected implementation route or affected surface._

pytest --collect-only para el orden; bisecar mitades + test_mindmap_deskops.py; anotar cada corrida.

## Validation

_List the checks required before this task can close._

- pytest -q --ignore-glob='tests/e2e_*'

## Done When

_Name the observable condition that makes the task complete._

Suite completa: 0 failed, 0 errors.
