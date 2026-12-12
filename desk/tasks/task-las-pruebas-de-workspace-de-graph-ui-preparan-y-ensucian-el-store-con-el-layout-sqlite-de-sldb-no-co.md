---
sldb:
  by: agent
  at: '2026-12-12T10:13:15Z'
  authority: generated
  via: create_document
id: task-las-pruebas-de-workspace-de-graph-ui-preparan-y-ensucian-el-store-con-el-layout-sqlite-de-sldb-no-co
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

# Las pruebas de workspace de graph_ui preparan y ensucian el store con el layout sqlite de sldb, no con archivos YAML que ya no rigen

## Rationale

_Explain why this task exists or the business driver behind it._

Al integrar bed1d4a, ember encontró que test_mindmap_workspace_explorer, test_mindmap_workspace_reader y test_mindmap_workspace fallan por sus helpers: _unprepare escribe el índice semántico viejo y espera que store_is_prepared dé False (test_mindmap_workspace_explorer.py:774-777, ídem en persistence/projection_views/endpoints), make_stale borra un shard YAML de aristas que ya no rige (test_mindmap_workspace_reader.py:481-488) y test_an_unimportable_model edita core/store_index.yaml. Desde sldb 17e729e5c el índice vive en core/index.sqlite.

## Goal

_Describe the concrete result this task must produce._

Que esas pruebas vuelvan a pasar con sldb y deskops de main, dejando el store sin preparar o desactualizado por operaciones de sldb.api.

## Scope

_State what is in scope and what is out of scope._

Dentro: los helpers de prueba (_unprepare, make_stale, la edición de store_index.yaml) y las pruebas que los usan. Fuera: código de frontends salvo que una prueba destape un error real (se informa); cambios en sldb (si falta una operación, nota a su inbox).

## Implementation Path

_Outline the expected implementation route or affected surface._

Para cada helper, buscar en sldb.api la operación que deja un store sin índice o con el índice viejo (borrar core/index.sqlite solo si sldb no ofrece otra puerta y decirlo). Correr las tres pruebas y comparar con master.

## Validation

_List the checks required before this task can close._

- ! grep -rn store_index.yaml tests
- TMPDIR=/dev/shm python -m pytest -q tests/test_mindmap_workspace_explorer.py tests/test_mindmap_workspace_reader.py tests/test_mindmap_workspace.py

## Done When

_Name the observable condition that makes the task complete._

test_mindmap_workspace_explorer, test_mindmap_workspace_reader y test_mindmap_workspace pasan con sldb y deskops de main, y ningún helper de prueba nombra core/store_index.yaml.
