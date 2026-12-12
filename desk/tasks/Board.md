---
sldb:
  by: agent
  at: '2026-12-12T21:48:55Z'
  authority: generated
  via: save_document_payload
# board-xxx
id: board-graph-ui
# Affected workspace or domain
scope: graph_ui
# List of task-xxx paths
tasks:
- desk/tasks/task-vista-changes-arbol-de-hashes-staleness-e-impacto-en-conocimiento.md
- desk/tasks/task-edicion-contextual-de-relaciones-y-campos-con-control-de-concurrencia.md
- desk/tasks/task-decisión-de-jp-el-workspace-de-graph-ui-edita-y-ancla-código-softfactory-k03-k05-k12-o-solo-muestra.md
- desk/tasks/task-workspace-inspect-mostrar-los-anclajes-de-codigo-de-un-documento-y-su-estado-leidos-de-codeanchordoc.md
- desk/tasks/task-la-vista-specs-abre-la-spec-que-nombra-la-direccion.md
- desk/tasks/task-la-vista-de-notacion-relee-el-store-antes-de-resolver-la-vista.md
- desk/tasks/task-la-leyenda-de-specs-usa-el-texto-de-cada-kind-y-no-lista-glifos-que-no-distinguen-nada.md
- desk/tasks/task-partition-lanes-toma-el-carril-de-la-caja-que-contiene-al-nodo.md
- desk/tasks/task-la-vista-de-notacion-abre-un-nodo-y-navega-a-sus-refs-y-atoms.md
- desk/tasks/task-las-vistas-drawer-e-inbox-de-graph-ui-siguen-mostrando-el-desk-despues-de-que-deskops-las-sirve-desd.md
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

- Vista Changes: arbol de hashes, staleness e impacto en conocimiento [draft] - Añadir en /workspace la pestaña Changes y la sección Integrity del panel Context: listan los documentos que sldb reporta como cambiados o stale y los anclajes de código que no están intact, y para cada uno los documentos que dependen de él a 1-2 saltos en el índice de relaciones, marcados como potencialmente obsoletos. Todo de solo lectura.
- Edicion contextual de relaciones y campos con control de concurrencia [draft] - En el workspace de Mindmap (/workspace/node, puerto 8088; no el visor standalone de solo lectura de frontends/workspace en el 8090) se puede editar un campo de un documento desde 'Campos del Documento (IR)' de la proyección Documento y agregar o quitar una relación válida según el modelo desde el panel 'Contexto y Relaciones'. Cada escritura lleva la revisión del documento (su source_hash) y el servidor la rechaza con 409 si el documento cambió desde que se leyó, sin perder lo que el usuario escribió.
- Decisión de JP: ¿el workspace de graph_ui edita y ancla código (softfactory K03/K05/K12) o solo muestra el estado de los CodeAnchorDoc de sldb? [draft] - Una decisión escrita de JP, con una de tres opciones: (A) graph_ui solo muestra, en la vista inspect, los anclajes de código de un documento y su estado (intact/changed/lost) leyendo CodeAnchorDoc por la API de sldb, sin editar código; (B) además edita fragmentos de código anclados desde el workspace (K05), con escritura y reanclaje por sldb; (C) nada de código en graph_ui; el tema pasa a la UI de deskops o se descarta.
- workspace inspect: mostrar los anclajes de código de un documento y su estado, leídos de CodeAnchorDoc [draft] - Que el inspector del workspace muestre, para el documento seleccionado, sus anclajes de código (archivo, rango o símbolo) y el estado de cada uno (intact, changed, lost), leídos de sldb.
- la vista Specs abre la spec que nombra la dirección [draft] - Que /specs/notation?spec=<id> (y la ruta equivalente) abra esa spec, como las demás vistas toman su ruta.
- la vista de notación relee el store antes de resolver la vista [draft] - Que /api/notation/view devuelva lo que hay en el store ahora, sin reiniciar.
- la leyenda de Specs usa el texto de cada kind y no lista glifos que no distinguen nada [draft] - Que cada kind de style.kinds pueda traer label y la leyenda lo use, y que un glifo que usan todos los nodos no aparezca.
- partition-lanes toma el carril de la caja que contiene al nodo [draft] - Que una notación con layout partition-lanes pueda declarar que el carril sale de la caja contenedora (layout.by: parent), y una spec de componentes con zonas se dibuje en carriles sin convertir nada.
- la vista de notación abre un nodo y navega a sus refs y atoms [draft] - Que al seleccionar un nodo con refs o atoms la vista los liste y cada uno lleve a su documento.
- las vistas drawer e inbox de graph_ui siguen mostrando el desk después de que deskops las sirve desde sus ViewDoc [draft] - Una prueba e2e que abra las vistas drawer e inbox de graph_ui sobre un desk sintético con candidatos y notas y compruebe que aparecen.
