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
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

# Receipt kinds each activation rule asks for (deskops/data/rules/rule-activation-*.md).
KINDS_BY_TYPE = {
    'code': ('preflight', 'bundle'),
    'debug': ('preflight', 'reproduction'),
    'docs': ('preflight',),
}
DEFAULT_KINDS = ('preflight',)


def _tracked_task(root, task_id):
    """``(model, task_type)`` of a tracked task, as deskops resolves and reads it."""
    from deskops import read, resolve

    return resolve(root, task_id)['model'], str(read(root, task_id).get('task_type') or '')


def accept_activation_receipts(root, task_id, task_type='code'):
    """Record and accept the receipts `task_type` needs to leave ritual-execution."""
    from sldb.api import transaction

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
    with transaction(root / ".sldb", pythonpath=str(root)) as tx:
        for kind in kinds:
            n = len(list(review_dir.glob(f"{kind}-*.md"))) + 1 if review_dir.exists() else 1
            review_id = f"review-{task_id}-{kind}-{n}"
            payload = {
                "id": review_id,
                "title": f"{kind.capitalize()} review of {task_id}",
                "kind": kind,
                "subject": f"doc:st/{model}/{task_id}",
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


def make_git_desk(root, monkeypatch=None, tmp_home=None):
    """A git repo at ``root`` with a full desk (store, lifecycle, views) from deskops' ``init_desk``.

    With ``monkeypatch`` the desk is isolated from the real HOME and ``DESKOPS_ROOT``."""
    from deskops import init_desk

    root = Path(root)
    if monkeypatch is not None:
        monkeypatch.delenv('DESKOPS_ROOT', raising=False)
        monkeypatch.setenv('HOME', str(tmp_home or root.parent / 'home'))
    root.mkdir(parents=True, exist_ok=True)
    subprocess.run(['git', 'init', '-q', str(root)], check=True, capture_output=True)
    subprocess.run(['git', '-C', str(root), 'config', 'user.name', 'test'], check=True)
    subprocess.run(['git', '-C', str(root), 'config', 'user.email', 'test@example.com'], check=True)
    init_desk(root)
    return root


def new_task(root, fields=None, **more):
    """Create a task through deskops' public ``add_task`` and return its id."""
    from deskops.operations import interface

    return interface.add_task(json.dumps({**(fields or {}), **more}), root=str(root))['id']
