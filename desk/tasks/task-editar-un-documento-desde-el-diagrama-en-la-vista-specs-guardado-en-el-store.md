---
sldb:
  by: agent
  at: '2026-12-18T06:38:34Z'
  authority: generated
  via: create_document
id: task-editar-un-documento-desde-el-diagrama-en-la-vista-specs-guardado-en-el-store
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
closeout_evidence:
- tests
- commit
---

# Editar un documento desde el diagrama en la vista Specs, guardado en el store

## Rationale

_Explain why this task exists or the business driver behind it._

specIR acredita la capacidad 5 («Editar desde el diagrama») y el lienzo de Specs no tiene gesto de edición: solo arrastrar nodos, que no persiste. Editar hoy pasa por el workspace o un diálogo, y eso no cuenta.

## Goal

_Describe the concrete result this task must produce._

Sobre un nodo del diagrama, una persona edita un campo de su documento (al menos el nombre o la descripción) en el mismo lienzo y el cambio queda en el store por el puerto de cambios de sldb (propose/apply), con su conflicto si el store cambió.

## Scope

_State what is in scope and what is out of scope._

frontends/graph-editor (lienzo de notación y saveFlow) y frontends/mindmap/views/specs/notation; la escritura por sldb, sin persistencia propia.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) Gesto de edición en el lienzo (doble clic o panel del nodo) sobre saveFlow y el puerto de cambios. 2) e2e tests/e2e_acceptance_edit_from_diagram.py que edita en el lienzo y lee el cambio desde el store.

## Validation

_List the checks required before this task can close._

- python3 -m pytest -q tests/e2e_acceptance_edit_from_diagram.py

## Done When

_Name the observable condition that makes the task complete._

tests/e2e_acceptance_edit_from_diagram.py pasa: edita un nodo en el lienzo de Specs en Chromium y el documento en el store tiene el valor nuevo.
