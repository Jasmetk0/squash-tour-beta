"""Internal one-Save native fork acceptance, not ordinary L5 or product routing.

The independently pinned input bundle, exact reviewed draft tail/version/Tour
and one confirmed event are the only source of new sporting authority. The
first Saved successor is reconstructed using the stock Saved envelope and
content-hash contract. The native audit is a separately bound immutable
content-addressed event, indexed under the same atomic transaction. Cold
replay never installs an ordinary L5 K-26 audited anchor or trusts stored
fingerprints as sporting proof.
"""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

from beta_engine.application.calendar_tour_contracts import CalendarTourCommit
from beta_engine.application.native_fork_runtime_reducer import tour_fingerprint
from beta_engine.domain.run_revisions import saved_revision_content_hash
from beta_engine.experiment_gen2.l5store import (
    HEADER_L5, NATIVE_FORK_AUTHORITY, NATIVE_FORK_SAVED, L5Store, digest_text,
)
from beta_engine.experiment_gen2.ledger import (
    GENESIS, G2ConflictError, G2IntegrityError, draft_link_of, sha, u_text,
)
from beta_engine.experiment_gen2.native_fork_draft import _base, _confirmed, _row, _verified_base
from beta_engine.experiment_gen2.native_fork_staging import _put_record
from beta_engine.experiment_gen2.runtime_l2 import _fault
from beta_engine.infrastructure.db.native_fork_runtime_state import KEY, SAVED_SCHEMA, component

STOCK_KIND = "native_fork_save"
AUDIT_TABLE = "l5_native_fork_audit"
AUDIT_SCHEMA = """
CREATE TABLE IF NOT EXISTS l5_native_fork_audit (
    audit_event_id TEXT PRIMARY KEY NOT NULL, run_id TEXT NOT NULL,
    branch_id TEXT NOT NULL, saved_revision_id TEXT UNIQUE NOT NULL,
    event_digest TEXT NOT NULL
)
"""


class _ReadOnlyProofSink:
    """Rebuild the exact physical envelope without persisting any proof bytes."""

    def __init__(self, store):
        self.store = store

    def put_blob(self, text):
        digest = digest_text(text)
        if self.store.get_blob(digest) != text:
            raise G2IntegrityError("Native Saved blob differs from replay")
        return digest


def _stock_record(base, signed, *, revision_id, expected_viewer_branch_id, event):
    head, _, version, _, _, _ = base
    if not isinstance(revision_id, str) or not revision_id or revision_id == head.revision_id:
        raise ValueError("Native Save needs a fresh revision ID")
    # This bounded slice does not support a Viewer change, or a staged branch
    # whose recorded Viewer differs from the intended unchanged Viewer.
    viewer = head.payload["run"].get("viewer_branch_id")
    if not isinstance(viewer, str) or not viewer or viewer != expected_viewer_branch_id:
        raise G2ConflictError("Native Save requires the exact unchanged Saved Viewer Branch")
    payload = deepcopy({
        **head.payload,
        "content": {name: value for name, value in head.payload["content"].items() if name != KEY},
    })
    payload["content"][KEY] = component(signed)
    details = {
        "revision_id": revision_id, "run_id": head.run_id, "branch_id": head.branch_id,
        # The stock hash uses the original stock sequence, NOT L5 sequence 2.
        "sequence": head.sequence + 1, "parent_revision_id": head.revision_id,
        "kind": STOCK_KIND, "payload_schema_version": SAVED_SCHEMA,
        "change_summary": {
            "kind": STOCK_KIND, "runtime_fingerprint": signed.fingerprint,
            "input_draft_version": version + 1,
            "input_tour_fingerprint": event["tour_fingerprint"],
        },
    }
    return SimpleNamespace(**details, payload=payload,
                           content_hash=saved_revision_content_hash(**details, payload=payload))


def _build_saved(sink, base, event, signed, *, revision_id, audit_event_id, tail, viewer, migration_root=None):
    head, _, version, _, parent_header, parent_root = base
    if migration_root is None:
        migration_root = parent_root
    if not isinstance(audit_event_id, str) or not audit_event_id:
        raise ValueError("Native Save needs an explicit audit event ID")
    record = _stock_record(base, signed, revision_id=revision_id,
                           expected_viewer_branch_id=viewer, event=event)
    audit = {
        "audit_event_id": audit_event_id, "run_id": head.run_id, "branch_id": head.branch_id,
        "saved_revision_id": revision_id, "event_kind": STOCK_KIND, "payload": record.change_summary,
    }
    # Store canonical immutable sporting evidence, full Saved envelope in
    # existing deduplicated physical parts, and the separate audit event.
    step = sink.put_blob(u_text(event))
    record_root = _put_record(sink, record)
    audit_root = sink.put_blob(u_text(audit))
    header = {
        "format": HEADER_L5, "authority": NATIVE_FORK_AUTHORITY, "kind": NATIVE_FORK_SAVED,
        "run_id": head.run_id, "branch_id": head.branch_id, "sporting_branch_id": head.branch_id,
        "revision_id": revision_id, "sequence": parent_header["sequence"] + 1, "parent_revision_id": head.revision_id,
        "parent_root": parent_root, "payload_schema_version": SAVED_SCHEMA,
        "stock_sequence": record.sequence, "stock_content_hash": record.content_hash,
        "record_root": record_root, "confirmed_step": step, "confirmed_draft_link": tail,
        "audit_root": audit_root, "audit_event_id": audit_event_id,
        "viewer_branch_id": viewer, "clean_draft_version": version + 2,
        "runtime_fingerprint": signed.fingerprint, "checkpoint_fingerprint": signed.checkpoint_fingerprint,
        "tour_fingerprint": tour_fingerprint(signed, version + 2),
    }
    report = {
        "playable": False, "saved": True, "persisted": True,
        "saved_head": revision_id, "saved_root": digest_text(u_text(header)),
        "migration_root": migration_root, "draft_link": GENESIS, "draft_version": version + 2,
        "stock_sequence": record.sequence, "stock_content_hash": record.content_hash,
        "record_root": record_root, "audit_event": audit, "audit_root": audit_root,
        "runtime_fingerprint": signed.fingerprint, "checkpoint_fingerprint": signed.checkpoint_fingerprint,
        "tour_fingerprint": header["tour_fingerprint"], "matches": event["matches"],
        "viewer_branch_id": viewer,
    }
    return header, report


def _require_new_identity(store, scope, revision_id):
    # The migration-relative table omits pre-migration ancestry; don't let a
    # new Saved revision reuse any of the explicitly staged historic IDs.
    if revision_id in store.get_json(scope["expected_root"])["records"]:
        raise G2ConflictError("Native Save revision ID collides with staged history")


def save_native_fork_draft(path, *, expected_tail, expected_draft_version,
                          expected_tour_fingerprint, expected_viewer_branch_id,
                          revision_id, audit_event_id, **scope):
    """Atomically publish the first confirmed native Saved successor + audit."""
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        db = store.db
        db.execute("BEGIN IMMEDIATE")
        try:
            store.assert_same_file()
            base = _verified_base(store, scope)
            head, _, version, _, _, migration_root = base
            tail, event, signed = _row(store, base, expected_tail=expected_tail)
            if event is None:
                raise G2ConflictError("Native Save requires a confirmed Working Draft")
            if type(expected_draft_version) is not int or expected_draft_version != version + 1:
                raise G2ConflictError("Native Save draft version is stale")
            if expected_tour_fingerprint != event["tour_fingerprint"]:
                raise G2ConflictError("Native Save Tour fingerprint is stale")
            _require_new_identity(store, scope, revision_id)
            # All content-addressed blobs, audit table/row, revision/pointer
            # and draft deletion participate in this same writer transaction.
            header, report = _build_saved(store, base, event, signed, revision_id=revision_id,
                                           audit_event_id=audit_event_id, tail=tail,
                                           viewer=expected_viewer_branch_id)
            _fault("native_fork_save_after_blobs")
            db.execute(AUDIT_SCHEMA)
            if db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() != (0,):
                raise G2IntegrityError("Native draft has foreign audit authority")
            db.execute("INSERT INTO l5_native_fork_audit VALUES (?,?,?,?,?)",
                       (audit_event_id, head.run_id, head.branch_id, revision_id, header["audit_root"]))
            root = store.put_revision(header)
            if root != report["saved_root"]:
                raise G2IntegrityError("Native Saved header root differs")
            _fault("native_fork_save_after_revision")
            store.move_branch(head.run_id, head.branch_id, revision_id, root,
                              expected=(head.revision_id, migration_root))
            deleted = db.execute(
                "DELETE FROM l5_drafts WHERE branch_id=? AND seq=1 AND base_root=? AND parent_link=? AND link=?",
                (head.branch_id, migration_root, GENESIS, tail))
            if deleted.rowcount != 1:
                raise G2ConflictError("Native Working Draft tail changed before Save")
            if store.read_header(head.run_id, revision_id, root) != header:
                raise G2IntegrityError("Native Saved header changed before commit")
            _fault("native_fork_save_before_commit")
            store.assert_same_file()
            db.execute("COMMIT")
            return report
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise


def _replay_first_saved(store, scope, expected_saved_head, expected_saved_root):
    """Authenticate and replay the first child, also when it is a Restore ancestor."""
    db = store.db
    base = _base(store, scope)
    head, _, _, _, migration_header, migration_root = base
    if store.read_header(head.run_id, head.revision_id, migration_root) != migration_header:
        raise G2IntegrityError("Native Saved base differs from pinned inputs")
    header = store.read_header(head.run_id, expected_saved_head, expected_saved_root)
    if (header.get("authority"), header.get("kind"), header.get("sequence"),
            header.get("parent_revision_id"), header.get("parent_root")) != (
            NATIVE_FORK_AUTHORITY, NATIVE_FORK_SAVED, 2, head.revision_id, migration_root):
        raise G2IntegrityError("Native Saved successor has a foreign lineage")
    _require_new_identity(store, scope, expected_saved_head)
    event = store.get_json(header["confirmed_step"])
    request = CalendarTourCommit.model_validate_json(u_text(event["request"]))
    observed, signed = _confirmed(base, request)
    raw = u_text(event)
    if observed != event or u_text(observed) != raw:
        raise G2IntegrityError("Native Saved step differs from confirmed sporting replay")
    tail = draft_link_of(head.run_id, head.branch_id, migration_root, GENESIS, 1, sha(raw))
    if tail != header["confirmed_draft_link"]:
        raise G2IntegrityError("Native Saved step differs from confirmed draft link")
    observed_header, report = _build_saved(
        _ReadOnlyProofSink(store), base, observed, signed, revision_id=expected_saved_head,
        audit_event_id=header["audit_event_id"], tail=tail, viewer=header["viewer_branch_id"])
    if observed_header != header or report["saved_root"] != expected_saved_root:
        raise G2IntegrityError("Native Saved header differs from complete sporting replay")
    audit_rows = db.execute(
        "SELECT audit_event_id,run_id,branch_id,saved_revision_id,event_digest FROM l5_native_fork_audit "
        "WHERE saved_revision_id=?", (expected_saved_head,)
    ).fetchall()
    if audit_rows != [(header["audit_event_id"], head.run_id, head.branch_id,
                       expected_saved_head, header["audit_root"])]:
        raise G2IntegrityError("Native Saved audit row differs from bound audit")
    record = _stock_record(base, signed, revision_id=expected_saved_head,
                           expected_viewer_branch_id=header["viewer_branch_id"], event=observed)
    return base, header, report, record


def _require_current_saved(store, scope, expected_saved_head, expected_saved_root):
    if store.branch_head(scope["run_id"], scope["branch_id"]) != (expected_saved_head, expected_saved_root):
        raise G2ConflictError("Native Saved HEAD differs from external review anchor")
    db = store.db
    if (db.execute("SELECT COUNT(*) FROM l5_branches").fetchone() != (1,)
            or db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() != (2,)
            or db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() != (0,)
            or db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() != (1,)):
        raise G2IntegrityError("Native Saved store has a foreign pointer, revision, audit or pending draft")
    return _replay_first_saved(store, scope, expected_saved_head, expected_saved_root)


def inspect_native_fork_saved(path, *, expected_saved_head, expected_saved_root, **scope):
    """Cold, read-only re-execution of the one committed step from the pinned base."""
    path = Path(path).resolve(strict=True)
    stat = path.stat()
    with closing(L5Store.inspection_reader(str(path), scope["run_id"], (stat.st_dev, stat.st_ino))) as store:
        store.db.execute("BEGIN")
        _, _, report, _ = _require_current_saved(store, scope, expected_saved_head, expected_saved_root)
        store.assert_same_file()
        return report
