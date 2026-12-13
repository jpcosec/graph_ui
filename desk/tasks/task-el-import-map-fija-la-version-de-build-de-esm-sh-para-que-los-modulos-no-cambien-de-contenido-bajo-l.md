---
sldb:
  by: agent
  at: '2026-12-13T12:26:33Z'
  authority: generated
  via: save_document_payload
id: task-el-import-map-fija-la-version-de-build-de-esm-sh-para-que-los-modulos-no-cambien-de-contenido-bajo-l
status: draft
summary: 'Decidido (coordinación, siguiendo el precedente de frontends/mindmap/vendor/elk.bundled.js):
  markdown-it se vendoriza como un solo ESM en frontends/mindmap/vendor/ y el import
  map apunta ahí; la prueba del lector lo importa local, sin red ni tabla de sha256.
  El intento ?pin=v135 (1742eed) quedó descartado.'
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

# el import map fija la versión de build de esm.sh para que los módulos no cambien de contenido bajo la misma versión

## Rationale

_Explain why this task exists or the business driver behind it._

esm.sh recompiló punycode.js@2.3.1 y cambió su contenido: falló el sha256 de la prueba del lector (arreglado a mano en master). Con https://esm.sh/<pkg>@<v> sin build fijado, el navegador y la prueba reciben código distinto sin aviso.

## Goal

_Describe the concrete result this task must produce._

Que el import map de frontends/mindmap/index.html use URLs de esm.sh con build fijado (p. ej. ?pin=v<N> o la ruta /v<N>/ que documenta esm.sh) y que la tabla de sha256 de la prueba quede estable.

## Scope

_State what is in scope and what is out of scope._

Dentro: import map, la tabla EXPECTED_SHA256 y su comentario de regeneración. Fuera: vendorizar markdown-it.

## Implementation Path

_Outline the expected implementation route or affected surface._

Leer la documentación de esm.sh sobre pin de builds; regenerar la tabla con el procedimiento del comentario.

## Validation

_List the checks required before this task can close._

- node --test tests/mindmap-workspace-reader.test.mjs

## Done When

_Name the observable condition that makes the task complete._

La prueba del lector pasa con el import map fijado y dos corridas separadas reciben los mismos módulos.
