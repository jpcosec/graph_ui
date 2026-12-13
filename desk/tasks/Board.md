---
sldb:
  by: agent
  at: '2026-12-13T04:01:05Z'
  authority: generated
  via: save_document_payload
# board-xxx
id: board-graph-ui
# Affected workspace or domain
scope: graph_ui
# List of task-xxx paths
tasks:
- desk/tasks/task-el-workspace-marca-y-edita-codigo-y-texto-seleccionando-sobre-lo-que-se-ve-con-la-marca-en-el-nodo-d.md
- desk/tasks/task-la-edicion-del-workspace-usa-la-guarda-doc-version-de-apply-batch-y-los-nombres-de-sldb-api.md
# List of pill-xxx paths
pills: []
# List of ritual-xxx paths
rituals:
- desk/rituals/execution.md
- desk/rituals/testing.md
- desk/rituals/closeout.md
# DAG phases: id, tasks, integration
phases: []
# e.g., system:sldb
tags:
- system:graph_ui
---

# Graph UI Tasks Board

## Purpose

_Explain what this board routes and why it exists._

Routes graph_ui delivery work. Phase A (tasks 001-006) resolved. Phase B built the graph_ui side of the projection grammar per desk/drawer/PROJECTION_GRAMMAR_SPEC.md and is closed. The live Antonia typed-editor arc (sldb serve + typed inspector + flow_editor bridge) is merged to master (dae5756). Cross-repo pieces (sldb store extraction, kgdb relation model, gemini lens) are delegated to their home repos via inbox, not executed here.

## Notes

_Add short operational notes about the current routed set._

DAG Knowledge Workspace UI: task-workspace-multiproyeccion integrada y cerrada. Tareas restantes en draft: task-vista-changes-arbol-de-hashes-staleness-e-impacto-en-conocimiento y task-edicion-contextual-de-relaciones-y-campos-con-control-de-concurrencia. Candidatos dependientes de contratos externos no cerrados (anclas CST Tree-sitter, adaptador remoto C2 y prueba integral multiagente E01) registrados en desk/drawer/tasks/.

## Task Details

_Generated from the task references above._

- el workspace marca y edita código y texto seleccionando sobre lo que se ve, con la marca en el nodo del AST [draft] - En /workspace, seleccionar un tramo del código o del texto de un documento, marcarlo con su afirmación (el anclaje queda sobre el nodo del AST que lo contiene) y editar ese fragmento, con el anclaje regrabado después.
- la edición del workspace usa la guarda doc_version de apply_batch y los nombres de sldb.api [draft] - Que las rutas de edición pasen la revisión del cliente como guarda de apply_batch e importen solo de sldb.api, con el mismo comportamiento (409 conservando el valor local).
