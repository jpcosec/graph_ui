---
sldb:
  by: agent
  at: '2026-12-16T16:50:39Z'
  authority: generated
  via: create_document
id: task-los-ids-de-nodo-de-sldb-se-arman-y-cortan-con-los-helpers-de-sldb-api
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

# los ids de nodo de sldb se arman y cortan con los helpers de sldb api

## Rationale

_Explain why this task exists or the business driver behind it._

sldb AD04 (aprobado por JP, 2026-12-16): los ids de nodo pasan de sldb://kind/... a direcciones canónicas (st/M/n, s:st/M/n, st/M/n#p, st/M, st/M/@f, se/t, file:p, anchor:s). sldb:// se sigue aceptando como entrada, pero el código que arma o corta ids con el prefijo a mano se rompe con las salidas nuevas.

## Goal

_Describe the concrete result this task must produce._

Ningún 'sldb://' armado o cortado a mano fuera de tests: doc_node_id(export_id) para armar, kind(id) y bare(id) para leer, desde sldb.api.

## Scope

_State what is in scope and what is out of scope._

src/ y frontends/ (Python y JS que reciban ids del servidor).

## Implementation Path

_Outline the expected implementation route or affected surface._

git grep sldb:// fuera de tests/docs; reemplazar por los helpers; los tests con ids literales se ajustan cuando entre AD04.

## Validation

_List the checks required before this task can close._

- git grep y las pruebas de los archivos tocados.

## Done When

_Name the observable condition that makes the task complete._

git grep -n 'sldb://' en código fuera de tests vacío (salvo docstrings que citen la forma vieja como entrada aceptada); pruebas tocadas igual que la base.
