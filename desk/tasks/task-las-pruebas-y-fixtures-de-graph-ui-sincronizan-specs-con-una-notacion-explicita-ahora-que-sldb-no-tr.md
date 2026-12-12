---
sldb:
  by: agent
  at: '2026-12-12T23:33:10Z'
  authority: generated
  via: create_document
id: task-las-pruebas-y-fixtures-de-graph-ui-sincronizan-specs-con-una-notacion-explicita-ahora-que-sldb-no-tr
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

# las pruebas y fixtures de graph_ui sincronizan specs con una notación explícita ahora que sldb no trae builtin

## Rationale

_Explain why this task exists or the business driver behind it._

sldb retiró sus 8 notaciones builtin (30b8df2ae); un sync de spec sin notación falla con 'SpecDoc:<id> has no notation'. tests/notation-packages.test.mjs falla así en master (lo vio el ember de e8-47) y puede haber más pruebas o fixtures de graph_ui que dependían del default. specIR tuvo el mismo problema y lo resolvió pasando su notación por tipo (25017be).

## Goal

_Describe the concrete result this task must produce._

Que toda prueba o fixture de graph_ui que sincroniza una spec declare su notación, con notaciones sintéticas o sembradas desde specIR, y vuelvan a pasar.

## Scope

_State what is in scope and what is out of scope._

Dentro: buscar en tests/ y frontends/ las llamadas a sldb notations sync / SpecSync sin notación; darles una notación (sintética en el fixture, o specir install si la prueba ya depende de specIR); las pruebas que fallaban por esto vuelven a verde. Fuera: cambiar sldb; dar a graph_ui un default propio de notación (graph_ui no es dueño de notaciones).

## Implementation Path

_Outline the expected implementation route or affected surface._

grep 'notations sync', 'has no notation', SpecSync en tests/ y frontends/. Comparar con cómo lo hizo specIR (default_notation_for_spec, 25017be).

## Validation

_List the checks required before this task can close._

- node --test tests/notation-packages.test.mjs

## Done When

_Name the observable condition that makes the task complete._

tests/notation-packages.test.mjs y las demás pruebas afectadas pasan con sldb de main.
