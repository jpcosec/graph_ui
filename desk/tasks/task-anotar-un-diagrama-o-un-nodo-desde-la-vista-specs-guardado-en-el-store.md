---
sldb:
  by: agent
  at: '2026-12-18T06:41:04Z'
  authority: generated
  via: save_document_payload
id: task-anotar-un-diagrama-o-un-nodo-desde-la-vista-specs-guardado-en-el-store
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references:
- sldb:task-annotationdoc-anotar-cualquier-documento-del-store-segun-w3c-web-annotation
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

# Anotar un diagrama o un nodo desde la vista Specs, guardado en el store

## Rationale

_Explain why this task exists or the business driver behind it._

specIR acredita la capacidad 4 («Anotar un diagrama o un nodo, guardado en el store») y la vista Specs no tiene ningún camino para hacerlo: el panel del nodo solo lista enlaces, las anclas del lienzo son de solo lectura y /api/workspace/mark anota rangos de código en el lector del workspace, no diagramas.

## Goal

_Describe the concrete result this task must produce._

Desde la vista Specs, una persona deja una anotación sobre el diagrama o sobre un nodo seleccionado y queda guardada en el store por la API de sldb (el modelo de anotación que sldb ya tenga, Web Annotation si corresponde), no en estado de la UI.

## Scope

_State what is in scope and what is out of scope._

frontends/mindmap/views/specs/notation y frontends/graph-editor/lib/notation; la escritura va por sldb (nada de persistencia propia). Si sldb no tiene modelo de anotación, se pide por su inbox.

## Implementation Path

_Outline the expected implementation route or affected surface._

1) Leer en sldb qué modelo de anotación o comentario existe (docs/architecture/anchoring.md, Web Annotation). 2) Gesto en el panel del nodo y en la barra del diagrama. 3) e2e tests/e2e_acceptance_annotate.py que anota y lee la anotación de vuelta desde el store.

## Validation

_List the checks required before this task can close._

- python3 -m pytest -q tests/e2e_acceptance_annotate.py

## Done When

_Name the observable condition that makes the task complete._

tests/e2e_acceptance_annotate.py pasa: anota un nodo y un diagrama en Chromium y lee las dos anotaciones desde el store con sldb.
