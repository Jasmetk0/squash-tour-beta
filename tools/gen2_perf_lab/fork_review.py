"""Measure reviewed native Tour Fork, including the direct Saved-ancestor path.

Only use the private copy and timing context of tools.bench_gen2_recovery.
No review, confirmation, publication or repeat is emulated.
"""

import os
from contextlib import contextmanager
from unittest.mock import patch


@contextmanager
def _timers(rt, measure, target):
    verify, write = rt._verify_ancestor, rt._clean_branch_write
    order = []

    def checked(found, *, semantic):
        if not semantic:
            raise RuntimeError("Historical Fork lost semantic verification")
        if found != target:
            raise RuntimeError("Historical Fork verified another ancestor")
        order.append("verify_ancestor")
        with measure("verify_ancestor"):
            return verify(found, semantic=semantic)

    @contextmanager
    def locked(**kwargs):
        order.append("persistence")
        with measure("persistence"), write(**kwargs):
            yield

    with (
        patch.object(rt, "_verify_ancestor", checked),
        patch.object(rt, "_clean_branch_write", locked),
    ):
        yield
    expected = ["verify_ancestor", "persistence"] if target is not None else ["persistence"]
    if order != expected:
        raise RuntimeError(f"Unexpected managed Fork phases {order}")


def execute(rt, age, measure):
    """Fork on the initially opened source. Do not Restore or move that pointer."""
    from beta_engine.api import gen2_managed_fork as managed
    from beta_engine.domain.run_packages import canonical_hash
    from tools.gen2_perf_lab.fax_window import _settings

    source = rt.head_id, rt.head_root
    store, branch = rt.store, rt.branch_id
    original = rt.ancestors()
    if not 0 <= age < len(original):
        raise ValueError("Requested Fork outside Saved lineage")
    target, root = original[age]
    header = store.read_header(rt.run_id, target, root)
    command = managed.ForkCommand(
        command_id="bench-fork", display_name="Laboratory", target_revision_id=target
    )
    with measure("preview"):
        preview, _ = managed.review(rt, branch, command)
    reviewed = preview["target_saved_revision"]
    if (reviewed["revision_id"], reviewed["root"]) != (target, root):
        raise ValueError("Fork preview selected a different target")
    commit = managed.ForkCommit(
        command=command,
        expected_preview_fingerprint=preview["preview_fingerprint"],
        explicit_confirmation=True,
    )
    db = store.db
    before, written = db.total_changes, store.counters.blobs_written
    with _timers(rt, measure, (target, root) if age else None), measure("execute"):
        receipt = managed.execute(rt, branch, commit)
    if (
        db.in_transaction
        or db.total_changes != before + 2
        or store.counters.blobs_written != written
        or receipt["branch_id"] != preview["new_branch_id"]
        or receipt["run_id"] != rt.run_id
        or tuple(store.branch_head(rt.run_id, receipt["branch_id"]))
        != (receipt["revision_id"], receipt["root"])
    ):
        raise ValueError("Expected one new branch, one header and no new bodies")
    with measure("repeat"):
        previous = managed.execute(rt, branch, commit)
    if previous != receipt or db.total_changes != before + 2 or db.in_transaction:
        raise ValueError("Fork repeat changed the database or receipt")
    if tuple(store.branch_head(rt.run_id, branch)) != source or rt.ancestors() != original:
        raise ValueError("Managed Fork moved the source")
    return {
        "age": age,
        "context": {
            "settings": _settings(),
            "affinity": sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
            "hash_seed": os.environ.get("PYTHONHASHSEED"),
        },
        "preview": preview,
        "receipt": receipt,
        "changes": db.total_changes - before,
        "blobs_written": store.counters.blobs_written - written,
        "parent_lineage": canonical_hash(original[age:]),
        "parent": {
            key: header[key]
            for key in ("summary", "components", "tour_fingerprint", "checkpoint_fingerprint")
        },
    }


def check_child(child, evidence):
    """Check durable identity, complete inherited history and the managed receipt."""
    from beta_engine.domain.run_packages import canonical_hash

    receipt, preview = evidence["receipt"], evidence["preview"]
    target = preview["target_saved_revision"]
    line = child.ancestors()
    expected = {
        "command": preview["command"],
        "review": preview["preview_fingerprint"],
        "reviewed_pointer": preview["branch_id"],
    }
    if (
        child.run_id != receipt["run_id"]
        or child.pointer_id != receipt["branch_id"]
        or (child.head_id, child.head_root) != (receipt["revision_id"], receipt["root"])
        or len(line) < 2
        or tuple(line[0]) != (child.head_id, child.head_root)
        or tuple(line[1]) != (target["revision_id"], target["root"])
        or canonical_hash(line[1:]) != evidence["parent_lineage"]
        or child.header["kind"] != "g2_ledger_fork"
        or child.header["steps"] != []
        or child.header["change_summary"]["managed_fork_receipt"] != expected
        or any(child.header[k] != v for k, v in evidence["parent"].items())
    ):
        raise ValueError("Managed Fork restart drift")
