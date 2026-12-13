---
sldb:
  by: agent
  at: '2026-12-13T22:05:06Z'
  authority: generated
  via: create_document
id: task-workspace-routes-py-y-serve-py-de-graph-ui-se-parten-en-modulos-y-frontends-queda-sin-avisos-de-dise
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

# workspace_routes.py y serve.py de graph_ui se parten en módulos y frontends queda sin avisos de diseño de ruff

## Rationale

_Explain why this task exists or the business driver behind it._

radon mi da 0.00 (C) a frontends/mindmap/workspace_routes.py (2320 líneas) y 1.01 (C) a frontends/workspace/serve.py (682 líneas); ruff con C901/PLR0911/PLR0912/PLR0915 da 29 avisos en frontends. lizard -C 25 ya está limpio.

## Goal

_Describe the concrete result this task must produce._

Los dos archivos partidos por responsabilidad, con MI rango A o B por archivo, y frontends sin avisos de esas reglas, sin cambiar respuestas HTTP.

## Scope

_State what is in scope and what is out of scope._

Dentro: mover rutas a módulos por recurso, extraer helpers, despacho por tabla. Fuera: cambiar rutas, códigos o cuerpos de respuesta.

## Implementation Path

_Outline the expected implementation route or affected surface._

Medir con radon mi -s y ruff de diseño; partir manteniendo los imports públicos; pruebas de rutas en rama y base.

## Validation

_List the checks required before this task can close._

- pytest tests/test_mindmap_workspace*.py tests/test_desk_ui_routes.py tests/test_parallel_workspace_serve.py

## Done When

_Name the observable condition that makes the task complete._

radon mi sin rango C en frontends, ruff de diseño limpio, pruebas Python del workspace y de rutas iguales a la base.
