---
sldb:
  by: agent
  at: '2026-12-18T04:34:40Z'
  authority: generated
  via: create_document
id: task-migrar-el-codigo-y-los-tests-de-graph-ui-al-paquete-nuevo-de-deskops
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

# Migrar el código y los tests de graph_ui al paquete nuevo de deskops

## Rationale

_Explain why this task exists or the business driver behind it._

deskops borró deskops.core y deskops.ops (6f23b622f). frontends/desk/serve.py, frontends/mindmap/deskops_routes.py y 7 módulos de tests los importan: 18 errores de colección en la suite de graph_ui.

## Goal

_Describe the concrete result this task must produce._

graph_ui usa solo la API nueva de deskops: deskops.operations.vistas.view para board y task, deskops.documents para leer documentos y desk/lifecycle para el ciclo de vida.

## Scope

_State what is in scope and what is out of scope._

frontends/desk/serve.py, frontends/mindmap/deskops_routes.py, tests/desk_receipts.py, tests/e2e_mindmap_*.py, frontends/mindmap/README.md. El store ya está migrado.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python3 -m pytest tests -q sin errores de colección por deskops.core/deskops.ops
- git grep deskops.core y deskops.ops vacío en frontends/ y tests/

## Done When

_Name the observable condition that makes the task complete._

La suite Python de graph_ui colecciona y pasa sin imports de deskops.core ni deskops.ops.
