---
sldb:
  by: agent
  at: '2026-12-13T13:38:07Z'
  authority: generated
  via: create_document
id: task-las-funciones-de-graph-ui-con-complejidad-ciclomatica-mayor-a-25-se-parten-sin-cambiar-su-comportami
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

# las funciones de graph_ui con complejidad ciclomática mayor a 25 se parten sin cambiar su comportamiento

## Rationale

_Explain why this task exists or the business driver behind it._

lizard -C 25 -w frontends/mindmap (sin vendor) marca 28 funciones: WorkspaceView (CCN 295), swimlaneLayout (106), buildScene (48), do_POST (47), NotationCanvas (46), _edit_relation_doc_relation (40), bestLayout (39), drawNode (39), plan_source (37), workspace_changes y workspace_source (36), entre otras. Medido con la herramienta (instrucción del usuario).

## Goal

_Describe the concrete result this task must produce._

Que lizard -C 25 -w frontends/mindmap -x '*/vendor/*' no marque ninguna función, sin cambiar comportamiento.

## Scope

_State what is in scope and what is out of scope._

Dentro: partir por fases, por caso o con tabla de despacho. Fuera: cambiar rutas, salidas o la interfaz visible. Va en tres partes: Python (serve, workspace_routes, compiler, contract, persistence), layout de notación (notation*.mjs) y vistas JS (workspace-view, map-view, dialogs, deskops-view).

## Implementation Path

_Outline the expected implementation route or affected surface._

lizard para la lista; las pruebas Python y Node del área como red; e2e de playwright para las vistas.

## Validation

_List the checks required before this task can close._

- lizard -C 25 -w frontends/mindmap -x '*/vendor/*'

## Done When

_Name the observable condition that makes the task complete._

lizard sale vacío y las pruebas Python, Node y e2e pasan igual que en la base.
