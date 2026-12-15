---
sldb:
  by: agent
  at: '2026-12-15T10:30:28Z'
  authority: generated
  via: create_document
id: task-el-lienzo-de-la-notacion-vive-en-el-paquete-del-editor-de-grafo-y-mindmap-lo-importa-de-ahi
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

# el lienzo de la notacion vive en el paquete del editor de grafo y mindmap lo importa de ahi

## Rationale

_Explain why this task exists or the business driver behind it._

astryx integration verify avisa que GraphEditor.tsx importa notation-view.js de mindmap, fuera del paquete (visto en e8-128): el paquete no es autocontenido y no se puede publicar.

## Goal

_Describe the concrete result this task must produce._

NotationCanvas y sus dependencias de dibujo pasan a frontends/graph-editor; mindmap importa el lienzo desde el paquete; GraphEditor no importa nada fuera del paquete.

## Scope

_State what is in scope and what is out of scope._

frontends/graph-editor/components y lib; frontends/mindmap/views/specs/notation/notation-view.js queda como envoltorio delgado.

## Implementation Path

_Outline the expected implementation route or affected surface._

git mv de lo que no dependa del cascaron; mindmap carga por la ruta /graph-editor/ que serve.py ya sirve.

## Validation

_List the checks required before this task can close._

- integration verify, node --test de notacion y la suite completa.

## Done When

_Name the observable condition that makes the task complete._

integration verify sin avisos; git grep de imports de mindmap dentro de frontends/graph-editor vacio; mindmap dibuja igual (node --test de notacion igual que la base).
