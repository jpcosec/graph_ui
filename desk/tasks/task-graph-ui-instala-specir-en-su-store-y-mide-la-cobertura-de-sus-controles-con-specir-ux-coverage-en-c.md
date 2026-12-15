---
sldb:
  by: agent
  at: '2026-12-15T06:00:23Z'
  authority: generated
  via: create_document
id: task-graph-ui-instala-specir-en-su-store-y-mide-la-cobertura-de-sus-controles-con-specir-ux-coverage-en-c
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

# graph_ui instala specIR en su store y mide la cobertura de sus controles con specir ux coverage en CI

## Rationale

_Explain why this task exists or the business driver behind it._

Plan de specIR graph-ui-diccionario-de-componentes, nodo T13 (auditoria e8-109): specIR ya extrae los controles de graph_ui y specir ux coverage los cruza con tests/e2e_*.py; graph_ui no lo corre.

## Goal

_Describe the concrete result this task must produce._

Un paso del CI de graph_ui (o un comando de make) corre specir ux extract y specir ux coverage sobre graph_ui y publica el porcentaje; no falla el CI por cobertura baja (solo informa) salvo que se decida un umbral.

## Scope

_State what is in scope and what is out of scope._

La configuracion de CI o el Makefile de graph_ui y un test que compruebe que el comando corre sobre el repo.

## Implementation Path

_Outline the expected implementation route or affected surface._

Esperar a que specir ux coverage este en main de specIR; usar el store de graph_ui solo en CI (tmp), no versionar el resultado.

## Validation

_List the checks required before this task can close._

- Correr el paso en local en robocop2 y ver el informe.

## Done When

_Name the observable condition that makes the task complete._

El paso corre en CI y deja el informe md como artefacto; test de humo.
