---
sldb:
  by: agent
  at: '2026-12-12T21:48:54Z'
  authority: generated
  via: create_document
id: task-la-vista-de-notacion-abre-un-nodo-y-navega-a-sus-refs-y-atoms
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

# la vista de notación abre un nodo y navega a sus refs y atoms

## Rationale

_Explain why this task exists or the business driver behind it._

Nota de Chatbot_Infra 20261202-020245: en specs/notation, poder abrir un nodo y navegar a sus refs y atoms (documentos enlazados). La edición desde el diagrama depende de la decisión pendiente de JP sobre si el workspace edita; esta tarea solo navega.

## Goal

_Describe the concrete result this task must produce._

Que al seleccionar un nodo con refs o atoms la vista los liste y cada uno lleve a su documento.

## Scope

_State what is in scope and what is out of scope._

Dentro: views/specs/notation (panel del nodo) y el dato que trae la vista resuelta; prueba con una spec sintética con un ref y un atom. Fuera: editar.

## Implementation Path

_Outline the expected implementation route or affected surface._

Ver qué trae la vista resuelta por nodo (refs/atoms) y cómo el inspector del workspace enlaza documentos.

## Validation

_List the checks required before this task can close._

- node --test o e2e de la prueba nueva

## Done When

_Name the observable condition that makes the task complete._

En la spec sintética, el nodo muestra su ref y su atom y cada enlace abre el documento.
