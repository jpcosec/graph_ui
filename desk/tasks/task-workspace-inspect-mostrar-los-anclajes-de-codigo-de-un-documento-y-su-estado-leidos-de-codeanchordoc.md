---
sldb:
  by: agent
  at: '2026-12-12T20:28:32Z'
  authority: generated
  via: create_document
id: task-workspace-inspect-mostrar-los-anclajes-de-codigo-de-un-documento-y-su-estado-leidos-de-codeanchordoc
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

# workspace inspect: mostrar los anclajes de código de un documento y su estado, leídos de CodeAnchorDoc

## Rationale

_Explain why this task exists or the business driver behind it._

La vista Changes depende de esta tarea, que no existía en el desk. sldb e49ab7d7e agregó a sldb serve GET /anchors (estado) y GET /anchors/coverage (cobertura por fuente). Mostrar los anclajes es necesario con cualquier respuesta de la decisión pendiente de JP (editar y anclar, o solo mostrar); esta tarea no escribe anclajes.

## Goal

_Describe the concrete result this task must produce._

Que el inspector del workspace muestre, para el documento seleccionado, sus anclajes de código (archivo, rango o símbolo) y el estado de cada uno (intact, changed, lost), leídos de sldb.

## Scope

_State what is in scope and what is out of scope._

Dentro: un panel o sección del inspector del workspace (frontends/mindmap, vista workspace/node) que lee GET /anchors de sldb serve (o sldb.api desde el backend de graph_ui) filtrado por el documento, con su estado y la cobertura de la fuente; prueba e2e o de unidad con un store sintético con un CodeAnchorDoc intact y uno changed. Fuera: escribir anclajes (POST /anchors) y editar código: dependen de la decisión de JP.

## Implementation Path

_Outline the expected implementation route or affected surface._

Leer sldb e49ab7d7e (rutas /anchors y /anchors/coverage, su forma de respuesta) y docs/architecture/anchoring.md de sldb. Ver cómo el workspace ya consulta sldb (bases configurables de /api/config, fce622f). Un changed es una alerta visible, no un error.

## Validation

_List the checks required before this task can close._

- pytest de la prueba nueva (o node --test / e2e del workspace)

## Done When

_Name the observable condition that makes the task complete._

Con un store sintético, el inspector de un documento lista sus dos anclajes con estado intact y changed y la cobertura de su fuente; sin anclajes muestra que no tiene.
