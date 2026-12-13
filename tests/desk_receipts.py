"""Activation receipts for the temporary desks the tests build.

Since deskops CC32 (6afc78b0) a task leaves ritual-execution only with the receipts
its type asks for (desk/lifecycle/rule-activation-<type>.md), and since N9 those
preflight/bundle receipts must be non-human (``engine != "human"``): a hand-recorded
receipt through ``deskops review record`` always carries ``engine: human`` and no
longer activates anything. So, like deskops' own test helper
(``tests/activation_receipts.py`` there), the receipts are written through
``sldb.api.transaction`` simulating the engine: ``create`` writes the ``ReviewDoc``
and ``update`` saves it again through ``save_document_payload``, the step that pins
``subject`` with the task's contract hash.
"""
from datetime import UTC, datetime
from pathlib import Path

# Receipt kinds each activation rule asks for (deskops/data/rules/rule-activation-*.md).
KINDS_BY_TYPE = {
    'code': ('preflight', 'bundle'),
    'debug': ('preflight', 'reproduction'),
}
DEFAULT_KINDS = ('preflight',)


def _tracked_task(root, task_id):
    """``(model, task_type)`` of a tracked task: the store's model and the file's ``task_type``."""
    from sldb.api.stores.doc_status import doc_status
    from sldb.runtime.validation import extract_model_data

    from deskops.core.models import TaskDoc

    path = root / "desk" / "tasks" / f"{task_id}.md"
    status = doc_status(root / ".sldb", path.relative_to(root).as_posix())
    assert status.model, f"{task_id} is not tracked in {root / '.sldb'}"
    payload = extract_model_data(TaskDoc, path.read_text(encoding="utf-8"))
    return status.model, str(payload.get("task_type") or "")


def accept_activation_receipts(root, task_id, task_type='code'):
    """Record and accept the receipts `task_type` needs to leave ritual-execution."""
    from sldb.api import transaction

    from deskops.core.paths import package_pythonpath

    root = Path(root)
    evidence = f"desk/tasks/{task_id}.md"
    assert (root / evidence).is_file(), evidence
    model, tracked_type = _tracked_task(root, task_id)
    kinds = KINDS_BY_TYPE.get(task_type, DEFAULT_KINDS)
    if task_type == 'code' and tracked_type in ('task.refactor',):
        kinds = ('preflight', 'bundle', 'goldens')
    now = datetime.now(UTC).isoformat()
    review_dir = root / "desk" / "reviews" / task_id
    written = []
    with transaction(root / ".sldb", pythonpath=package_pythonpath()) as tx:
        for kind in kinds:
            n = len(list(review_dir.glob(f"{kind}-*.md"))) + 1 if review_dir.exists() else 1
            review_id = f"review-{task_id}-{kind}-{n}"
            payload = {
                "id": review_id,
                "title": f"{kind.capitalize()} review of {task_id}",
                "kind": kind,
                "subject": f"doc:{model}:{task_id}",
                "subject_ref": "",
                # A model-side receipt: the activation rules' preflight/bundle clauses
                # require a non-human engine (N9); the helper simulates the engine.
                "engine": "test-engine",
                "actor": "test",
                "run_dir": "",
                "input_sha256": "",
                "output_sha256": "",
                "verdict": "accepted",
                "reason": "accepted by the test",
                "created_at": now,
                "disposed_at": now,
                "disposed_by": "test",
                "summary": f"{kind} review accepted by the test.",
                "disposition": "Verdict accepted: accepted by the test",
                "tags": ["workspace:desk"],
            }
            tx.create("ReviewDoc", review_id, payload, path=review_dir / f"{kind}-{n}.md")
            # The second save pins `subject` with the task's contract hash (create does not).
            tx.update(review_id, payload)
            written.append(review_id)
    return written
