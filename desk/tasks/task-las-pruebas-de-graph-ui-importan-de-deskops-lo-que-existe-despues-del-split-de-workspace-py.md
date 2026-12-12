---
sldb:
  by: agent
  at: '2026-12-12T08:22:11Z'
  authority: generated
  via: create_document
id: task-las-pruebas-de-graph-ui-importan-de-deskops-lo-que-existe-despues-del-split-de-workspace-py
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

# Las pruebas de graph_ui importan de deskops lo que existe después del split de workspace.py

## Rationale

_Explain why this task exists or the business driver behind it._

deskops 710076c74 partió workspace.py por responsabilidad: deskops.workspace ya no existe y seed_desk vive en deskops.desk_seed. Seis pruebas de graph_ui (test_desk_ui_routes, test_mindmap_deskops, test_mindmap_workspace_explorer, test_mindmap_workspace_reader, test_parallel_workspace_serve, e2e_mindmap_deskops) fallan al importar con el deskops actual; ember tuvo que usar un deskops viejo para validar fce622f.

## Goal

_Describe the concrete result this task must produce._

Que las pruebas de graph_ui corran contra el deskops actual de main.

## Scope

_State what is in scope and what is out of scope._

Dentro: los imports de deskops en tests/ y en código de graph_ui fuera de runs/. Fuera: runs/subagents (actas históricas) y cambios en deskops; si a deskops le falta una función pública, nota a su inbox.

## Implementation Path

_Outline the expected implementation route or affected surface._

Reemplazar deskops.workspace por el módulo actual (deskops.desk_seed u otro público) en cada import; revisar que bootstrap, lifecycle, operations y los demás imports de deskops sigan existiendo; correr las seis pruebas.

## Validation

_List the checks required before this task can close._

- ! grep -rn 'deskops.workspace' tests frontends
- TMPDIR=/dev/shm python -m pytest -q tests/test_desk_ui_routes.py tests/test_mindmap_deskops.py

## Done When

_Name the observable condition that makes the task complete._

grep 'deskops.workspace' tests frontends src devuelve vacío y las seis pruebas importan y pasan con el deskops de main.
