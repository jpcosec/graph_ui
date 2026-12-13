---
sldb:
  by: agent
  at: '2026-12-13T03:29:47Z'
  authority: generated
  via: create_document
id: task-el-workspace-marca-y-edita-codigo-y-texto-seleccionando-sobre-lo-que-se-ve-con-la-marca-en-el-nodo-d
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

# el workspace marca y edita código y texto seleccionando sobre lo que se ve, con la marca en el nodo del AST

## Rationale

_Explain why this task exists or the business driver behind it._

Decisión de JP del 2026-12-13 (docs/decisiones/2026-11-codigo-en-el-workspace.md): el workspace marca y edita código y texto con una interfaz como la de marcado y sldb/surface; la selección se traduce al nodo del AST y la marca vive ahí. ESPERA a sldb: la operación que resuelve una selección al nodo del AST y ancla sobre él (nota al inbox de sldb 0dc7e17fe). No empezar antes de que exista.

## Goal

_Describe the concrete result this task must produce._

En /workspace, seleccionar un tramo del código o del texto de un documento, marcarlo con su afirmación (el anclaje queda sobre el nodo del AST que lo contiene) y editar ese fragmento, con el anclaje regrabado después.

## Scope

_State what is in scope and what is out of scope._

Dentro: la vista del código o texto en el workspace con selección (como el lector de surface: cita y líneas), el formulario de la marca, la edición del fragmento y las llamadas a la operación de sldb; pruebas e2e con un repo sintético (código Python y un Markdown). Fuera: resolver la selección al AST o calcular huellas (es de sldb); un formato propio de anclaje.

## Implementation Path

_Outline the expected implementation route or affected surface._

Leer sldb/surface/src/core/anchors.ts (selección y su cita) y la interfaz de marcado (UIs/marcado). Usar la operación pública de sldb que resuelva la nota 0dc7e17fe. El inspector de anclajes (0971b51) y la vista Changes (deb7588) muestran el resultado.

## Validation

_List the checks required before this task can close._

- pytest de la e2e nueva

## Done When

_Name the observable condition that makes the task complete._

En un repo sintético, seleccionar el cuerpo de una función y un párrafo de un Markdown deja dos anclajes sobre sus nodos del AST, visibles intact en el inspector; editar la función los muestra changed y regrabar los deja intact.
