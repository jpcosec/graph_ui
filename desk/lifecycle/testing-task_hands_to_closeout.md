---
source_id: RitualDoc:ritual-testing
target_id: RitualDoc:ritual-closeout
relation_type: task_hands_to_closeout
condition: nonempty(validation)
attributes:
  sets:
    status: ready_for_closeout
  terminal: false
  hooks:
  - name: evento-para-el-coordinador
    run:
    - sh
    - -c
    - mkdir -p runs/hooks && printf '%s %s %s %s->%s\n' "$(date -u +%FT%TZ)" "$DESKOPS_TASK_ID"
      "$DESKOPS_TRANSITION" "$DESKOPS_FROM_NODE" "$DESKOPS_TO_NODE" >> runs/hooks/events.log
    timeout: 30
  - name: encola-reap-del-tester
    run:
    - deskops
    - queue
    - add
    - dispatch-reap
    - --root
    - .
    timeout: 60
---

# Task hands to closeout

## Notes

The task has validation to prove and moves to the closeout ritual.
