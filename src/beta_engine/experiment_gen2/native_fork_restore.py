"""Internal Restore to the migrated native fork's exact Saved base.

One verified Saved successor -> one immutable Restore revision, with the
actual stock draft identity in a v3 input anchor. The independent stock
safety-checkpoint and audit contracts are preserved; no pointer rewind, no
normal L5 authority, no Viewer change or live task routing. The old Saved
successor is independently replayed on every cold restored read.
"""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

from beta_engine.application.native_fork_runtime_reducer import tour_fingerprint
from beta_engine.domain.run_revisions import saved_revision_checkpoint_content_hash, saved_revision_content_hash
from beta_engine.experiment_gen2.l5store import (
    HEADER_L5, NATIVE_FORK_AUTHORITY, NATIVE_FORK_RESTORE, L5Store, digest_text,
)
from beta_engine.experiment_gen2.ledger import GENESIS, G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.native_fork_saved import (
    _ReadOnlyProofSink, _replay_first_saved, _require_current_saved, _require_new_identity,
)
from beta_engine.experiment_gen2.native_fork_staging import (
    _match_identities, _owned_fork_view, _put_record, _restore_scope,
)
from beta_engine.experiment_gen2.runtime_l2 import _fault
from beta_engine.infrastructure.db.native_fork_runtime_state import KEY, SAVED_SCHEMA, component

CHECKPOINT_SCHEMA = """
CREATE TABLE l5_native_fork_restore_checkpoint (
    checkpoint_id TEXT PRIMARY KEY NOT NULL, run_id TEXT NOT NULL,
    branch_id TEXT NOT NULL, restore_saved_revision_id TEXT UNIQUE NOT NULL,
    checkpoint_digest TEXT NOT NULL
)
"""


def _review(store, scope, parent, target_saved_head):
    base, _, prior, _ = parent
    head, _, _, _, _, migration_root = base
    origin = _restore_scope(head, store.get_json(scope["expected_root"]))
    if target_saved_head != head.revision_id:
        raise G2ConflictError("Native Restore target is not the pinned migrated Saved base")
    if prior["viewer_branch_id"] != origin["viewer_branch_id"]:
        raise G2ConflictError("Native Restore requires the exact unchanged Viewer Branch")
    return {
        "run_id": head.run_id, "branch_id": head.branch_id,
        "target_saved_revision_id": head.revision_id,
        "saved_head_revision_id": prior["saved_head"], "draft_version": prior["draft_version"],
        "current_viewer_branch_id": origin["viewer_branch_id"],
        "target_viewer_branch_id": origin["viewer_branch_id"],
        "can_restore": True, "blockers": [],
        "current_root": prior["saved_root"], "target_root": migration_root,
        "draft_id": origin["draft_id"],
    }


def preview_native_fork_restore(path, *, expected_current_head, expected_current_root,
                                target_saved_head, **scope):
    """Read-only preflight on the exact externally anchored current/target authority."""
    path = Path(path).resolve(strict=True)
    stat = path.stat()
    with closing(L5Store.inspection_reader(str(path), scope["run_id"], (stat.st_dev, stat.st_ino))) as store:
        store.db.execute("BEGIN")
        parent = _require_current_saved(store, scope, expected_current_head, expected_current_root)
        report = _review(store, scope, parent, target_saved_head)
        store.assert_same_file()
        return report


def _build_restore(sink, parent, review, *, restore_revision_id, checkpoint_id, audit_event_id,
                   sequence=3, migration_root=None):
    base, _, prior, previous = parent
    target, runtime, _, sources, _, target_root = base
    if migration_root is None:
        migration_root = target_root
    if any(not isinstance(value, str) or not value for value in (restore_revision_id, checkpoint_id, audit_event_id)):
        raise ValueError("Native Restore needs explicit fresh revision/checkpoint/audit IDs")
    if restore_revision_id in {target.revision_id, previous.revision_id}:
        raise G2ConflictError("Native Restore revision ID collides with Saved history")
    if audit_event_id == prior["audit_event"]["audit_event_id"]:
        raise G2ConflictError("Native Restore audit ID collides with prior Save")
    version = review["draft_version"]
    viewer = review["current_viewer_branch_id"]
    # Preserve the current Run-wide calendar/horizon; restore only target
    # Saved sporting authority. We explicitly do not switch the Viewer.
    payload = deepcopy({**target.payload, "content": {
        name: value for name, value in target.payload["content"].items() if name != KEY
    }})
    payload["run"]["run_calendar"] = deepcopy(previous.payload["run"]["run_calendar"])
    payload["run"]["timeline_end_season"] = previous.payload["run"]["timeline_end_season"]
    payload["run"]["viewer_branch_id"] = viewer
    payload["content"][KEY] = component(runtime)
    summary = {
        "kind": "branch_restore", "previous_head_revision_id": previous.revision_id,
        "target_saved_revision_id": target.revision_id, "previous_viewer_branch_id": viewer,
        "restored_viewer_branch_id": viewer,
    }
    details = {
        "revision_id": restore_revision_id, "run_id": target.run_id, "branch_id": target.branch_id,
        "sequence": previous.sequence + 1, "parent_revision_id": previous.revision_id,
        "kind": "branch_restore", "payload_schema_version": SAVED_SCHEMA, "change_summary": summary,
    }
    record = SimpleNamespace(**details, payload=payload,
                             content_hash=saved_revision_content_hash(**details, payload=payload))
    checkpoint = {
        "checkpoint_id": checkpoint_id, "run_id": target.run_id, "branch_id": target.branch_id,
        "saved_revision_id": previous.revision_id, "target_saved_revision_id": target.revision_id,
        "restore_saved_revision_id": restore_revision_id, "kind": "pre_restore_saved_revision",
        "draft_id": review["draft_id"], "draft_version": version, "viewer_branch_id": viewer,
    }
    checkpoint = {**checkpoint, "content_hash_algorithm": "sha256",
                  "content_hash": saved_revision_checkpoint_content_hash(**checkpoint)}
    audit = {
        "audit_event_id": audit_event_id, "run_id": target.run_id, "branch_id": target.branch_id,
        "saved_revision_id": restore_revision_id, "event_kind": "branch_restore", "payload": summary,
    }
    record_root = _put_record(sink, record)
    checkpoint_root = sink.put_blob(u_text(checkpoint))
    audit_root = sink.put_blob(u_text(audit))
    header = {
        "format": HEADER_L5, "authority": NATIVE_FORK_AUTHORITY, "kind": NATIVE_FORK_RESTORE,
        "run_id": target.run_id, "branch_id": target.branch_id, "sporting_branch_id": target.branch_id,
        "revision_id": restore_revision_id, "sequence": sequence, "parent_revision_id": previous.revision_id,
        "parent_root": prior["saved_root"], "payload_schema_version": SAVED_SCHEMA,
        "target_revision_id": target.revision_id, "target_root": target_root,
        "stock_sequence": record.sequence, "stock_content_hash": record.content_hash, "record_root": record_root,
        "checkpoint_id": checkpoint_id, "safety_checkpoint_root": checkpoint_root,
        "audit_event_id": audit_event_id, "audit_root": audit_root,
        "viewer_branch_id": viewer, "clean_draft_version": version + 1,
        "runtime_fingerprint": runtime.fingerprint, "checkpoint_fingerprint": runtime.checkpoint_fingerprint,
        "tour_fingerprint": tour_fingerprint(runtime, version + 1),
    }
    report = {
        "saved": True, "persisted": True, "playable": False, "saved_head": restore_revision_id,
        "saved_root": digest_text(u_text(header)), "migration_root": migration_root, "draft_link": GENESIS,
        "draft_version": version + 1, "previous_saved_head": previous.revision_id,
        "previous_saved_root": prior["saved_root"], "previous_matches": prior["matches"],
        "target_saved_head": target.revision_id, "target_root": target_root,
        "stock_sequence": record.sequence, "stock_content_hash": record.content_hash, "record_root": record_root,
        "safety_checkpoint": checkpoint, "safety_checkpoint_root": checkpoint_root,
        "audit_event": audit, "audit_root": audit_root, "viewer_branch_id": viewer,
        "runtime_fingerprint": runtime.fingerprint, "checkpoint_fingerprint": runtime.checkpoint_fingerprint,
        "tour_fingerprint": header["tour_fingerprint"],
        "matches": _match_identities(_owned_fork_view(runtime, sources.checkpoint)),
    }
    return header, report


def restore_native_fork_saved(path, *, expected_current_head, expected_current_root,
                              target_saved_head, expected_draft_version, expected_current_viewer_branch_id,
                              explicit_confirmation, restore_revision_id, checkpoint_id, audit_event_id, **scope):
    """Append one Restore and pre-Restore safety checkpoint atomically."""
    if explicit_confirmation is not True:
        raise ValueError("Native Restore requires explicit confirmation")
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        db = store.db
        db.execute("BEGIN IMMEDIATE")
        try:
            store.assert_same_file()
            parent = _require_current_saved(store, scope, expected_current_head, expected_current_root)
            review = _review(store, scope, parent, target_saved_head)
            if (type(expected_draft_version) is not int or expected_draft_version != review["draft_version"]
                    or expected_current_viewer_branch_id != review["current_viewer_branch_id"]):
                raise G2ConflictError("Native Restore review is stale")
            _require_new_identity(store, scope, restore_revision_id)
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='l5_native_fork_restore_checkpoint'").fetchone():
                raise G2IntegrityError("Native Saved store already has foreign Restore checkpoint authority")
            header, report = _build_restore(store, parent, review, restore_revision_id=restore_revision_id,
                                            checkpoint_id=checkpoint_id, audit_event_id=audit_event_id)
            db.execute(CHECKPOINT_SCHEMA)
            db.execute("INSERT INTO l5_native_fork_restore_checkpoint VALUES (?,?,?,?,?)",
                       (checkpoint_id, review["run_id"], review["branch_id"], restore_revision_id,
                        header["safety_checkpoint_root"]))
            db.execute("INSERT INTO l5_native_fork_audit VALUES (?,?,?,?,?)",
                       (audit_event_id, review["run_id"], review["branch_id"], restore_revision_id,
                        header["audit_root"]))
            root = store.put_revision(header)
            if root != report["saved_root"]:
                raise G2IntegrityError("Native restored header root differs")
            _fault("native_fork_restore_after_revision")
            store.move_branch(review["run_id"], review["branch_id"], restore_revision_id, root,
                              expected=(expected_current_head, expected_current_root))
            if store.read_header(review["run_id"], restore_revision_id, root) != header:
                raise G2IntegrityError("Native restored header changed before commit")
            _fault("native_fork_restore_before_commit")
            store.assert_same_file()
            db.execute("COMMIT")
            return report
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise


def _replay_restored(store, scope, expected_saved_head, expected_saved_root):
    """Prove the Restore node and its exact Save predecessor, even as ancestors."""
    db = store.db
    run_id, branch_id = scope["run_id"], scope["branch_id"]
    header = store.read_header(run_id, expected_saved_head, expected_saved_root)
    if (header.get("authority"), header.get("kind"), header.get("sequence"),
            header.get("branch_id"), header.get("sporting_branch_id")) != (
            NATIVE_FORK_AUTHORITY, NATIVE_FORK_RESTORE, 3, branch_id, branch_id):
        raise G2IntegrityError("Native restored revision has foreign lineage")
    _require_new_identity(store, scope, expected_saved_head)
    parent = _replay_first_saved(store, scope, header["parent_revision_id"], header["parent_root"])
    review = _review(store, scope, parent, header["target_revision_id"])
    observed, report = _build_restore(
        _ReadOnlyProofSink(store), parent, review, restore_revision_id=expected_saved_head,
        checkpoint_id=header["checkpoint_id"], audit_event_id=header["audit_event_id"])
    if observed != header or report["saved_root"] != expected_saved_root:
        raise G2IntegrityError("Native restored header differs from complete replay")
    audit = db.execute(
        "SELECT audit_event_id,run_id,branch_id,saved_revision_id,event_digest FROM l5_native_fork_audit "
        "WHERE saved_revision_id=?", (expected_saved_head,)).fetchall()
    checkpoints = db.execute(
        "SELECT checkpoint_id,run_id,branch_id,restore_saved_revision_id,checkpoint_digest "
        "FROM l5_native_fork_restore_checkpoint WHERE restore_saved_revision_id=?", (expected_saved_head,)).fetchall()
    if audit != [(header["audit_event_id"], run_id, branch_id, expected_saved_head, header["audit_root"])]:
        raise G2IntegrityError("Native restored audit row differs from bound audit")
    if checkpoints != [(header["checkpoint_id"], run_id, branch_id, expected_saved_head,
                        header["safety_checkpoint_root"])]:
        raise G2IntegrityError("Native Restore safety checkpoint differs from bound checkpoint")
    return header, report


def inspect_native_fork_restored(path, *, expected_saved_head, expected_saved_root, **scope):
    """Independently replay the prior Save and exact restored target/checkpoint."""
    path = Path(path).resolve(strict=True)
    stat = path.stat()
    with closing(L5Store.inspection_reader(str(path), scope["run_id"], (stat.st_dev, stat.st_ino))) as store:
        db = store.db
        db.execute("BEGIN")
        if store.branch_head(scope["run_id"], scope["branch_id"]) != (expected_saved_head, expected_saved_root):
            raise G2ConflictError("Native restored HEAD differs from external review anchor")
        if (db.execute("SELECT COUNT(*) FROM l5_branches").fetchone() != (1,)
                or db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() != (3,)
                or db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() != (0,)
                or db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() != (2,)
                or db.execute("SELECT COUNT(*) FROM l5_native_fork_restore_checkpoint").fetchone() != (1,)):
            raise G2IntegrityError("Native restored store contains foreign authority")
        _, report = _replay_restored(store, scope, expected_saved_head, expected_saved_root)
        store.assert_same_file()
        return report
