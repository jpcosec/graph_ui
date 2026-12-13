---
sldb:
  by: agent
  at: '2026-12-13T12:32:06Z'
  authority: generated
  via: save_document_payload
# board-xxx
id: board-graph-ui
# Affected workspace or domain
scope: graph_ui
# List of task-xxx paths
tasks:
- desk/tasks/task-el-import-map-fija-la-version-de-build-de-esm-sh-para-que-los-modulos-no-cambien-de-contenido-bajo-l.md
- desk/tasks/task-la-suite-python-de-graph-ui-pasa-sin-los-fallos-que-arrastra-y-ruff-queda-limpio-en-frontends.md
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

- el import map fija la versión de build de esm.sh para que los módulos no cambien de contenido bajo la misma versión [draft] - Que el import map de frontends/mindmap/index.html use URLs de esm.sh con build fijado (p. ej. ?pin=v<N> o la ruta /v<N>/ que documenta esm.sh) y que la tabla de sha256 de la prueba quede estable.
- la suite Python de graph_ui pasa sin los fallos que arrastra y ruff queda limpio en frontends [draft] - Que la suite Python completa de graph_ui pase (o que cada fallo restante tenga causa escrita y nota o tarea), y ruff limpio en frontends.
