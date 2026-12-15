---
sldb:
  by: agent
  at: '2026-12-15T02:04:09Z'
  authority: generated
  via: create_document
id: task-los-tests-de-captura-rapida-usan-un-store-sintetico-no-el-desk-de-graph-ui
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

# los tests de captura rapida usan un store sintetico, no el desk de graph_ui

## Rationale

_Explain why this task exists or the business driver behind it._

tests/test_mindmap_quick_capture.py lee el .sldb del propio repo (DEV_STORE) y supone CrossroadDoc, que deskops ya no declara: 2 tests fallan en master con KeyError CrossroadDoc. Los tests no usan archivos de trabajo.

## Goal

_Describe the concrete result this task must produce._

Los tests de captura rapida arman su store en tmp_path (deskops como paquete de sldb: sldb.api.install_package('deskops') o el fixture que ya usen otros tests de graph_ui) y comprueban la misma regla: un modelo con validadores mas alla del titulo no se ofrece, AtomDoc si y con prefijo atom-.

## Scope

_State what is in scope and what is out of scope._

tests/test_mindmap_quick_capture.py y, si hace falta, un modelo sintetico de prueba; frontends sin cambios salvo que el test revele un error real.

## Implementation Path

_Outline the expected implementation route or affected surface._

Reemplazar DEV_STORE por un fixture sintetico; el caso 'no se ofrece' usa un modelo de deskops vigente con patron o campo obligatorio no vacio, o un modelo sintetico registrado en el store de prueba.

## Validation

_List the checks required before this task can close._

- pytest tests/test_mindmap_quick_capture.py en la rama y en una base aparte.

## Done When

_Name the observable condition that makes the task complete._

test_mindmap_quick_capture.py pasa entero sin skip y sin leer .sldb del repo; grep DEV_STORE vacio.
