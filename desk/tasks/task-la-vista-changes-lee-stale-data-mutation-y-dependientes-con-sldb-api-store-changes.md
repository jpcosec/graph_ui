---
sldb:
  by: agent
  at: '2026-12-12T23:46:59Z'
  authority: generated
  via: create_document
id: task-la-vista-changes-lee-stale-data-mutation-y-dependientes-con-sldb-api-store-changes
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

# la vista Changes lee stale, data_mutation y dependientes con sldb.api.store_changes

## Rationale

_Explain why this task exists or the business driver behind it._

sldb a4c4dbbfd agregó sldb.api.store_changes(store), de solo lectura: devuelve stale y data_mutation juntos sin refrescar ni absorber la edición, y las aristas entrantes de cada documento stale. La vista Changes (deb7588) llama hoy a check_store antes de abrir el store para que la primera apertura no absorba la edición, y muestra dependents vacío para un stale con shard borrado.

## Goal

_Describe the concrete result this task must produce._

Que /api/workspace/changes use store_changes para stale, data_mutation y dependientes de los stale, sin depender del orden de llamadas.

## Scope

_State what is in scope and what is out of scope._

Dentro: workspace_routes.py (endpoint changes), tests/test_mindmap_changes.py (agregar el caso del stale con shard borrado que ahora debe traer dependientes). Fuera: los anclajes (siguen con sldb.api.anchors).

## Implementation Path

_Outline the expected implementation route or affected surface._

Leer sldb tests/api/test_api_edges.py para la forma de store_changes.

## Validation

_List the checks required before this task can close._

- pytest tests/test_mindmap_changes.py

## Done When

_Name the observable condition that makes the task complete._

La vista Changes ya no llama check_store antes de abrir el store y la tarjeta de un stale con shard borrado lista sus dependientes.
