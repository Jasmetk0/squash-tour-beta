"""Shared Next Slot / Next Match preparation and transactional write adapter."""

from typing import NamedTuple

from beta_engine.domain.tournaments.calendar_global_slots import (
    GlobalCompetitionCheckpoint,
    accept_slot,
    freeze_slot,
    is_group_edition,
    next_schedule,
    due_slot_match_ids,
    playing_slot_conflicts,
)
from beta_engine.domain.tournaments.calendar_group_withdrawals import (
    NativeGroupWalkover, group_resolved_matches, group_withdrawals, pending_group_walkovers,
)


class _AbsentProspectSource(NamedTuple):
    """The immutable in-memory absence; never a persisted source snapshot."""

    records: tuple = ()


_NO_PROSPECT_SOURCE = _AbsentProspectSource()


def slot_inspection(state, checkpoint):
    number, due, opened = next_schedule(state, checkpoint)
    if number is None:
        return None
    history = getattr(checkpoint, 'history_global_slots', getattr(checkpoint, 'events', ()))
    withdrawals = group_withdrawals(history)
    accepted = (*opened.accepted, *opened.walkovers) if opened else ()
    if opened and opened.inherited_match_ids:
        inherited = group_resolved_matches(history)
        accepted = (*accepted, *(inherited[mid] for mid in opened.inherited_match_ids))
    scheduled = opened.scheduled if opened else ()
    match_ids = due_slot_match_ids(due)
    rows = [
        {
            "edition_id": a.edition.edition_id,
            "match_id": match_id,
            "player_a_id": ids[0] if ids else None,
            "player_b_id": ids[1] if ids else None,
            "completed": False,
            **({'completion': 'walkover'} if any(r.edition_id == a.edition.edition_id
                and r.player_id in ids for r in withdrawals) else {}),
        }
        for (a, _, ids), match_id in zip(due, match_ids, strict=True)
    ]
    rows += [
        {
            "edition_id": next(
                s.edition_id for s in scheduled if s.match_id == m.match_id
            ),
            "match_id": m.match_id,
            "player_a_id": next(s.projections[0].player_id for s in scheduled if s.match_id == m.match_id),
            "player_b_id": next(s.projections[1].player_id for s in scheduled if s.match_id == m.match_id),
            "winner_player_id": m.result.winner_player_id,
            "completed": True,
            **({'completion': 'walkover'} if isinstance(m, NativeGroupWalkover) else {}),
        }
        for m in accepted
    ]
    seen = {}
    for row in rows:
        if row.get('completion') == 'walkover':
            continue
        for pid in (row["player_a_id"], row["player_b_id"]):
            if pid:
                seen.setdefault(pid, []).append(row["match_id"])
    conflicts = [
        {"player_id": pid, "match_ids": sorted(mids)}
        for pid, mids in sorted(seen.items())
        if len(mids) > 1
    ]
    return {
        "blockers": sorted({
            "group_tie_resolution_required:" + a.edition.edition_id
            for a, _, ids in due if is_group_edition(a) and a.draw and not ids
        }),
        "conflicts": conflicts,
        "schema_version": "calendar_global_slot_inspection.v1",
        "number": number,
        "snapshot_fingerprint": opened.snapshot_fingerprint if opened else None,
        "completed": len(accepted),
        "remaining": len(due),
        "matches": sorted(rows, key=lambda m: m["match_id"]),
    }


def _require_global_command(cp, command):
    if (
        not isinstance(cp, GlobalCompetitionCheckpoint)
        and getattr(cp, "schema_version", None) != "native_fork_competition.v1"
    ):
        raise ValueError(
            "Configure a shared-slot Edition before using Next Slot / Next Match"
        )
    if command.edition_id is not None or set(command.data) - {"match_id"}:
        raise ValueError(
            "Global simulation selects the nearest Branch slot, not an Edition"
        )
    if command.action == "next-slot" and command.data:
        raise ValueError("Next Slot cannot select an individual match")


def _require_opening_draws(state, revision):
    if getattr(state, "opening_finals_race", None) is None:
        return
    from beta_engine.application.fax_native_opening import missing_opening_editions

    if missing := missing_opening_editions(state, revision.saved_revision.payload):
        raise ValueError("Missing due Saved Draws: " + ", ".join(missing))


def _require_saved_draws(slot, signed):
    if signed is not None:
        # All draws must be present in the actual authenticated Saved source.
        frozen = {a.edition.edition_id: a for a in signed.editions}
        if any(
            a.edition.edition_id not in frozen
            or frozen[a.edition.edition_id].execution_fingerprint
            != a.execution_fingerprint
            or frozen[a.edition.edition_id].draw != a.draw
            for a in slot.authorities
        ):
            raise ValueError("Manual Save of every due Edition draw is required first")


def _selected_matches(slot, command):
    match_id = command.data.get("match_id")
    if command.action == "next-match":
        match_id = match_id or slot.remaining[0].match_id
        if not isinstance(match_id, str) or match_id not in {
            m.match_id for m in slot.remaining
        }:
            raise ValueError(
                "Selected match is not unresolved in the nearest global slot"
            )
    return [
        s.match_id for s in slot.remaining if match_id is None or s.match_id == match_id
    ]


def _require_playable_selection(cp, slot, selected, walkovers):
    for item in slot.remaining:
        if item.match_id in selected and item.match_id not in walkovers and any(
            p.numeric_calibration_required for p in item.health.player_profiles
        ):
            raise ValueError(
                f"Global slot {slot.number}, {item.match_id}: unresolved numeric Health effects"
            )
    for pid, ids in playing_slot_conflicts(cp, slot).items():
        if set(selected).intersection(ids):
            raise ValueError(
                f"Global slot {slot.number}: player {pid} collides in {', '.join(ids)}"
            )


def freeze_due_slot(session, ctx, state, *, head, native_inputs=None):
    """The nearest unresolved slot of this Saved head, before any command selects from it."""
    from beta_engine.infrastructure.db.player_lifecycle_state import get_lifecycle
    from beta_engine.infrastructure.db.run_prospect_source_state import (
        load_saved_run_prospect_source,
    )

    _clock, revision, world, health, cp, _, _ = ctx
    _require_opening_draws(state, revision)
    lifecycle = (
        native_inputs[0]
        if native_inputs is not None
        else get_lifecycle(
            session, run_id=state.run_id, branch_id=state.branch_id, week=cp.week
        )
    )
    source = (
        native_inputs[1]
        if native_inputs is not None
        else load_saved_run_prospect_source(
            revision.saved_revision.payload, run_id=state.run_id
        )
    )
    source = (
        source.for_week(cp.week.ordinal)
        if source is not None
        else _NO_PROSPECT_SOURCE
    )
    return freeze_slot(
        state,
        cp,
        world=world,
        lifecycle=lifecycle,
        health=health,
        source=source,
        head=head,
    )


def prepare_global_slot(
    session, ctx, state, command, *, signed=None, native_inputs=None
):
    cp = ctx[4]
    _require_global_command(cp, command)
    slot = freeze_due_slot(session, ctx, state, head=command.expected_saved_head, native_inputs=native_inputs)
    _require_saved_draws(slot, signed)
    selected = _selected_matches(slot, command)
    walkovers = pending_group_walkovers(cp, slot)
    _require_playable_selection(cp, slot, selected, walkovers)
    return slot, {
        "action": command.action,
        "manual_save_required": True,
        "slot": slot.number,
        "snapshot_fingerprint": slot.snapshot_fingerprint,
        "selected_match_ids": selected,
        **({'walkover_match_ids': [mid for mid in selected if mid in walkovers]} if walkovers else {}),
        "completed": len(slot.accepted) + len(slot.walkovers),
        "remaining": len(slot.remaining),
    }


def apply_global_slot(session, ctx, state, command, *, persist, native_inputs=None, _repository=None):
    from beta_engine.application.calendar_tour_service import _fault_injection_point
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import (
        replace_checkpoint,
    )

    slot, impact = prepare_global_slot(
        session, ctx, state, command, native_inputs=native_inputs
    )
    cp = ctx[4]
    match_id = (
        impact["selected_match_ids"][0] if command.action == "next-match" else None
    )
    if native_inputs is not None and len(native_inputs) > 2:
        frozen_slot, successor = native_inputs[2]
        if frozen_slot != slot:
            raise ValueError("Precomputed global slot differs from actual inputs")
        completed_slot = (
            successor.global_slots[-1]
            if getattr(successor, "schema_version", None)
            == "native_fork_competition.v1"
            else successor.events[-1]
        )
    else:
        successor, completed_slot = accept_slot(cp, slot, match_id=match_id)
    if persist:
        # ctx owns the fully authenticated live checkpoint. The writer still
        # hashes the complete actual SQLite content before accepting equality;
        # changed bytes fall back to ordinary strict decoding and comparison.
        replace_checkpoint(session, previous=cp, successor=successor, _verified_previous=cp, _repository=_repository)
        _fault_injection_point("after_global_slot_matches_write")
    starts = {
        a.edition.edition_id: next(
            s.source_saved_head
            for s in slot.scheduled
            if s.edition_id == a.edition.edition_id
        )
        for a in slot.authorities
    }
    if hasattr(successor, "tournaments_for"):
        events = {e.tournament_id: e for e in successor.tournaments_for(starts)}
    else:
        events = {e.tournament_id: e for e in successor.tournaments}
    # Bind the updated Edition and command receipt to the same terminal
    # evidence without serializing every accepted rally a second time.
    fingerprints = {eid: event.fingerprint for eid, event in events.items() if eid in starts}
    editions = tuple(
        a.model_copy(
            update={
                "played_saved_head": a.played_saved_head
                or starts[a.edition.edition_id],
                "tournament_fingerprint": fingerprints.get(a.edition.edition_id),
            }
        )
        if a.edition.edition_id in starts
        else a
        for a in state.editions
    )
    planned = state.model_copy(
        update={
            "checkpoint_fingerprint": successor.fingerprint,
            "slot_cursor": slot.number,
            "editions": editions,
        }
    )
    completed_editions = {
        eid: {
            "fingerprint": fingerprints[eid],
            "winner_player_id": event.winner_player_id if hasattr(event, "winner_player_id") else event.matches[-1].result.winner_player_id,
            "prepared_awards": [
                a.model_dump(mode="json") for a in (
                    event.ranking_awards
                    if event.schema_version == "native_canonical_tournament_result.v2"
                    else event.prepared_awards
                )
            ],
            "match_ids": [m.match_id for m in event.matches],
        }
        for eid, event in events.items()
        if eid in starts
        and not next(
            a for a in state.editions if a.edition.edition_id == eid
        ).tournament_fingerprint
    }
    identities = {
        p.player_id: {"name": p.name, "country_code": p.nationality}
        for m in completed_slot.accepted
        for p in m.canonical_projections
    }
    for eid in completed_editions:
        identities.update(
            {
                p.player_id: {"name": p.name, "country_code": p.nationality}
                for m in events[eid].matches
                for p in m.canonical_projections
            }
        )
    result = {
        "completed_editions": completed_editions,
        "participant_identities": identities,
        "command_id": command.command_id,
        "action": command.action,
        "manual_save_required": True,
        "impact": impact,
        "slot": completed_slot.number,
        "week": completed_slot.week.model_dump(mode="json"),
        "snapshot_fingerprint": completed_slot.snapshot_fingerprint,
        "completed": len(completed_slot.accepted) + len(completed_slot.walkovers),
        "remaining": len(completed_slot.remaining),
        "match_ids": impact["selected_match_ids"],
        "checkpoint_fingerprint": successor.fingerprint,
    }
    return planned, result
