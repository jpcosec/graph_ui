---
sldb:
  by: agent
  at: '2026-12-15T22:06:51Z'
  authority: generated
  via: create_document
id: task-los-imports-de-sldb-pasan-a-la-raiz-de-sldb-api-sin-submodulos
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

# los imports de sldb pasan a la raiz de sldb api sin submodulos

## Rationale

_Explain why this task exists or the business driver behind it._

sldb (p2, 2026-12-15) quiere retirar los alias de rutas viejas de submódulos de sldb.api (components/sldb/api/legacy_paths.py); la puerta es la raíz: from sldb.api import X.

## Goal

_Describe the concrete result this task must produce._

Ningún import de sldb.api.<submódulo>[.<módulo>]: todo desde from sldb.api import X; los nombres que falten en la raíz se piden a sldb.

## Scope

_State what is in scope and what is out of scope._

src, frontends y tests del repo.

## Implementation Path

_Outline the expected implementation route or affected surface._

git grep de sldb\.api\.[a-z_]+ y cambiar por la raíz; probar cada nombre con python -c contra sldb main.

## Validation

_List the checks required before this task can close._

- git grep y la suite completa.

## Done When

_Name the observable condition that makes the task complete._

git grep -nE 'sldb\.api\.[a-z_]+' en código y tests vacío (salvo texto en docs); suite completa verde contra sldb main.
