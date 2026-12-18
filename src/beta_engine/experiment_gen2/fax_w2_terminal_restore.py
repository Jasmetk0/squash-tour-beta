"""One reviewed rollback of the isolated W2 publication, not resumed play."""

from contextlib import closing

from beta_engine.experiment_gen2.fax_neutral_setup import _require_pinned_head
from beta_engine.experiment_gen2.l5store import (
    FAX_SETUP_SCHEMA,
    FAX_W1_COMPLETION_SAVE,
    FAX_W2_PUBLICATION_SAVE,
    FAX_W2_TERMINAL_RESTORE,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError


def _restore_header(source, target, revision_id):
    source_id, source_root, source_header = source
    target_id, target_root, target_header = target
    if not isinstance(revision_id, str) or not revision_id.strip() or len(revision_id) > 160:
        raise ValueError("A distinct restored revision ID is required")
    if revision_id in (target_id, source_id):
        raise G2ConflictError("A distinct restored revision ID is required")
    own = tuple(
        source_header[k] for k in ("run_id", "branch_id", "sporting_branch_id")
    )
    if (
        source_header["kind"] != FAX_W2_PUBLICATION_SAVE
        or source_header["sequence"] != 22
        or target_header["kind"] != FAX_W1_COMPLETION_SAVE
        or target_header["sequence"] != 21
        or tuple(target_header[k] for k in (
            "run_id", "branch_id", "sporting_branch_id"
        )) != own
        or own[1] != own[2]
        or any(h["payload_schema_version"] != FAX_SETUP_SCHEMA for h in (
            source_header, target_header
        ))
        or "fork" in source_header
        or "fork" in target_header
        or (source_header["parent_revision_id"], source_header["parent_root"])
        != (target_id, target_root)
    ):
        raise G2IntegrityError("Experimental Restore requires this publication's exact completed W1 parent")
    return {
        **target_header,
        "revision_id": revision_id,
        "sequence": 23,
        "parent_revision_id": source_id,
        "parent_root": source_root,
        "kind": FAX_W2_TERMINAL_RESTORE,
        "steps": [],
        "change_summary": {
            "kind": FAX_W2_TERMINAL_RESTORE,
            "previous_head_revision_id": source_id,
            "target_saved_revision_id": target_id,
            "target_root": target_root,
        },
    }


def verify_terminal_restore(restored, source, target):
    """Reuse an already re-executed target; Restore is an exact copy, not a match."""
    rid, root, header = restored
    if header != _restore_header(source, target, rid):
        raise G2IntegrityError("Experimental Restore differs from the exact replayed W1 target")
    return {
        "head": rid,
        "root": root,
        "restored_from": source[:2],
        "target": target[:2],
        "checkpoint_fingerprint": header["checkpoint_fingerprint"],
        "tour_fingerprint": header["tour_fingerprint"],
        "setup_revisions": 9,
        "steps": 13,
        "restore_steps": 0,
        "anchor": "not-used",
    }


def restore_fax_w2_to_w1(store, run_id, branch_id, *, expected_head, expected_target, revision_id):
    """Append one bound terminal rollback; leave the previous W2 revision immutable."""
    from beta_engine.experiment_gen2.runtime_l5 import FaxW2PublicationRuntime

    _require_pinned_head(expected_head)
    _require_pinned_head(expected_target)
    if store.db.in_transaction:
        raise G2IntegrityError("Experimental Restore requires an independent clean connection")
    version = store.db.execute("PRAGMA data_version").fetchone()
    if store.branch_head(run_id, branch_id) != expected_head:
        raise G2ConflictError("Experimental Restore expected a current same-owner W2 head")
    head = store.read_header(run_id, *expected_head)
    if head["branch_id"] != branch_id:
        raise G2ConflictError("Experimental Restore expected a current same-owner W2 head")
    if (head["parent_revision_id"], head["parent_root"]) != expected_target:
        raise G2ConflictError("Experimental Restore expected the current W2 publication's W1 parent")
    target = store.read_header(run_id, *expected_target)
    header = _restore_header((*expected_head, head), (*expected_target, target), revision_id)
    # The bounded W2 runtime replayed both verified revisions from Setup.
    # Reuse the stock writer lock, same-file, journal and data-version checks.
    with (
        closing(FaxW2PublicationRuntime.open(
            store, run_id, branch_id, expected_head=expected_head,
        )) as rt,
        rt._clean_branch_write(checked_version=version),
    ):
        if rt.header != head or store.read_header(run_id, *expected_target) != target:
            raise G2ConflictError("Saved proof changed during experimental Restore")
        root = store.put_revision(header)
        store.move_branch(run_id, branch_id, revision_id, root, expected=expected_head)
        store.read_header(run_id, revision_id, root)
    return {
        "revision_id": revision_id,
        "root": root,
        "sequence": 23,
        "target": expected_target,
    }


def audit_fax_w2_terminal_restore(store, run_id, branch_id, *, expected_head):
    """Independently replay Setup, 13 sport commands and the exact zero-step copy."""
    from beta_engine.experiment_gen2.l5audit import _open_verified_fax_w1_pilot

    return _open_verified_fax_w1_pilot(
        store, run_id, branch_id, expected_head, completion=True, publication=True,
        terminal_restore=True,
    )
