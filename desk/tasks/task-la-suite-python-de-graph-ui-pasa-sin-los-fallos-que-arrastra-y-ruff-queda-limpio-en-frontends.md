---
sldb:
  by: agent
  at: '2026-12-13T12:32:05Z'
  authority: generated
  via: create_document
id: task-la-suite-python-de-graph-ui-pasa-sin-los-fallos-que-arrastra-y-ruff-queda-limpio-en-frontends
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

# la suite Python de graph_ui pasa sin los fallos que arrastra y ruff queda limpio en frontends

## Rationale

_Explain why this task exists or the business driver behind it._

Las integraciones recientes de graph_ui se validaron con subconjuntos; la suite Python completa no se corrió desde el split de deskops y el layout sqlite, y quedaban fallos conocidos (p. ej. en test_desk_ui_routes). ruff check frontends da 6 avisos (4 F401, 2 E741).

## Goal

_Describe the concrete result this task must produce._

Que la suite Python completa de graph_ui pase (o que cada fallo restante tenga causa escrita y nota o tarea), y ruff limpio en frontends.

## Scope

_State what is in scope and what is out of scope._

Dentro: arreglar pruebas desactualizadas y bugs reales que salgan; ruff. Fuera: reimplementar sldb o deskops (si falta algo, redactar la nota).

## Implementation Path

_Outline the expected implementation route or affected surface._

Correr la suite completa una vez con -rfE, agrupar fallos por causa, arreglar de a uno con pruebas del área.

## Validation

_List the checks required before this task can close._

- pytest -q

## Done When

_Name the observable condition that makes the task complete._

pytest -q en graph_ui pasa sin fallos o con cada fallo restante explicado con su nota; ruff check frontends limpio.
