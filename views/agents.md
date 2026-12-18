---
id: agents
name: agents
nodes: []
relations: []
direction: both
notation: ''
layout: {}
params: []
sections:
- key: tasks
  select:
    model: TaskDoc
    path_glob: desk/tasks/**/*.md
  fields:
  - id
  edges: []
  group_by: ''
  group_order: []
  rules: []
  transitions: null
---

# Agents del desk

## Description

Las tareas del tablero (`desk/tasks/`), para decir si la tarea de cada corrida sigue en el board (`on_board`). Los agentes vivos (Herdr) y las corridas (`runs/subagents/index.jsonl`) no son documentos y los lee `deskops view agents` fuera de la vista (contrato de docs/deskops-ui.md, vista agents).