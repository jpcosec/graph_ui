---
sldb:
  by: agent
  at: '2026-12-12T21:48:55Z'
  authority: generated
  via: create_document
id: task-las-vistas-drawer-e-inbox-de-graph-ui-siguen-mostrando-el-desk-despues-de-que-deskops-las-sirve-desd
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

# las vistas drawer e inbox de graph_ui siguen mostrando el desk después de que deskops las sirve desde sus ViewDoc

## Rationale

_Explain why this task exists or the business driver behind it._

Nota de deskops 20261210-204330: view drawer y view inbox salen ahora de las ViewDocs drawer e inbox (deskops 1903853ff, sldb 1015f0500), con el mismo contrato JSON. Piden verificarlo en navegador.

## Goal

_Describe the concrete result this task must produce._

Una prueba e2e que abra las vistas drawer e inbox de graph_ui sobre un desk sintético con candidatos y notas y compruebe que aparecen.

## Scope

_State what is in scope and what is out of scope._

Dentro: prueba e2e (Playwright) con un desk sintético creado por deskops init y deskops message send; arreglo en graph_ui si algo falta. Fuera: el desk real de deskops.

## Implementation Path

_Outline the expected implementation route or affected surface._

Ver las e2e existentes y cómo graph_ui llama a deskops view drawer/inbox.

## Validation

_List the checks required before this task can close._

- pytest de la e2e nueva

## Done When

_Name the observable condition that makes the task complete._

La e2e ve en drawer el candidato y en inbox la nota abierta.
