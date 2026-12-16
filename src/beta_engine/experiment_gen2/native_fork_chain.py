"""Internal repeatable native next-match, Save and Restore lineage.

All nodes descend from an independently pinned v3 stock input boundary.
Every immutable Save or Restore is rederived oldest-first; Restore may
only select a verified, reachable, same-owner earlier Saved node. The
current externally reviewed HEAD/root and pending tail are mandatory.
No ordinary L5 decoder, product HTTP, Viewer switch or source epoch change.
"""
from contextlib import closing
from functools import partial
import json
from pathlib import Path
import os

from beta_engine.application.calendar_tour_service import CalendarTourCommand, CalendarTourCommit
from beta_engine.application.native_fork_runtime_reducer import prepare_command
from beta_engine.domain.players.calendar_native_competition import terminal_players
from beta_engine.experiment_gen2.l5store import (
    NATIVE_FORK_AUTHORITY, NATIVE_FORK_MIGRATION, NATIVE_FORK_SAVED, NATIVE_FORK_RESTORE, L5Store, digest_text,
)
from beta_engine.experiment_gen2.ledger import (
    GENESIS, G2ConflictError, G2IntegrityError, draft_link_of, sha, u_text,
)
from beta_engine.experiment_gen2.native_fork_draft import DRAFT_SCHEMA, _base_and_staged, _confirmed, _report, _row
from beta_engine.experiment_gen2.native_fork_restore import CHECKPOINT_SCHEMA, _build_restore
from beta_engine.experiment_gen2.native_fork_saved import (
    AUDIT_SCHEMA, _ReadOnlyProofSink, _build_saved, _require_new_identity,
)
from beta_engine.experiment_gen2.native_fork_staging import (
    _fork_command_inputs, _get_record, _match_identities, _owned_fork_view, _walkover_evidence,
    _restore_scope, _withdrawal_evidence,
)
from beta_engine.experiment_gen2.runtime_l2 import _fault


def _prepare_reviewed_command(head, current, version, sources, command, *, is_saved=True):
    if command.action not in {"next-match", "next-slot", "confirm-result", "transition", "season-transition",
                              "withdraw-group"}:
        raise ValueError("Native chain command is outside the reviewed sporting scope")
    before = _owned_fork_view(current, sources.checkpoint)
    preview, candidate, result = prepare_command(
        current, command, sources, saved_head=head.revision_id, draft_version=version, is_saved=is_saved)
    if (candidate.run_id, candidate.branch_id, candidate.baseline, candidate.root_saved_revision_id,
            candidate.journal) != (current.run_id, current.branch_id, current.baseline,
                                   current.root_saved_revision_id, current.journal):
        raise G2IntegrityError("Prepared candidate changed immutable fork identity or journal")
    after = _owned_fork_view(candidate, sources.checkpoint)
    old, new = _match_identities(before), _match_identities(after)
    old_wo, new_wo = _walkover_evidence(before), _walkover_evidence(after)
    old_withdrawals, new_withdrawals = (
        {(w.branch_id, w.command_id): w for w in _withdrawal_evidence(view)}
        for view in (before, after))
    if command.action == "withdraw-group":
        key = (head.branch_id, command.command_id)
        withdrawal = new_withdrawals.get(key)
        # One stock-audited administrative record, no accepted result or
        # physical effect. A historical slot may be extended with metadata
        # or inherited by reference, but not rewritten as new played evidence.
        if (key in old_withdrawals or withdrawal is None
                or {k: v for k, v in new_withdrawals.items() if k != key} != old_withdrawals
                or (withdrawal.run_id, withdrawal.branch_id, withdrawal.edition_id,
                    withdrawal.week, withdrawal.source_saved_head,
                    withdrawal.source_checkpoint_fingerprint, withdrawal.command_id,
                    withdrawal.player_id, withdrawal.reason_category, withdrawal.note,
                    withdrawal.operator_label, withdrawal.audit_reason) != (
                    current.run_id, current.branch_id, command.edition_id, current.week,
                    head.revision_id, current.checkpoint_fingerprint, command.command_id,
                    command.data["player_id"], command.data["reason_category"],
                    command.data.get("note", ""), command.operator_label, command.audit_reason)
                or result.get("withdrawal") != withdrawal.model_dump(mode="json")
                or result.get("withdrawal_fingerprint") != withdrawal.fingerprint
                or result.get("checkpoint_fingerprint") != candidate.checkpoint_fingerprint
                or not result.get("remaining_walkover_match_ids")
                or len(set(result["remaining_walkover_match_ids"])) != len(result["remaining_walkover_match_ids"])
                or set(result["remaining_walkover_match_ids"]) & (
                    {m["match_id"] for m in old} | {w.match_id for w in old_wo})
                or new != old or new_wo != old_wo
                or candidate.week != current.week or candidate.players != current.players
                or candidate.health != current.health or candidate.lifecycle != current.lifecycle
                or candidate.advances != current.advances or candidate.tournaments != current.tournaments
                or candidate.tour != current.tour.model_copy(update={
                    "checkpoint_fingerprint": candidate.checkpoint_fingerprint})):
            raise G2IntegrityError("Prepared withdrawal changed sporting authority or audited identity")
        return preview, candidate, result, new
    if new_withdrawals != old_withdrawals:
        raise G2IntegrityError("Native command changed signed withdrawal evidence")
    if command.action not in {"next-match", "next-slot"}:
        if new != old or new_wo != old_wo:
            raise G2IntegrityError("Native result confirmation or transition changed accepted sporting evidence")
        if command.action == "confirm-result" and candidate.week != current.week:
            raise G2IntegrityError("Native result confirmation changed the sporting week")
        if command.action in {"transition", "season-transition"} and candidate.week.ordinal != current.week.ordinal + 1:
            raise G2IntegrityError("Native transition did not advance exactly one sporting week")
        return preview, candidate, result, new
    # The shared reducer resolves the actual frozen slot. Compare distinct
    # played and non-played evidence against its reviewed selected IDs; a
    # walkover is not a MatchEngine result and cannot create player effects.
    old_map, new_map = ({m["match_id"]: m for m in rows} for rows in (old, new))
    old_wo_map, new_wo_map = ({w.match_id: w for w in rows} for rows in (old_wo, new_wo))
    selected = result["impact"]["selected_match_ids"]
    walkovers = result["impact"].get("walkover_match_ids", [])
    played_ids, wo_ids = set(selected) - set(walkovers), set(walkovers)
    if (len(old_map) != len(old) or len(new_map) != len(new)
            or len(old_wo_map) != len(old_wo) or len(new_wo_map) != len(new_wo)
            or not selected or len(set(selected)) != len(selected)
            or len(wo_ids) != len(walkovers) or not wo_ids <= set(selected)
            or walkovers != [mid for mid in selected if mid in wo_ids]
            or any(new_map.get(mid) != row for mid, row in old_map.items())
            or any(new_wo_map.get(mid) != row for mid, row in old_wo_map.items())
            or set(new_map) - set(old_map) != played_ids
            or set(new_wo_map) - set(old_wo_map) != wo_ids
            or set(selected) & (set(old_map) | set(old_wo_map))
            or any(new_map[mid]["branch_id"] != head.branch_id for mid in played_ids)
            or any(new_wo_map[mid].branch_id != head.branch_id for mid in wo_ids)
            or result["match_ids"] != selected):
        raise G2IntegrityError("Prepared slot changed earlier evidence or the reviewed played/walkover set")
    # Keep the original next-match accepted-prefix contract, including the
    # zero-play case (only the explicitly selected non-played record is new).
    if command.action == "next-match" and (len(selected) != 1
            or len(new) != len(old) + len(played_ids) or new[:len(old)] != old):
        raise G2IntegrityError("Prepared next-match must preserve the entire accepted match prefix")
    if (candidate.week != current.week or candidate.lifecycle != current.lifecycle
            or candidate.health != current.health or candidate.advances != current.advances
            or candidate.tournaments != current.tournaments):
        raise G2IntegrityError("Prepared slot changed non-slot sporting authority")
    new_plays = tuple(m for m in after.played_continuations if m.match_id in played_ids)
    if candidate.players != terminal_players(current.players, new_plays):
        raise G2IntegrityError("Prepared slot effects differ from newly played matches")
    if any((w.week, w.slot_number, w.source_checkpoint_fingerprint) != (
            candidate.week, result["slot"], result["snapshot_fingerprint"])
           for mid, w in new_wo_map.items() if mid in wo_ids):
        raise G2IntegrityError("Prepared walkover differs from the frozen slot")
    return preview, candidate, result, new

def _state(record, header, report, records, manifest):
    # Re-bind each individual command's exact Saved record/calendar and
    # prospective source; do not keep the initial migration draft version.
    runtime, version, sources = _fork_command_inputs(
        record, records, {**manifest, "clean_draft_version": report["draft_version"]})
    if runtime.fingerprint != report["runtime_fingerprint"]:
        raise G2IntegrityError("Native chain runtime differs from independently replayed Saved record")
    return record, runtime, version, sources, header, report["saved_root"]


def _table_count(db, table):
    # Only the two fixed internal tables are accepted here.
    if table not in {"l5_native_fork_audit", "l5_native_fork_restore_checkpoint"}:
        raise ValueError("Unexpected native lineage table")
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone() is None:
        return None
    return db.execute("SELECT COUNT(*) FROM " + table).fetchone()[0]


def _restore_review(state, prior, history, target_saved_head, origin):
    previous, _, version, _, _, current_root = state
    if target_saved_head == previous.revision_id or target_saved_head not in history:
        raise G2ConflictError("Native Restore target is not a verified earlier owned Saved ancestor")
    target = history[target_saved_head]
    viewer = origin["viewer_branch_id"]
    if (previous.payload["run"].get("viewer_branch_id"), target[0].payload["run"].get("viewer_branch_id"),
            prior["viewer_branch_id"]) != (viewer, viewer, viewer):
        raise G2ConflictError("Native Restore requires the exact unchanged Viewer Branch")
    return {"run_id": previous.run_id, "branch_id": previous.branch_id,
            "target_saved_revision_id": target_saved_head, "saved_head_revision_id": previous.revision_id,
            "draft_version": version, "current_viewer_branch_id": viewer, "target_viewer_branch_id": viewer,
            "can_restore": True, "blockers": [], "current_root": current_root,
            "target_root": target[5], "draft_id": origin["draft_id"]}


# Preserve the original single-command header byte-for-byte. The new variant
# explicitly binds the ordered canonical confirmed-step blobs and their final
# hash-chain link, never an aggregate runtime supplied by the caller.
MULTI_STEP_SCHEMA = "g2.l5.native_fork_confirmed_steps.v1"


def _after_pending(state, signed, count):
    head, current, version, sources, header, root = state
    return head, signed if count else current, version + count, sources, header, root


def _replay_steps(state, events):
    head, _, _, _, _, root = state
    tail, signed, steps = GENESIS, None, []
    for seq, event in enumerate(events, 1):
        if not isinstance(event, dict) or event.get("schema_version") != DRAFT_SCHEMA:
            raise G2IntegrityError("Native continuation confirmed step schema differs")
        request = CalendarTourCommit.model_validate_json(u_text(event["request"]))
        observed, signed = _confirmed(_after_pending(state, signed, seq - 1), request,
                                      prepare=partial(_prepare_reviewed_command, is_saved=seq == 1))
        if observed != event:
            raise G2IntegrityError("Native continuation Saved command differs from sporting replay")
        tail = draft_link_of(head.run_id, head.branch_id, root, tail, seq, sha(u_text(event)))
        steps.append((tail, event))
    return steps, signed


def _pending_chain(store, state, *, expected_tail, retry=False):
    head, _, _, _, _, root = state
    rows = store.db.execute(
        "SELECT seq,base_root,parent_link,link,body FROM l5_drafts WHERE branch_id=? ORDER BY seq",
        (head.branch_id,)).fetchall()
    # Existing zero/one-row format and its precise legacy retry/errors.
    if len(rows) <= 1:
        tail, event, signed = _row(store, state, expected_tail=expected_tail, retry=retry,
                                   prepare=_prepare_reviewed_command)
        return ([] if event is None else [(tail, event)]), signed
    if expected_tail != rows[-1][3]:
        raise G2ConflictError("Native draft tail differs from external review anchor")
    parent, events = GENESIS, []
    for position, (seq, base_root, parent_link, link, raw) in enumerate(rows, 1):
        raw = raw.decode("utf-8") if isinstance(raw, bytes) else raw
        if ((seq, base_root, parent_link) != (position, root, parent)
                or draft_link_of(head.run_id, head.branch_id, root, parent, position, sha(raw)) != link):
            raise G2IntegrityError("Native draft journal does not authenticate against Saved HEAD")
        event = json.loads(raw)
        if not isinstance(event, dict) or u_text(event) != raw or event.get("schema_version") != DRAFT_SCHEMA:
            raise G2IntegrityError("Native draft journal is not canonical")
        events.append(event)
        parent = link
    steps, signed = _replay_steps(state, events)
    if [link for link, _ in steps] != [row[3] for row in rows]:
        raise G2IntegrityError("Native draft chain differs from semantic replay")
    return steps, signed


def _build_chain_saved(sink, state, steps, signed, *, revision_id, audit_event_id, viewer, migration_root):
    tail, event = steps[-1]
    count = len(steps)
    # The stock Save summary binds the final dirty version. The legacy builder
    # computes version + 1 and version + 2; supply the version before the last
    # Execute, without modifying the original immutable HEAD/root.
    adjusted = _after_pending(state, state[1], count - 1)
    header, report = _build_saved(
        sink, adjusted, event, signed, revision_id=revision_id, audit_event_id=audit_event_id,
        tail=tail, viewer=viewer, migration_root=migration_root)
    if count > 1:
        del header["confirmed_step"]
        header["confirmed_draft_schema"] = MULTI_STEP_SCHEMA
        header["confirmed_steps"] = [sink.put_blob(u_text(value)) for _, value in steps]
        report["saved_root"] = digest_text(u_text(header))
    return header, report


def _chain(store, scope, expected_current_head, expected_current_root, *, retain_history=True):
    """Replay every reachable immutable node in its original order.

    Callers that do not select an arbitrary Restore target may retain only the
    earlier states named by reachable Restore headers. This changes object
    lifetime, not validation, reconstruction, or the current returned state.
    Keep the complete history by default for Restore review/commit callers.
    """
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
        if header.get("kind") == NATIVE_FORK_MIGRATION and sequence == 1:
            break
        if header.get("kind") not in {NATIVE_FORK_SAVED, NATIVE_FORK_RESTORE} or sequence < 2:
            raise G2IntegrityError("Native continuation needs the independently anchored migration prefix")
        nodes.append((rid, root, header))
        rid, root = header["parent_revision_id"], header["parent_root"]
    # Reuse the complete independently verified input envelopes only in this
    # SQLite transaction. The first read checks every content hash and dependency;
    # every new cold read/write transaction must still authenticate them anew.
    state, records, manifest = _base_and_staged(store, scope)
    if (rid, root, header) != (state[0].revision_id, state[5], state[4]):
        raise G2IntegrityError("Native chain migration boundary differs from exact anchored inputs")
    migration_root = root
    origin = _restore_scope(state[0], manifest)
    report = {**_report(state, GENESIS, None), "saved_root": root, "viewer_branch_id": origin["viewer_branch_id"]}
    # Each header was read by its exact bound root above. We still verify the
    # entire sporting replay before trusting the resulting state. A malformed,
    # foreign or forward Restore target cannot enter history before its own
    # earlier reachable state has actually been verified.
    restore_targets = set()
    if not retain_history:
        restore_targets = {header["target_revision_id"] for _, _, header in nodes
                           if header["kind"] == NATIVE_FORK_RESTORE
                           and isinstance(header.get("target_revision_id"), str)}
    history = {rid: state} if retain_history or rid in restore_targets else {}
    restores = sum(header["kind"] == NATIVE_FORK_RESTORE for _, _, header in nodes)
    # The counts also refuse foreign rows that are not in the reachable chain.
    if (db.execute("SELECT COUNT(*) FROM l5_branches").fetchone() != (1,)
            or db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() != (tip_sequence,)
            or _table_count(db, "l5_native_fork_audit") != (tip_sequence - 1 if nodes else None)
            or _table_count(db, "l5_native_fork_restore_checkpoint") != (restores or None)
            or db.execute("SELECT 1 FROM l5_drafts WHERE branch_id != ? LIMIT 1", (branch,)).fetchone()):
        raise G2IntegrityError("Native chain contains foreign revisions, audit, checkpoint or draft authority")
    for rid, root, header in reversed(nodes):
        previous, _, _, _, parent_header, parent_root = state
        if (header["parent_revision_id"], header["parent_root"]) != (previous.revision_id, parent_root):
            raise G2IntegrityError("Native continuation parent differs from replayed tip")
        _require_new_identity(store, scope, rid)
        sink = _ReadOnlyProofSink(store)
        if header["kind"] == NATIVE_FORK_SAVED:
            if "confirmed_steps" in header:
                digests = header["confirmed_steps"]
                if (header.get("confirmed_draft_schema") != MULTI_STEP_SCHEMA
                        or not isinstance(digests, list) or len(digests) < 2
                        or any(not isinstance(digest, str) or len(digest) != 64 for digest in digests)
                        or "confirmed_step" in header):
                    raise G2IntegrityError("Native continuation Saved step sequence is malformed")
                events = [store.get_json(digest) for digest in digests]
            else:
                events = [store.get_json(header["confirmed_step"])]
            steps, signed = _replay_steps(state, events)
            if steps[-1][0] != header["confirmed_draft_link"]:
                raise G2IntegrityError("Native continuation Saved draft link differs from replay")
            expected, report = _build_chain_saved(
                sink, state, steps, signed, revision_id=rid, audit_event_id=header["audit_event_id"],
                viewer=header["viewer_branch_id"], migration_root=migration_root)
        else:
            review = _restore_review(state, report, history, header["target_revision_id"], origin)
            target = history[header["target_revision_id"]]
            expected, report = _build_restore(
                sink, (target, parent_header, report, previous), review, restore_revision_id=rid,
                checkpoint_id=header["checkpoint_id"], audit_event_id=header["audit_event_id"],
                sequence=parent_header["sequence"] + 1, migration_root=migration_root)
            checkpoint = db.execute(
                "SELECT checkpoint_id,run_id,branch_id,restore_saved_revision_id,checkpoint_digest "
                "FROM l5_native_fork_restore_checkpoint WHERE restore_saved_revision_id=?", (rid,)).fetchall()
            if checkpoint != [(header["checkpoint_id"], run_id, branch, rid, header["safety_checkpoint_root"])]:
                raise G2IntegrityError("Native continuation Restore safety checkpoint differs")
        if expected != header or report["saved_root"] != root:
            raise G2IntegrityError("Native continuation header differs from complete replay")
        rows = db.execute(
            "SELECT audit_event_id,run_id,branch_id,saved_revision_id,event_digest FROM l5_native_fork_audit "
            "WHERE saved_revision_id=?", (rid,)).fetchall()
        if rows != [(header["audit_event_id"], run_id, branch, rid, header["audit_root"])]:
            raise G2IntegrityError("Native continuation audit differs from bound audit")
        # _ReadOnlyProofSink has already reconstructed and verified every
        # physical byte of this Saved envelope, not merely its stored hash.
        record = _get_record(store, report["record_root"])
        state = _state(record, header, report, records, manifest)
        if retain_history or rid in restore_targets:
            history[rid] = state
    return state, report, history, origin


def _draft_report(state, report, steps):
    if not steps:
        return {**report, "verified_revisions": state[4]["sequence"]}
    tail, event = steps[-1]
    result = {**_report(state, tail, event), "saved_root": state[5],
              "migration_root": report["migration_root"], "viewer_branch_id": report["viewer_branch_id"],
              "verified_revisions": state[4]["sequence"]}
    if len(steps) > 1:
        result.update(draft_version=state[2] + len(steps), pending_steps=len(steps),
                      previous_draft_link=steps[-2][0])
    return result


def _file_identity(path):
    stat = os.stat(path)
    return stat.st_dev, stat.st_ino


def _reader(path, scope, expected_file_identity=None):
    path = Path(path).resolve(strict=True)
    identity = _file_identity(path)
    if expected_file_identity is not None and identity != expected_file_identity:
        raise G2ConflictError("Native chain database file changed; reopen")
    return L5Store.inspection_reader(str(path), scope["run_id"], identity)


def _writer(path, scope, expected_file_identity=None):
    if expected_file_identity is not None and _file_identity(path) != expected_file_identity:
        raise G2ConflictError("Native chain database file changed; reopen")
    store = L5Store(path, run_id=scope["run_id"])
    if expected_file_identity is not None and store.file_identity != expected_file_identity:
        store.close()
        raise G2ConflictError("Native chain database file changed; reopen")
    return store


def inspect_native_chain(path, *, expected_current_head, expected_current_root, expected_tail,
                         expected_file_identity=None, **scope):
    with closing(_reader(path, scope, expected_file_identity)) as store:
        store.db.execute("BEGIN")
        state, report, _, _ = _chain(store, scope, expected_current_head, expected_current_root, retain_history=False)
        steps, _ = _pending_chain(store, state, expected_tail=expected_tail)
        store.assert_same_file()
        return _draft_report(state, report, steps)


def read_native_chain_projection(path, *, expected_current_head, expected_current_root, expected_tail,
                                 projection, identity=None, expected_file_identity=None, **scope):
    """Authenticate in one read transaction before using common stock projection."""
    from types import SimpleNamespace
    from beta_engine.application.native_fork_read_projection import (
        native_fork_inspection, native_fork_player, native_fork_readiness, native_fork_replay,
    )

    with closing(_reader(path, scope, expected_file_identity)) as store:
        store.db.execute("BEGIN")
        state, report, _, _ = _chain(store, scope, expected_current_head, expected_current_root, retain_history=False)
        steps, pending = _pending_chain(store, state, expected_tail=expected_tail)
        head, current, version, sources, _, _ = _after_pending(state, pending, len(steps))
        signed = state[1]
        draft = SimpleNamespace(draft_version=version, status="dirty" if steps else "clean")
        store.assert_same_file()
        if projection == "inspection":
            result = native_fork_inspection(head, draft, signed, current, sources)
        elif projection == "player":
            result = native_fork_player(head, current, run_id=head.run_id, branch_id=head.branch_id,
                                        player_id=identity)
        elif projection == "readiness":
            result = native_fork_readiness(head, draft, current, sources, run_id=head.run_id,
                                           branch_id=head.branch_id)
        elif projection == "replay":
            result = native_fork_replay(signed, current, sources, match_id=identity)
        elif projection == "admin-career":
            from beta_engine.application.calendar_tour_player_career import (
                saved_player_career_response,
            )
            from beta_engine.application.calendar_tour_viewer_projection import (
                native_fork_career_world, native_fork_publication_state,
            )

            # Admin may inspect its exact scoped Branch even when it is not
            # Viewer. As in stock career, only the authenticated Saved lifecycle
            # and history are used; a confirmed pending birth is not yet visible.
            player_id, as_of_ordinal = identity
            publication = native_fork_publication_state(signed, sources)
            world = native_fork_career_world(signed, sources, sources.prospects)
            result = saved_player_career_response(
                publication, world, saved_revision_id=head.revision_id,
                player_id=player_id, as_of_ordinal=as_of_ordinal,
            )
        elif projection in {"viewer", "viewer-records", "viewer-season"}:
            from beta_engine.application.calendar_tour_viewer_projection import (
                native_fork_career_world, native_fork_publication_state,
                viewer_calendar_tour, viewer_season_summary, viewer_signed_records,
            )

            # The scoped copy cannot read or select a different Viewer Branch.
            # Ignore the verified pending sporting state for public projection.
            if (report["viewer_branch_id"], head.payload["run"].get("viewer_branch_id")) != (
                    head.branch_id, head.branch_id):
                raise G2ConflictError("Scoped native fork is not the unchanged Saved Viewer Branch")
            publication = native_fork_publication_state(signed, sources)
            if projection == "viewer":
                result = viewer_calendar_tour(
                    publication, run_id=head.run_id, saved_revision_id=head.revision_id,
                    week_ordinal=identity,
                )
            else:
                # The chain's authenticated command inputs prove the inherited
                # source and the actual Saved prospect binding are identical.
                # Neither the pending lifecycle nor a live catalog is consulted.
                world = native_fork_career_world(signed, sources, sources.prospects)
                if projection == "viewer-records":
                    as_of, start, country, limit = identity
                    result = viewer_signed_records(
                        publication, world, saved_revision_id=head.revision_id,
                        as_of_season_index=as_of, from_season_index=start,
                        country_code=country, leaderboard_limit=limit,
                    )
                else:
                    season_index, compare_to = identity
                    result = viewer_season_summary(
                        publication, world, saved_revision_id=head.revision_id,
                        payload=head.payload, season_index=season_index, compare_to=compare_to,
                    )
        elif projection == "save-status":
            from beta_engine.application.calendar_tour_save_status import (
                SaveExpectation, native_save_summary_matches, project_save_status,
            )
            from beta_engine.application.native_fork_runtime_reducer import tour_fingerprint

            if not isinstance(identity, SaveExpectation):
                raise ValueError("A reviewed Save expectation is required")
            result = project_save_status(
                run_id=head.run_id, branch_id=head.branch_id, revision=head, draft=draft,
                current_fingerprint=tour_fingerprint(current, version),
                unchanged=not steps and current == signed, expected=identity,
                matches_save=lambda: native_save_summary_matches(head, identity),
            )
        else:
            raise ValueError("Unknown reviewed native fork projection")
        store.assert_same_file()
        return result


def _prepare_native_chain(path, command_json, *, required_action, expected_current_head, expected_current_root,
                          expected_tail=GENESIS, expected_file_identity=None, **scope):
    command = CalendarTourCommand.model_validate_json(command_json)
    if command.action not in required_action:
        raise ValueError("Native chain command does not match the reviewed action")
    with closing(_reader(path, scope, expected_file_identity)) as store:
        store.db.execute("BEGIN")
        state, report, _, _ = _chain(store, scope, expected_current_head, expected_current_root, retain_history=False)
        steps, signed = _pending_chain(store, state, expected_tail=expected_tail)
        previous, current, version, sources, _, _ = _after_pending(state, signed, len(steps))
        preview, candidate, result, matches = _prepare_reviewed_command(
            previous, current, version, sources, command, is_saved=not steps)
        store.assert_same_file()
        output = {"playable": False, "persisted": False, "saved_head": previous.revision_id,
                  "saved_root": report["saved_root"], "clean_draft_version": state[2], "preview": preview,
                  "result": result, "candidate_checkpoint_fingerprint": candidate.checkpoint_fingerprint,
                  "candidate_runtime_fingerprint": candidate.fingerprint, "matches": matches}
        if steps:
            output["draft_version"] = version
        return output


def prepare_native_chain_next_match(path, command_json, **scope):
    return _prepare_native_chain(path, command_json, required_action=("next-match",), **scope)


def prepare_native_chain_next_slot(path, command_json, **scope):
    return _prepare_native_chain(path, command_json, required_action=("next-slot",), **scope)


def prepare_native_chain_withdrawal(path, command_json, **scope):
    return _prepare_native_chain(path, command_json, required_action=("withdraw-group",), **scope)


def prepare_native_chain_week_command(path, command_json, **scope):
    return _prepare_native_chain(path, command_json,
                                 required_action=("confirm-result", "transition", "season-transition"), **scope)


def _execute_native_chain(path, request_json, *, required_action, expected_current_head, expected_current_root,
                          expected_tail, expected_file_identity=None, permit_genesis_retry=True, allow_append=True, **scope):
    request = CalendarTourCommit.model_validate_json(request_json)
    if request.command.action not in required_action:
        raise ValueError("Native chain command does not match the reviewed action")
    with closing(_writer(path, scope, expected_file_identity)) as store:
        db = store.db
        db.execute("BEGIN IMMEDIATE")
        try:
            store.assert_same_file()
            state, report, _, _ = _chain(store, scope, expected_current_head, expected_current_root, retain_history=False)
            previous, _, _, _, _, parent_root = state
            steps, signed = _pending_chain(store, state, expected_tail=expected_tail, retry=permit_genesis_retry)
            parent = steps[-1][0] if steps else GENESIS
            if steps and steps[-1][1]["request"] == request.model_dump(mode="json"):
                output = _draft_report(state, report, steps)
                store.assert_same_file()
                db.execute("COMMIT")
                return output
            if not allow_append or expected_tail != parent:
                raise G2ConflictError("Native continuation pending command conflicts")
            if any(event["request"]["command"]["command_id"] == request.command.command_id for _, event in steps):
                raise G2ConflictError("Native continuation command ID already belongs to a pending step")
            event, _ = _confirmed(_after_pending(state, signed, len(steps)), request,
                                  prepare=partial(_prepare_reviewed_command, is_saved=not steps))
            raw = u_text(event)
            seq = len(steps) + 1
            link = draft_link_of(previous.run_id, previous.branch_id, parent_root, parent, seq, sha(raw))
            db.execute("INSERT INTO l5_drafts VALUES (?,?,?,?,?,?)",
                       (previous.branch_id, seq, parent_root, parent, link, raw.encode("utf-8")))
            _fault("native_chain_draft_before_commit")
            store.assert_same_file()
            output = _draft_report(state, report, [*steps, (link, event)])
            db.execute("COMMIT")
            return output
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise


def execute_native_chain_next_match(path, request_json, **scope):
    return _execute_native_chain(path, request_json, required_action=("next-match",), **scope)


def execute_native_chain_next_slot(path, request_json, **scope):
    return _execute_native_chain(path, request_json, required_action=("next-slot",), **scope)


def execute_native_chain_withdrawal(path, request_json, **scope):
    return _execute_native_chain(path, request_json, required_action=("withdraw-group",), **scope)


def execute_native_chain_week_command(path, request_json, **scope):
    return _execute_native_chain(path, request_json,
                                 required_action=("confirm-result", "transition", "season-transition"), **scope)


class _HashOnlyProofSink:
    """Compute exactly the content addresses of a proposed Save, write nothing."""

    @staticmethod
    def put_blob(text):
        return digest_text(text)


def _require_save_review(state, steps, expected_draft_version, expected_tour_fingerprint):
    if not steps:
        raise G2ConflictError("Native continuation Save requires a confirmed Working Draft")
    if (type(expected_draft_version) is not int or expected_draft_version != state[2] + len(steps)
            or expected_tour_fingerprint != steps[-1][1]["tour_fingerprint"]):
        raise G2ConflictError("Native continuation Save review is stale")


def preview_native_chain_save_intent(path, *, expected_current_head, expected_current_root, expected_tail,
                                     expected_draft_version, expected_tour_fingerprint, expected_viewer_branch_id,
                                     revision_id, audit_event_id, expected_file_identity=None, **scope):
    """Cold, read-only derivation of the exact future Saved identity/root."""
    with closing(_reader(path, scope, expected_file_identity)) as store:
        store.db.execute("BEGIN")
        state, prior, _, _ = _chain(store, scope, expected_current_head, expected_current_root, retain_history=False)
        steps, signed = _pending_chain(store, state, expected_tail=expected_tail)
        _require_save_review(state, steps, expected_draft_version, expected_tour_fingerprint)
        _require_new_identity(store, scope, revision_id)
        if store.revision_root(revision_id) is not None:
            raise G2ConflictError("Native continuation Save revision ID is already in history")
        if (_table_count(store.db, "l5_native_fork_audit") is not None
                and store.db.execute("SELECT 1 FROM l5_native_fork_audit WHERE audit_event_id=?", (audit_event_id,)).fetchone()):
            raise G2ConflictError("Native continuation Save audit ID is already in history")
        header, report = _build_chain_saved(
            _HashOnlyProofSink(), state, steps, signed, revision_id=revision_id, audit_event_id=audit_event_id,
            viewer=expected_viewer_branch_id, migration_root=prior["migration_root"])
        store.assert_same_file()
        return {"saved_head": report["saved_head"], "saved_root": report["saved_root"],
                "draft_version": report["draft_version"], "stock_content_hash": header["stock_content_hash"]}


def save_native_chain_draft(path, *, expected_current_head, expected_current_root, expected_tail,
                            expected_draft_version, expected_tour_fingerprint, expected_viewer_branch_id,
                            revision_id, audit_event_id, expected_new_root=None, expected_file_identity=None, **scope):
    with closing(_writer(path, scope, expected_file_identity)) as store:
        db = store.db
        db.execute("BEGIN IMMEDIATE")
        try:
            store.assert_same_file()
            state, prior, _, _ = _chain(store, scope, expected_current_head, expected_current_root, retain_history=False)
            previous, _, version, _, _, parent_root = state
            steps, signed = _pending_chain(store, state, expected_tail=expected_tail)
            _require_save_review(state, steps, expected_draft_version, expected_tour_fingerprint)
            _require_new_identity(store, scope, revision_id)
            if store.revision_root(revision_id) is not None:
                raise G2ConflictError("Native continuation Save revision ID is already in history")
            db.execute(AUDIT_SCHEMA)
            if db.execute("SELECT 1 FROM l5_native_fork_audit WHERE audit_event_id=?", (audit_event_id,)).fetchone():
                raise G2ConflictError("Native continuation Save audit ID is already in history")
            header, report = _build_chain_saved(
                store, state, steps, signed, revision_id=revision_id, audit_event_id=audit_event_id,
                viewer=expected_viewer_branch_id, migration_root=prior["migration_root"])
            if expected_new_root is not None and report["saved_root"] != expected_new_root:
                raise G2ConflictError("Native Save result differs from the externally retained intent root")
            db.execute("INSERT INTO l5_native_fork_audit VALUES (?,?,?,?,?)",
                       (audit_event_id, previous.run_id, previous.branch_id, revision_id, header["audit_root"]))
            root = store.put_revision(header)
            if root != report["saved_root"]:
                raise G2IntegrityError("Native continuation Saved header root differs")
            store.move_branch(previous.run_id, previous.branch_id, revision_id, root,
                              expected=(previous.revision_id, parent_root))
            deleted = db.execute(
                "DELETE FROM l5_drafts WHERE branch_id=? AND base_root=?",
                (previous.branch_id, parent_root))
            if deleted.rowcount != len(steps):
                raise G2ConflictError("Native continuation draft changed before Save")
            _fault("native_chain_save_before_commit")
            store.assert_same_file()
            db.execute("COMMIT")
            _fault("native_chain_save_after_commit")
            return {**report, "verified_revisions": header["sequence"]}
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise


def preview_native_chain_restore(path, *, expected_current_head, expected_current_root, target_saved_head,
                                 expected_file_identity=None, **scope):
    with closing(_reader(path, scope, expected_file_identity)) as store:
        store.db.execute("BEGIN")
        state, prior, history, origin = _chain(store, scope, expected_current_head, expected_current_root)
        _pending_chain(store, state, expected_tail=GENESIS)
        review = _restore_review(state, prior, history, target_saved_head, origin)
        store.assert_same_file()
        return review


def preview_native_chain_restore_intent(path, *, expected_current_head, expected_current_root, target_saved_head,
                                        expected_target_root, expected_draft_version, expected_current_viewer_branch_id,
                                        restore_revision_id, checkpoint_id, audit_event_id,
                                        expected_file_identity=None, **scope):
    """Cold, read-only derivation of the exact future Restore identity/root."""
    with closing(_reader(path, scope, expected_file_identity)) as store:
        store.db.execute("BEGIN")
        state, prior, history, origin = _chain(store, scope, expected_current_head, expected_current_root)
        _pending_chain(store, state, expected_tail=GENESIS)
        review = _restore_review(state, prior, history, target_saved_head, origin)
        if (type(expected_draft_version) is not int or expected_draft_version != review["draft_version"]
                or expected_current_viewer_branch_id != review["current_viewer_branch_id"]
                or expected_target_root != review["target_root"]):
            raise G2ConflictError("Native Restore intent review is stale")
        _require_new_identity(store, scope, restore_revision_id)
        if restore_revision_id in history or store.revision_root(restore_revision_id) is not None:
            raise G2ConflictError("Native Restore revision ID already exists in history")
        if store.db.execute("SELECT 1 FROM l5_native_fork_audit WHERE audit_event_id=?", (audit_event_id,)).fetchone():
            raise G2ConflictError("Native Restore audit ID already exists in history")
        if (_table_count(store.db, "l5_native_fork_restore_checkpoint") is not None
                and store.db.execute("SELECT 1 FROM l5_native_fork_restore_checkpoint WHERE checkpoint_id=?",
                                     (checkpoint_id,)).fetchone()):
            raise G2ConflictError("Native Restore checkpoint ID already exists in history")
        previous, _, _, _, parent_header, _ = state
        header, report = _build_restore(
            _HashOnlyProofSink(), (history[target_saved_head], parent_header, prior, previous), review,
            restore_revision_id=restore_revision_id, checkpoint_id=checkpoint_id, audit_event_id=audit_event_id,
            sequence=parent_header["sequence"] + 1, migration_root=prior["migration_root"])
        store.assert_same_file()
        return {"saved_head": report["saved_head"], "saved_root": report["saved_root"],
                "draft_version": report["draft_version"], "stock_content_hash": header["stock_content_hash"],
                "safety_checkpoint_hash": report["safety_checkpoint"]["content_hash"]}


def restore_native_chain(path, *, expected_current_head, expected_current_root, target_saved_head,
                         expected_draft_version, expected_current_viewer_branch_id, explicit_confirmation,
                         restore_revision_id, checkpoint_id, audit_event_id, expected_new_root=None,
                         expected_file_identity=None, **scope):
    if explicit_confirmation is not True:
        raise ValueError("Native Restore requires explicit confirmation")
    with closing(_writer(path, scope, expected_file_identity)) as store:
        db = store.db
        db.execute("BEGIN IMMEDIATE")
        try:
            store.assert_same_file()
            state, prior, history, origin = _chain(store, scope, expected_current_head, expected_current_root)
            _pending_chain(store, state, expected_tail=GENESIS)
            review = _restore_review(state, prior, history, target_saved_head, origin)
            if (type(expected_draft_version) is not int or expected_draft_version != review["draft_version"]
                    or expected_current_viewer_branch_id != review["current_viewer_branch_id"]):
                raise G2ConflictError("Native Restore review is stale")
            _require_new_identity(store, scope, restore_revision_id)
            if restore_revision_id in history:
                raise G2ConflictError("Native Restore revision ID already exists in history")
            if db.execute("SELECT 1 FROM l5_native_fork_audit WHERE audit_event_id=?", (audit_event_id,)).fetchone():
                raise G2ConflictError("Native Restore audit ID already exists in history")
            if _table_count(db, "l5_native_fork_restore_checkpoint") is None:
                db.execute(CHECKPOINT_SCHEMA)
            if db.execute("SELECT 1 FROM l5_native_fork_restore_checkpoint WHERE checkpoint_id=?", (checkpoint_id,)).fetchone():
                raise G2ConflictError("Native Restore checkpoint ID already exists in history")
            previous, _, _, _, parent_header, _ = state
            header, report = _build_restore(
                store, (history[target_saved_head], parent_header, prior, previous), review,
                restore_revision_id=restore_revision_id, checkpoint_id=checkpoint_id, audit_event_id=audit_event_id,
                sequence=parent_header["sequence"] + 1, migration_root=prior["migration_root"])
            if expected_new_root is not None and report["saved_root"] != expected_new_root:
                raise G2ConflictError("Native Restore result differs from the externally retained intent root")
            db.execute("INSERT INTO l5_native_fork_restore_checkpoint VALUES (?,?,?,?,?)",
                       (checkpoint_id, previous.run_id, previous.branch_id, restore_revision_id, header["safety_checkpoint_root"]))
            db.execute("INSERT INTO l5_native_fork_audit VALUES (?,?,?,?,?)",
                       (audit_event_id, previous.run_id, previous.branch_id, restore_revision_id, header["audit_root"]))
            root = store.put_revision(header)
            if root != report["saved_root"]:
                raise G2IntegrityError("Native restored header root differs")
            store.move_branch(previous.run_id, previous.branch_id, restore_revision_id, root,
                              expected=(expected_current_head, expected_current_root))
            if store.read_header(previous.run_id, restore_revision_id, root) != header:
                raise G2IntegrityError("Native restored header changed before commit")
            _fault("native_chain_restore_before_commit")
            store.assert_same_file()
            db.execute("COMMIT")
            _fault("native_chain_restore_after_commit")
            return {**report, "verified_revisions": header["sequence"]}
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
