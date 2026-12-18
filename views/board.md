---
id: board
name: board
nodes: []
relations: []
direction: both
notation: ''
layout: {}
params: []
sections:
- key: board
  select:
    path_glob: desk/tasks/Board.md
  fields:
  - phases
  - pills
  edges:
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
  - over: phases
    from_field: tasks
    section: tasks
    back_by: phase
    unresolved: error
    error: 'phase task does not resolve: {ref} is not a task of the desk'
    complete: complete
    as: tasks
  transitions: null
- key: tasks
  select:
    model: TaskDoc
    path_glob: desk/tasks/**/*.md
  fields:
  - id
  - title
  - status
  - current_node
  - task_type
  - why
  - goal
  - phase
  - closeout_evidence
  - files
  - validation
  - atoms
  - references
  - pills__effective
  - atoms__effective
  - references__effective
  - tags__effective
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
  group_by: current_node
  group_order:
  - ritual-execution
  - ritual-testing
  - ritual-closeout
  rules: []
  computed:
  - name: owner
    tag_prefix: 'owner:'
    expr: ''
  - name: host
    tag_prefix: 'host:'
    expr: ''
  - name: complete
    tag_prefix: ''
    expr: status = "closed" or current_node = "complete"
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
- key: rituals
  select:
    model: RitualDoc
  fields:
  - purpose
  - trigger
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
- key: evidence
  select:
    model: ReviewDoc
    where: kind = "evidence"
  fields:
  - id
  - fact
  - verdict
  - subject
  - subject__anchor_state
  edges: []
  group_by: ''
  group_order: []
  rules: []
  transitions: null
---

# Board del desk

## Description

Tareas del Board por nodo del ciclo de vida (contrato de docs/deskops-ui.md, vista board). deskops view board la proyecta al contrato. La evidencia de cierre de cada tarjeta son sus recibos `evidence` (los que lee la regla de cierre); la vista previa de `closeout verify` queda en la vista de tarea. Los gates de cada tarjeta son las transiciones que sldb evalúa en la sección (`holding`, `blocked`, `waiting`) y las pills, átomos, referencias y tags heredados salen de `__effective` (`__inherits__` de TaskDoc): el board no lee ninguna tarea en Python. `why`, `goal` y el siguiente paso (acciones del ritual del nodo) viajan en la tarjeta; `owner` y `host` son campos computados (`tag_prefix`) de los tags propios.