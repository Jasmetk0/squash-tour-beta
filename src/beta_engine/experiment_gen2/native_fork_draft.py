"""Internal one-command native fork Working Draft; no product routing.

The independently pinned input root authenticates the stock migration base.
The caller also pins the draft tail on cold reopen. Only exact confirmed
next-match requests may be journaled, and replay recomputes sporting authority
instead of trusting an entry's own hashes. The entire staged input set is
currently decoded on each open; this is intentionally a bounded experiment.
"""
from contextlib import closing
import json
from pathlib import Path

from beta_engine.application.calendar_tour_contracts import CalendarTourCommit
from beta_engine.application.native_fork_runtime_reducer import tour_fingerprint
from beta_engine.experiment_gen2.l5store import (
    HEADER_L5, NATIVE_FORK_AUTHORITY, NATIVE_FORK_MIGRATION, L5Store, digest_text,
)
from beta_engine.experiment_gen2.ledger import (
    GENESIS, G2ConflictError, G2IntegrityError, draft_link_of, sha, u_text,
)
from beta_engine.experiment_gen2.native_fork_staging import (
    _fork_command_inputs, _match_identities, _owned_fork_view, _prepare_next_match,
    _read_staged_records, _require_empty_staging,
)
from beta_engine.experiment_gen2.runtime_l2 import _fault
from beta_engine.infrastructure.db.native_fork_runtime_state import commit_prepared

DRAFT_SCHEMA = "g2.l5.native_fork_confirmed_draft.v1"


def _base_and_staged(store, scope):
    """Authenticate the staged records once within the caller's transaction."""
    head, records, manifest = _read_staged_records(store, **scope)
    current, version, sources = _fork_command_inputs(head, records, manifest)
    # This is a typed migration boundary, not a replacement stock revision
    # or the ordinary global L5 summary/manifest authority.
    header = {
        "format": HEADER_L5, "authority": NATIVE_FORK_AUTHORITY,
        "kind": NATIVE_FORK_MIGRATION, "run_id": head.run_id,
        "branch_id": head.branch_id, "sporting_branch_id": head.branch_id,
        "revision_id": head.revision_id, "sequence": 1,
        "parent_revision_id": None, "parent_root": None,
        "payload_schema_version": head.payload_schema_version,
        "staged_root": scope["expected_root"], "source_content_hash": head.content_hash,
        "clean_draft_version": version, "runtime_fingerprint": current.fingerprint,
        "checkpoint_fingerprint": current.checkpoint_fingerprint,
        "tour_fingerprint": tour_fingerprint(current, version),
    }
    base = head, current, version, sources, header, digest_text(u_text(header))
    return base, records, manifest


def _base(store, scope):
    base, _, _ = _base_and_staged(store, scope)
    return base


def _verified_base(store, scope):
    base = _base(store, scope)
    head, _, _, _, header, root = base
    bound = store.branch_head(head.run_id, head.branch_id)
    if bound != (head.revision_id, root):
        raise G2IntegrityError("Native migration HEAD differs from externally anchored inputs")
    if store.read_header(head.run_id, head.revision_id, root) != header:
        raise G2IntegrityError("Native migration header differs from anchored inputs")
    # This first slice owns precisely one isolated pointer and one boundary.
    if (store.db.execute("SELECT COUNT(*) FROM l5_branches").fetchone() != (1,)
            or store.db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() != (1,)
            or store.db.execute("SELECT 1 FROM l5_drafts WHERE branch_id != ? LIMIT 1",
                                (head.branch_id,)).fetchone()):
        raise G2IntegrityError("Native draft store contains foreign authority")
    return base


def _confirmed(base, request, *, prepare=_prepare_next_match):
    head, current, version, sources, _, _ = base
    preview, candidate, result, matches = prepare(
        head, current, version, sources, request.command)
    if preview["preview_fingerprint"] != request.expected_preview_fingerprint:
        raise G2ConflictError("Confirmed preview differs from current reviewed sporting input")
    signed = commit_prepared(current, candidate, request, result, version)
    # Confirmation must append exactly one stock receipt and journal entry;
    # all previously accepted sporting matches remain immutable.
    if (signed.journal[:-1] != current.journal
            or signed.tour.receipts[:-1] != current.tour.receipts
            or signed.journal[-1].draft_version_before != version
            or not request.matches_request(signed.journal[-1].request)
            or signed.journal[-1].result != result
            or signed.tour.receipts[-1].command_id != request.command.command_id
            or not request.matches_request(signed.tour.receipts[-1].request)
            or signed.tour.receipts[-1].result != result
            or signed.model_copy(update={
                "journal": current.journal,
                "tour": signed.tour.model_copy(update={"receipts": current.tour.receipts}),
            }).fingerprint != candidate.fingerprint
            or _match_identities(_owned_fork_view(signed, sources.checkpoint)) != matches):
        raise G2IntegrityError("Native confirmation differs from one exact appended receipt/journal")
    return {
        "schema_version": DRAFT_SCHEMA, "request": request.model_dump(mode="json"),
        "result": result, "draft_version_before": version,
        "runtime_fingerprint": signed.fingerprint,
        "checkpoint_fingerprint": signed.checkpoint_fingerprint,
        "tour_fingerprint": tour_fingerprint(signed, version + 1),
        "matches": matches,
    }, signed


def _row(store, base, *, expected_tail, retry=False, prepare=_prepare_next_match):
    head, _, _, _, _, root = base
    rows = store.db.execute(
        "SELECT seq, base_root, parent_link, link, body FROM l5_drafts "
        "WHERE branch_id=? ORDER BY seq", (head.branch_id,)).fetchall()
    if not rows:
        if expected_tail != GENESIS:
            raise G2ConflictError("Native draft tail differs from external review anchor")
        return GENESIS, None, None
    if len(rows) != 1:
        raise G2IntegrityError("Native draft supports exactly one pending command")
    seq, base_root, parent, link, raw = rows[0]
    raw = raw.decode("utf-8") if isinstance(raw, bytes) else raw
    if ((seq, base_root, parent) != (1, root, GENESIS)
            or draft_link_of(head.run_id, head.branch_id, root, GENESIS, 1, sha(raw)) != link):
        raise G2IntegrityError("Native draft journal does not authenticate against migration HEAD")
    if expected_tail != link and not (retry and expected_tail == GENESIS):
        raise G2ConflictError("Native draft tail differs from external review anchor")
    event = json.loads(raw)
    if not isinstance(event, dict) or u_text(event) != raw or event.get("schema_version") != DRAFT_SCHEMA:
        raise G2IntegrityError("Native draft journal is not canonical")
    request = CalendarTourCommit.model_validate_json(u_text(event["request"]))
    observed, signed = _confirmed(base, request, prepare=prepare)
    if observed != event or u_text(observed) != raw:
        raise G2IntegrityError("Native draft differs from confirmed sporting replay")
    return link, event, signed


def _report(base, tail, event):
    head, current, version, sources, _, root = base
    return {
        "playable": False, "persisted": event is not None, "saved": event is None,
        "saved_head": head.revision_id, "migration_root": root, "draft_link": tail,
        "draft_version": version + (event is not None),
        "runtime_fingerprint": event["runtime_fingerprint"] if event else current.fingerprint,
        "checkpoint_fingerprint": event["checkpoint_fingerprint"] if event else current.checkpoint_fingerprint,
        "tour_fingerprint": event["tour_fingerprint"] if event else tour_fingerprint(current, version),
        "matches": event["matches"] if event else _match_identities(_owned_fork_view(current, sources.checkpoint)),
        "result": event["result"] if event else None,
    }


def activate_native_fork_draft(path, **scope):
    """Explicitly activate a disposable EMPTY staged copy using its pinned root."""
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        db = store.db
        db.execute("BEGIN IMMEDIATE")
        try:
            store.assert_same_file()
            _require_empty_staging(store)
            base = _base(store, scope)
            head, _, _, _, header, root = base
            if store.put_revision(header) != root:
                raise G2IntegrityError("Native migration root differs")
            store.move_branch(head.run_id, head.branch_id, head.revision_id, root)
            _fault("native_fork_activate_before_commit")
            report = _report(base, GENESIS, None)
            store.assert_same_file()
            db.execute("COMMIT")
            return report
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise


def inspect_native_fork_draft(path, *, expected_tail, **scope):
    """Cold, read-only replay; a rehashed pointer or tail cannot appoint authority."""
    path = Path(path).resolve(strict=True)
    stat = path.stat()
    with closing(L5Store.inspection_reader(str(path), scope["run_id"], (stat.st_dev, stat.st_ino))) as store:
        store.db.execute("BEGIN")
        base = _verified_base(store, scope)
        tail, event, _ = _row(store, base, expected_tail=expected_tail)
        report = _report(base, tail, event)
        store.assert_same_file()
        return report


def execute_native_fork_draft(path, request_json, *, expected_tail, **scope):
    """Confirm and persist exactly one command; no Saved HEAD movement.

    A second different command needs a later Save boundary. Exact retries are
    idempotent even when the response was lost (caller still has GENESIS).
    """
    request = CalendarTourCommit.model_validate_json(request_json)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        db = store.db
        db.execute("BEGIN IMMEDIATE")
        try:
            store.assert_same_file()
            base = _verified_base(store, scope)
            head, _, _, _, _, root = base
            tail, existing, _ = _row(store, base, expected_tail=expected_tail, retry=True)
            if existing is not None:
                if expected_tail in (GENESIS, tail) and request.matches_request(existing["request"]):
                    report = _report(base, tail, existing)
                    store.assert_same_file()
                    db.execute("COMMIT")
                    return report
                raise G2ConflictError("Native pending command conflicts; Save the reviewed draft first")
            if expected_tail != GENESIS or tail != expected_tail:
                raise G2ConflictError("Native draft tail differs from external review anchor")
            event, _ = _confirmed(base, request)
            raw = u_text(event)
            link = draft_link_of(head.run_id, head.branch_id, root, tail, 1, sha(raw))
            # HEAD/tail were verified under this same immediate transaction;
            # no second writer can slip between proof and append.
            db.execute("INSERT INTO l5_drafts VALUES (?,?,?,?,?,?)",
                       (head.branch_id, 1, root, tail, link, raw.encode("utf-8")))
            _fault("native_fork_draft_before_commit")
            report = _report(base, link, event)
            store.assert_same_file()
            db.execute("COMMIT")
            return report
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
