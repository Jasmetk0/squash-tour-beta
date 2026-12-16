"""Internal repeatable next-match/Save continuation after a verified Restore.

This reader accepts only the v3 native migration -> first Saved -> Restore
prefix already proved independently, followed by any number of same-owner
native Saved successors; no ordinary L5 decoder, no extra Restore targets or
product HTTP authority. Every open independently replays the chain from the
external input anchor. The current external HEAD/root and reviewed tail are
mandatory; neither row hashes nor a local cache grant sporting authority.
"""
from contextlib import closing
from pathlib import Path

from beta_engine.application.calendar_tour_service import CalendarTourCommand, CalendarTourCommit
from beta_engine.experiment_gen2.l5store import (
    NATIVE_FORK_AUTHORITY, NATIVE_FORK_SAVED, NATIVE_FORK_RESTORE, L5Store,
)
from beta_engine.experiment_gen2.ledger import (
    GENESIS, G2ConflictError, G2IntegrityError, draft_link_of, sha, u_text,
)
from beta_engine.experiment_gen2.native_fork_draft import _confirmed, _report, _row
from beta_engine.experiment_gen2.native_fork_restore import _replay_restored
from beta_engine.experiment_gen2.native_fork_saved import (
    _ReadOnlyProofSink, _build_saved, _require_new_identity, _stock_record,
)
from beta_engine.experiment_gen2.native_fork_staging import (
    _fork_command_inputs, _get_record, _prepare_next_match, _read_staged_records,
)
from beta_engine.experiment_gen2.runtime_l2 import _fault


def _state(record, header, report, records, manifest):
    # Re-bind each individual command's exact Saved record/calendar and
    # prospective source; do not keep the initial migration draft version.
    runtime, version, sources = _fork_command_inputs(
        record, records, {**manifest, "clean_draft_version": report["draft_version"]})
    if runtime.fingerprint != report["runtime_fingerprint"]:
        raise G2IntegrityError("Native chain runtime differs from independently replayed Saved record")
    return record, runtime, version, sources, header, report["saved_root"]


def _chain(store, scope, expected_current_head, expected_current_root):
    db = store.db
    run_id, branch = scope["run_id"], scope["branch_id"]
    if store.branch_head(run_id, branch) != (expected_current_head, expected_current_root):
        raise G2ConflictError("Native chain HEAD differs from external review anchor")
    rid, root = expected_current_head, expected_current_root
    nodes, seen = [], set()
    tip_sequence = None
    while True:
        if rid in seen:
            raise G2IntegrityError("Native chain contains a cycle")
        seen.add(rid)
        header = store.read_header(run_id, rid, root)
        sequence = header.get("sequence")
        if (header.get("authority"), header.get("branch_id"), header.get("sporting_branch_id")) != (
                NATIVE_FORK_AUTHORITY, branch, branch) or type(sequence) is not int:
            raise G2IntegrityError("Native chain has foreign sporting/sequence identity")
        if tip_sequence is None:
            tip_sequence = sequence
        if sequence != tip_sequence - len(nodes):
            raise G2IntegrityError("Native chain sequence is discontinuous")
        if header.get("kind") == NATIVE_FORK_RESTORE and sequence == 3:
            break
        if header.get("kind") != NATIVE_FORK_SAVED or sequence < 4:
            raise G2IntegrityError("Native continuation needs the independently verified Restore prefix")
        nodes.append((rid, root, header))
        rid, root = header["parent_revision_id"], header["parent_root"]
    restored_header, report = _replay_restored(store, scope, rid, root)
    migration_root = report["migration_root"]
    # Preserve proof of each historical Saved state, not just the current tip.
    if (db.execute("SELECT COUNT(*) FROM l5_branches").fetchone() != (1,)
            or db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() != (tip_sequence,)
            or db.execute("SELECT COUNT(*) FROM l5_native_fork_audit").fetchone() != (tip_sequence - 1,)
            or db.execute("SELECT COUNT(*) FROM l5_native_fork_restore_checkpoint").fetchone() != (1,)
            or db.execute("SELECT 1 FROM l5_drafts WHERE branch_id != ? LIMIT 1", (branch,)).fetchone()):
        raise G2IntegrityError("Native chain contains foreign revisions, audit, checkpoint or draft authority")
    _, records, manifest = _read_staged_records(store, **scope)
    record = _get_record(store, report["record_root"])
    state = _state(record, restored_header, report, records, manifest)
    for rid, root, header in reversed(nodes):
        previous, _, _, _, _, parent_root = state
        if (header["parent_revision_id"], header["parent_root"]) != (previous.revision_id, parent_root):
            raise G2IntegrityError("Native continuation Saved parent differs from replayed tip")
        _require_new_identity(store, scope, rid)
        event = store.get_json(header["confirmed_step"])
        request = CalendarTourCommit.model_validate_json(u_text(event["request"]))
        observed, signed = _confirmed(state, request)
        if observed != event:
            raise G2IntegrityError("Native continuation Saved command differs from sporting replay")
        tail = draft_link_of(run_id, branch, parent_root, GENESIS, 1, sha(u_text(event)))
        if tail != header["confirmed_draft_link"]:
            raise G2IntegrityError("Native continuation Saved draft link differs from replay")
        expected, report = _build_saved(
            _ReadOnlyProofSink(store), state, observed, signed, revision_id=rid,
            audit_event_id=header["audit_event_id"], tail=tail, viewer=header["viewer_branch_id"],
            migration_root=migration_root)
        if expected != header or report["saved_root"] != root:
            raise G2IntegrityError("Native continuation Saved header differs from complete replay")
        rows = db.execute(
            "SELECT audit_event_id,run_id,branch_id,saved_revision_id,event_digest FROM l5_native_fork_audit "
            "WHERE saved_revision_id=?", (rid,)).fetchall()
        if rows != [(header["audit_event_id"], run_id, branch, rid, header["audit_root"])]:
            raise G2IntegrityError("Native continuation audit differs from bound audit")
        record = _stock_record(state, signed, revision_id=rid,
                               expected_viewer_branch_id=header["viewer_branch_id"], event=observed)
        state = _state(record, header, report, records, manifest)
    return state, report


def _draft_report(state, report, tail, event):
    if event is None:
        return {**report, "verified_revisions": state[4]["sequence"]}
    return {**_report(state, tail, event), "saved_root": state[5],
            "migration_root": report["migration_root"], "verified_revisions": state[4]["sequence"]}


def _reader(path, scope):
    path = Path(path).resolve(strict=True)
    stat = path.stat()
    return L5Store.inspection_reader(str(path), scope["run_id"], (stat.st_dev, stat.st_ino))


def inspect_native_chain(path, *, expected_current_head, expected_current_root, expected_tail, **scope):
    with closing(_reader(path, scope)) as store:
        store.db.execute("BEGIN")
        state, report = _chain(store, scope, expected_current_head, expected_current_root)
        tail, event, _ = _row(store, state, expected_tail=expected_tail)
        store.assert_same_file()
        return _draft_report(state, report, tail, event)


def prepare_native_chain_next_match(path, command_json, *, expected_current_head, expected_current_root, **scope):
    command = CalendarTourCommand.model_validate_json(command_json)
    with closing(_reader(path, scope)) as store:
        store.db.execute("BEGIN")
        state, report = _chain(store, scope, expected_current_head, expected_current_root)
        _row(store, state, expected_tail=GENESIS)
        previous, current, version, sources, _, _ = state
        preview, candidate, result, matches = _prepare_next_match(previous, current, version, sources, command)
        store.assert_same_file()
        return {"playable": False, "persisted": False, "saved_head": previous.revision_id,
                "saved_root": report["saved_root"], "clean_draft_version": version, "preview": preview,
                "result": result, "candidate_checkpoint_fingerprint": candidate.checkpoint_fingerprint,
                "candidate_runtime_fingerprint": candidate.fingerprint, "matches": matches}


def execute_native_chain_next_match(path, request_json, *, expected_current_head, expected_current_root,
                                    expected_tail, **scope):
    request = CalendarTourCommit.model_validate_json(request_json)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        db = store.db
        db.execute("BEGIN IMMEDIATE")
        try:
            store.assert_same_file()
            state, report = _chain(store, scope, expected_current_head, expected_current_root)
            previous, _, _, _, _, parent_root = state
            tail, existing, _ = _row(store, state, expected_tail=expected_tail, retry=True)
            if existing is not None:
                if existing["request"] != request.model_dump(mode="json"):
                    raise G2ConflictError("Native continuation pending command conflicts")
                output = _draft_report(state, report, tail, existing)
                db.execute("COMMIT")
                return output
            event, _ = _confirmed(state, request)
            raw = u_text(event)
            link = draft_link_of(previous.run_id, previous.branch_id, parent_root, GENESIS, 1, sha(raw))
            db.execute("INSERT INTO l5_drafts VALUES (?,?,?,?,?,?)",
                       (previous.branch_id, 1, parent_root, GENESIS, link, raw.encode("utf-8")))
            _fault("native_chain_draft_before_commit")
            store.assert_same_file()
            output = _draft_report(state, report, link, event)
            db.execute("COMMIT")
            return output
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise


def save_native_chain_draft(path, *, expected_current_head, expected_current_root, expected_tail,
                            expected_draft_version, expected_tour_fingerprint, expected_viewer_branch_id,
                            revision_id, audit_event_id, **scope):
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        db = store.db
        db.execute("BEGIN IMMEDIATE")
        try:
            store.assert_same_file()
            state, prior = _chain(store, scope, expected_current_head, expected_current_root)
            previous, _, version, _, _, parent_root = state
            tail, event, signed = _row(store, state, expected_tail=expected_tail)
            if event is None:
                raise G2ConflictError("Native continuation Save requires a confirmed Working Draft")
            if (type(expected_draft_version) is not int or expected_draft_version != version + 1
                    or expected_tour_fingerprint != event["tour_fingerprint"]):
                raise G2ConflictError("Native continuation Save review is stale")
            _require_new_identity(store, scope, revision_id)
            if store.revision_root(revision_id) is not None:
                raise G2ConflictError("Native continuation Save revision ID is already in history")
            if db.execute("SELECT 1 FROM l5_native_fork_audit WHERE audit_event_id=?", (audit_event_id,)).fetchone():
                raise G2ConflictError("Native continuation Save audit ID is already in history")
            header, report = _build_saved(
                store, state, event, signed, revision_id=revision_id, audit_event_id=audit_event_id,
                tail=tail, viewer=expected_viewer_branch_id, migration_root=prior["migration_root"])
            db.execute("INSERT INTO l5_native_fork_audit VALUES (?,?,?,?,?)",
                       (audit_event_id, previous.run_id, previous.branch_id, revision_id, header["audit_root"]))
            root = store.put_revision(header)
            if root != report["saved_root"]:
                raise G2IntegrityError("Native continuation Saved header root differs")
            store.move_branch(previous.run_id, previous.branch_id, revision_id, root,
                              expected=(previous.revision_id, parent_root))
            deleted = db.execute(
                "DELETE FROM l5_drafts WHERE branch_id=? AND seq=1 AND base_root=? AND parent_link=? AND link=?",
                (previous.branch_id, parent_root, GENESIS, tail))
            if deleted.rowcount != 1:
                raise G2ConflictError("Native continuation draft changed before Save")
            _fault("native_chain_save_before_commit")
            store.assert_same_file()
            db.execute("COMMIT")
            return {**report, "verified_revisions": header["sequence"]}
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
