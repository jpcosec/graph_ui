---
id: task
name: task
nodes: []
relations: []
direction: both
notation: ''
layout: {}
params:
- name: id
  required: true
  default: null
- name: needle
  required: true
  default: null
sections:
- key: board
  select:
    path_glob: desk/tasks/Board.md
  fields:
  - tasks
  - pills
  edges:
  - relation: tasks
    direction: out
    as: tasks
  - relation: pills
    direction: out
    as: pills
  group_by: ''
  group_order: []
  rules: []
  joins:
  - over: self
    from_field: pills
    section: pills
    unresolved: skip
    error: '{as} reference does not resolve: {ref}'
    source: board
    as: pill_docs
  transitions: null
- key: task
  select:
    model: TaskDoc
    path_glob: desk/tasks/**/*.md
    where: id = {id}
  fields:
  - '*'
  edges:
  - relation: pills
    direction: out
    as: pills
  - relation: atoms
    direction: out
    as: atoms
  - relation: tasks
    direction: in
    as: boards
  group_by: ''
  group_order: []
  rules: []
  computed:
  - name: owner
    tag_prefix: 'owner:'
    expr: ''
  - name: host
    tag_prefix: 'host:'
    expr: ''
  joins:
  - over: self
    from_field: pills__effective
    section: pills
    unresolved: skip
    error: '{as} reference does not resolve: {ref}'
    source: task
    also:
      section: board
      from_field: pills
      source: board
    as: pill_docs
  - over: self
    from_field: atoms__effective
    section: atoms
    unresolved: skip
    error: '{as} reference does not resolve: {ref}'
    as: atom_docs
  transitions:
    from_field: current_node
    relation:
    - task_hands_to_testing
    - task_hands_to_closeout
    - task_returns_to_execution
    - task_completes
    from_model: RitualDoc
    gates: gates
- key: receipts
  select:
    model: ReviewDoc
    where: '{needle} in subject'
  fields:
  - id
  - kind
  - verdict
  - subject
  - subject__anchor_state
  - created_at
  - engine
  - actor
  - reason
  - summary
  - disposed_at
  - disposed_by
  edges: []
  group_by: ''
  group_order: []
  rules: []
  transitions: null
- key: rituals
  select:
    model: RitualDoc
  fields:
  - next_actions
  - steps
  - advance_when
  edges: []
  group_by: ''
  group_order: []
  rules: []
  transitions: null
- key: pills
  select:
    model: PillDoc
  fields:
  - id
  - title
  - what
  - when
  - how_not
  edges: []
  group_by: ''
  group_order: []
  rules: []
  transitions: null
- key: atoms
  select:
    model: AtomDoc
  fields:
  - id
  - title
  - five_wh_one_plus
  - answer
  edges: []
  group_by: ''
  group_order: []
  rules: []
  transitions: null
---

# Tarea del desk

## Description

Una tarea por id con sus campos (contrato de docs/deskops-ui.md, vista task).