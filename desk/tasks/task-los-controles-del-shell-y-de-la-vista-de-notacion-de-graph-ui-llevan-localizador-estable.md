---
sldb:
  by: agent
  at: '2026-12-15T07:00:19Z'
  authority: generated
  via: create_document
id: task-los-controles-del-shell-y-de-la-vista-de-notacion-de-graph-ui-llevan-localizador-estable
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

# los controles del shell y de la vista de notacion de graph_ui llevan localizador estable

## Rationale

_Explain why this task exists or the business driver behind it._

specir ux coverage sobre graph_ui (e8-119, 2026-12-15): 133 controles, solo 15 con localizador y 2 cubiertos por e2e (1.5%). Sin data-testid ni rol con nombre, ninguna prueba e2e puede apuntarles. Se empieza por el nucleo: el shell y la vista de notacion (el editor de grafo).

## Goal

_Describe the concrete result this task must produce._

Cada control interactivo del shell (frontends/mindmap/shell) y de la vista de notacion (views/specs/notation) tiene data-testid estable o rol con nombre accesible; specir ux extract los reporta con localizador.

## Scope

_State what is in scope and what is out of scope._

frontends/mindmap/shell y frontends/mindmap/views/specs/notation; otras vistas fuera.

## Implementation Path

_Outline the expected implementation route or affected surface._

Correr specir ux extract y listar los controles sin localizador de esas dos zonas; agregar data-testid con nombres kebab-case por accion; sin cambiar comportamiento ni estilos.

## Validation

_List the checks required before this task can close._

- node --test y los e2e existentes de esas vistas pasan igual que en la base.

## Done When

_Name the observable condition that makes the task complete._

specir ux extract no reporta controles sin localizador en esas dos zonas; un test lo comprueba sobre el repo.
