---
sldb:
  by: agent
  at: '2026-12-14T09:28:55Z'
  authority: generated
  via: create_document
id: task-graph-ui-adopta-las-reglas-b-c4-pie-ret-y-sim-de-ruff-y-queda-sin-avisos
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

# graph_ui adopta las reglas B, C4, PIE, RET y SIM de ruff y queda sin avisos

## Rationale

_Explain why this task exists or the business driver behind it._

ruff con B, C4, PIE, RET y SIM da 68 avisos en frontends y tests (B904 raise sin from 15, RET503/502 retornos implícitos 21, C408 17, SIM105 6, B905 4, B007 3). No están activadas, así que pueden entrar bugs de esas clases sin aviso.

## Goal

_Describe the concrete result this task must produce._

Reglas activadas en pyproject y frontends/tests sin avisos, sin cambiar respuestas.

## Scope

_State what is in scope and what is out of scope._

Dentro: pyproject.toml, frontends y tests. Fuera: vendor, node_modules. PERF queda fuera por legibilidad (igual que marcado).

## Implementation Path

_Outline the expected implementation route or affected surface._

raise ... from exc; return None explícito; dict() literales; contextlib.suppress; zip strict según el caso.

## Validation

_List the checks required before this task can close._

- pytest tests --ignore-glob=tests/e2e_*

## Done When

_Name the observable condition that makes the task complete._

ruff check frontends tests limpio con las reglas; Node y suite Python iguales a la base.
