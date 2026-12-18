---
sldb:
  by: agent
  at: '2026-12-18T05:33:38Z'
  authority: generated
  via: create_document
id: task-el-modo-remoto-de-mindmap-arranca-sin-sldb-instalado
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

# El modo remoto de mindmap arranca sin sldb instalado

## Rationale

_Explain why this task exists or the business driver behind it._

test_workspace_remote_make_server_subprocess falla: en modo remote, make_server importa workspace_routes → workspace_changes_routes → sldb_adapter → sldb.api, y con sldb ausente da No module named sldb.api (imports de 956d933 y aa91842).

## Goal

_Describe the concrete result this task must produce._

make_server en modo remote no importa sldb: las rutas que lo necesitan lo cargan solo en modo local.

## Scope

_State what is in scope and what is out of scope._

frontends/mindmap/serve.py, workspace_routes.py, workspace_changes_routes.py.

## Implementation Path

_Outline the expected implementation route or affected surface._



## Validation

_List the checks required before this task can close._

- python3 -m pytest tests/test_mindmap_workspace.py -k remote_make_server_subprocess -q en verde

## Done When

_Name the observable condition that makes the task complete._

El test del subproceso remoto pasa con sys.modules['sldb']=None.
