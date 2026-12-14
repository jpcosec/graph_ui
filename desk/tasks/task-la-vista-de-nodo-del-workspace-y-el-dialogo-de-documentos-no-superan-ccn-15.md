---
sldb:
  by: agent
  at: '2026-12-14T03:31:10Z'
  authority: generated
  via: create_document
id: task-la-vista-de-nodo-del-workspace-y-el-dialogo-de-documentos-no-superan-ccn-15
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

# la vista de nodo del workspace y el diálogo de documentos no superan CCN 15

## Rationale

_Explain why this task exists or the business driver behind it._

lizard -C 15 marca 11 funciones: views/workspace/node/workspace-view.js (6), reader.mjs (2) y views/documents/map/document-dialog.js (3). Es lo último de CCN 15 en graph_ui; el resto del JS va en int/js y el Python en int/py.

## Goal

_Describe the concrete result this task must produce._

lizard -C 15 vacío en esos tres archivos sin cambiar comportamiento.

## Scope

_State what is in scope and what is out of scope._

Dentro: esos tres archivos. Fuera: el resto de frontends.

## Implementation Path

_Outline the expected implementation route or affected surface._

Partir con helpers, tablas y subcomponentes cuidando las variables que quedan fuera de alcance; Node y e2e del workspace y del diálogo en rama y base.

## Validation

_List the checks required before this task can close._

- pytest tests/e2e_mindmap_workspace.py tests/e2e_mindmap_document_dialog.py

## Done When

_Name the observable condition that makes the task complete._

lizard -C 15 vacío ahí; Node y e2e del workspace y del diálogo iguales a la base.
