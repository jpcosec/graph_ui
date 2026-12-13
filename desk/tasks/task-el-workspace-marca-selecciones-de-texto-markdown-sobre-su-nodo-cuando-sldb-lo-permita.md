---
sldb:
  by: agent
  at: '2026-12-13T04:16:02Z'
  authority: generated
  via: create_document
id: task-el-workspace-marca-selecciones-de-texto-markdown-sobre-su-nodo-cuando-sldb-lo-permita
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

# el workspace marca selecciones de texto (Markdown) sobre su nodo cuando sldb lo permita

## Rationale

_Explain why this task exists or the business driver behind it._

La marca sobre el AST entró para código (3078184); para texto, sldb resuelve la selección a su sección pero todavía no la ancla (422 seleccion_no_anclable). Pedido a sldb (nota 'record_anchor_from_selection ancla también una selección de texto'). ESPERA a sldb.

## Goal

_Describe the concrete result this task must produce._

Que marcar un párrafo de Markdown en el workspace deje un anclaje sobre su nodo, visible en el inspector con su estado.

## Scope

_State what is in scope and what is out of scope._

Dentro: quitar el 422 de /mark para texto cuando sldb lo ancle, y la e2e. Fuera: un formato propio.

## Implementation Path

_Outline the expected implementation route or affected surface._

Esperar la operación de sldb; ajustar /mark en workspace_routes.py.

## Validation

_List the checks required before this task can close._

- pytest tests/test_mindmap_workspace_mark.py

## Done When

_Name the observable condition that makes the task complete._

Marcar un párrafo de un Markdown sintético deja un anclaje intact; editarlo lo muestra changed y regrabar lo deja intact.
