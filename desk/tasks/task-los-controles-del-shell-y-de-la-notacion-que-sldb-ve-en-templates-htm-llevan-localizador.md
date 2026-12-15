---
sldb:
  by: agent
  at: '2026-12-15T14:23:22Z'
  authority: generated
  via: create_document
id: task-los-controles-del-shell-y-de-la-notacion-que-sldb-ve-en-templates-htm-llevan-localizador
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

# los controles del shell y de la notacion que sldb ve en templates htm llevan localizador

## Rationale

_Explain why this task exists or the business driver behind it._

Con los facts htm de sldb (Polylith 290b10ea3) specir ux extract ya ve los controles de los templates html de mindmap; tests/test_ux_testids_shell_notation.py::test_ux_extract_sin_controles_sin_localizador_en_shell_y_notacion falla en la suite completa (graph_ui d58f72e, 287 passed, 1 failed): aparecen controles sin data-testid ni rol con nombre.

## Goal

_Describe the concrete result this task must produce._

Cada control que specir ux extract encuentra en frontends/mindmap/shell y views/specs/notation tiene data-testid o aria-label estable.

## Scope

_State what is in scope and what is out of scope._

frontends/mindmap/shell y frontends/mindmap/views/specs/notation (y el lienzo en frontends/graph-editor/lib/notation si es donde vive).

## Implementation Path

_Outline the expected implementation route or affected surface._

Correr la prueba, leer la lista de controles sin localizador que reporta y agregarles data-testid sin cambiar comportamiento.

## Validation

_List the checks required before this task can close._

- pytest de la prueba con sldb main y specir main instalados; node --test del área.

## Done When

_Name the observable condition that makes the task complete._

La prueba pasa contra sldb main; node --test de notación igual que la base.
