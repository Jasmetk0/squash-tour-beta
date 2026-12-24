"""One immutable opening position for the reviewed v5 fixture."""

from beta_engine.application.fax_opening_history import (
    FIRST_LIVE,
    OPENING_MAIN,
    confirmed_opening_mains,
    following_plan,
    opening_events,
    regular_entry_sources,
)
from beta_engine.application.fax_opening_main_review import (
    exact_entry_publication,
    opening_main_evidence,
)
from beta_engine.application.fax_reference_entry_schedule import operations_due
from beta_engine.application.native_entry_validation import ConcurrentMain
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.entries import EntryTarget
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.prestart_entry import confirmed_binding, edition_version
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state


def _announced_hosts(packages, week, entities, bindings):
    """Only still-relevant, individually authenticated prestart announcements."""
    rows = []
    for event, entity, _ in opening_events(packages, week, following=following_plan(packages)):
        play = entry_position(week.calendar, event.start_season_week - 1)
        if play.ordinal <= week.ordinal:
            continue
        notice = confirmed_binding(packages, entity, play).announcement
        rows.append((notice, event, play))
    for eid, (binding, play) in bindings.items():
        rows.append((binding.announcement, entities[eid][1], play))
    return [
        {
            "event_id": notice.event_id,
            "notice_fingerprint": notice.fingerprint,
            "host_country": event.host_country,
            "play_week": play.model_dump(mode="json"),
        }
        for notice, event, play in sorted(rows, key=lambda row: row[0].event_id)
    ]


def _opening_announcement(entities, plans, notice_id, week):
    # W1 has no preceding in-Run transition. Publish its notice at the
    # opening boundary. The first possible action for 012 is in W2.
    entity, event = entities[notice_id]
    plan, = [p for p in plans if p.event_id == notice_id]
    if plan.main_open.ordinal != week.ordinal + 1:
        raise ValueError("A full week of public notice is mandatory")
    public_event = {
        "kind": "opening_edition_announced",
        "week": week.model_dump(mode="json"),
        "announced_edition_ids": [notice_id],
        "name": event.event_name,
        "host_country": event.host_country,
        "category": event.category,
        "play_week": plan.play.model_dump(mode="json"),
        "main_open": plan.main_open.model_dump(mode="json"),
    }
    return entity, public_event


def _opening_closures(state, command, scope, proof, bindings):
    week = state.week
    closures = []
    for row in proof["editions"][:2]:
        eid = row["event_id"]
        binding, play = bindings[eid]
        position = binding.timing.resolve(play)["ranking_publication_week"]
        if position != week or not row["archived_main_count"]:
            raise ValueError("Opening Main cannot close without original decisions")
        snapshot = exact_entry_publication(state, position)
        authority = TournamentRankingSnapshotAuthority(
            schema_version="tournament_ranking_snapshot_authority.v2",
            **scope, event_id=eid, ranking_week=position, ranking_snapshot=snapshot,
            adopted_by_command_id=command.command_id,
        )
        # The immutable Tour already owns the complete ranking. Retain the
        # exact reconstruction inputs and event-specific authority hash.
        closures.append({
            **row, "adopted_by_command_id": command.command_id,
            "ranking_authority_fingerprint": authority.fingerprint,
        })
    return closures


def simultaneous_operations(payload, world, state, life, command, *, choices):
    scope = {"run_id": state.run_id, "branch_id": state.branch_id}
    packages = load_saved_run_package_state(payload, **scope)
    week = state.week
    entities, plans = regular_entry_sources(packages, week.calendar)
    notice_id = "FAX-ACCEPT-WT-012"
    main_id = OPENING_MAIN[2]
    if week.ordinal != 0 or operations_due(plans, week) != {
        "announcement": (notice_id,), "main_open": (main_id,),
        "main_close": OPENING_MAIN[:2], "qualification": (FIRST_LIVE,),
    }:
        raise ValueError("Unexpected simultaneous opening operations")

    entity, public_event = _opening_announcement(entities, plans, notice_id, week)
    # The replay position is the original W1, even if the physical payload
    # already contains a later ranking. Never use the last available row.
    proof = opening_main_evidence(payload, packages, state, command.expected_saved_head)
    bindings = confirmed_opening_mains(packages, week.calendar)
    closures = _opening_closures(state, command, scope, proof, bindings)
    opening, play = bindings[main_id]
    candidates = choices(
        world, life, entities[main_id][1], packages, set(), target=EntryTarget.MAIN
    )
    operations = {
        "opening_public_event": public_event,
        "preannounced_hosts": _announced_hosts(packages, week, entities, bindings),
        "announcement_edition_version": edition_version(entity),
        "opening_review_fingerprint": proof["review_fingerprint"],
        "historical_slot_fingerprint": proof["historical_slot_fingerprint"],
        "main_closures": closures,
        "main_opening": {
            "event_id": main_id,
            "announcement_fingerprint": opening.announcement.fingerprint,
            "application_count": len(candidates),
            "ranking_fingerprint": None,
        },
    }
    return ConcurrentMain(
        binding=opening, play=play, candidates=candidates,
        source_fingerprint=canonical_hash(operations),
    ), operations


def _saved_cut(signed, first, position, snapshot, row):
    eid = row["event_id"]
    authority = TournamentRankingSnapshotAuthority(
        schema_version="tournament_ranking_snapshot_authority.v2",
        run_id=signed.run_id, branch_id=signed.branch_id, event_id=eid,
        ranking_week=position, ranking_snapshot=snapshot,
        adopted_by_command_id=first.command_id,
    )
    error = "Opening Main lost its original W1 ranking authority"
    if row["ranking_publication_week"] != position.model_dump(mode="json"):
        raise ValueError(error)
    if row["adopted_by_command_id"] != first.command_id:
        raise ValueError(error)
    if row["ranking_fingerprint"] != snapshot.fingerprint:
        raise ValueError(error)
    if row["ranking_authority_fingerprint"] != authority.fingerprint:
        raise ValueError(error)
    return authority


def restore_main_cuts(signed):
    """Recover the two W1 authorities from their signed command and publication."""
    first = signed.receipts[0]
    entry = first.result["entry"]
    rows = entry["main_closures"]
    if tuple(row["event_id"] for row in rows) != OPENING_MAIN[:2]:
        raise ValueError("Missing or repeated opening Main closure")
    position = entry_position(signed.week.calendar, 0)
    snapshot = exact_entry_publication(signed, position)
    return {
        row["event_id"]: _saved_cut(signed, first, position, snapshot, row)
        for row in rows
    }


def pending_operations(signed, payload):
    """Admin readiness at W2, without publishing any future Edition to the Viewer."""
    from beta_engine.domain.tournaments.opening_main import opening_publication

    if signed.week.ordinal != 1 or opening_publication(signed) is None:
        return {}
    packages = load_saved_run_package_state(payload, run_id=signed.run_id, branch_id=signed.branch_id)
    _, plans = regular_entry_sources(packages, signed.week.calendar)
    due = operations_due(plans, signed.week)
    cuts = restore_main_cuts(signed)
    if due["qualification"] != tuple(cuts) or due["main_close"] != OPENING_MAIN[2:]:
        raise ValueError("W2 schedule differs from the original opening Entry")
    current = exact_entry_publication(signed, signed.week)
    return {
        "pending_opening_entry": {
            "week": signed.week.week,
            "operations": due,
            "qualification_rankings": {
                eid: cut.ranking_snapshot_fingerprint for eid, cut in cuts.items()
            },
            "main_closing_ranking": current.fingerprint,
            "requires_live_decisions": True,
        }
    }
