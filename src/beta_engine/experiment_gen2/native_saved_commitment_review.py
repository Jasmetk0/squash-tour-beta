"""Exact Saved commitment facts, not a Still Competing declaration or ruling."""

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_portfolio import (
    EntryObligation,
    review_entry_obligations,
)
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalRoundSchedule,
    native_progress,
)
from beta_engine.experiment_gen2 import native_entry_portfolio, native_qmain
from beta_engine.experiment_gen2.native_post_draw_review import _records


def _drawn(binding):
    return (set(binding.draw_input.direct_main_player_ids) | set(binding.draw_input.qualification_player_ids)
            | set(binding.draw_input.wild_card_player_ids))


def inspection_capability(runtime, portfolio, selectors):
    """Advertise only reviewable rows from actual signed Entry cutoff warnings."""
    pilot = runtime.native_qmain
    if (runtime.pending or runtime.pointer_id != runtime.branch_id
            or not isinstance(pilot, native_entry_portfolio.EntryPortfolio)
            or pilot.editions[0].availability_policy != native_entry_portfolio.CONCRETE_AVAILABILITY
            or runtime.signed.week.calendar.weeks_per_year != 52):
        return None
    current = {}
    cutoff_positions = set()
    for authority in runtime.signed.editions:
        eid, binding = authority.edition.edition_id, authority.canonical_binding
        selector = selectors["editions"].get(eid)
        if (selector is None or authority.edition.week != runtime.signed.week or not binding
                or not isinstance(binding.schedule, NativeCanonicalRoundSchedule)
                or authority.draw.fingerprint != selector["draw_fingerprint"]):
            continue
        spec = native_qmain.owned_edition(pilot, eid)
        if spec is None:
            continue
        current[eid] = (binding.schedule.first_slot, _drawn(binding))
        dates = spec.dates()
        cutoff_positions.update((dates[key].ordinal, spec.decision_slots_per_week)
                                for key in ("main_close", "final_commitment"))
    if len(current) < 2:
        return None
    confirmed = {(app["player_id"], row["edition_id"]) for row in portfolio["edition_lists"]
                 for app in row["applications"] if app["status"] == "confirmed"}
    warnings = {}
    for week, slot in sorted(cutoff_positions):
        if week >= runtime.signed.week.ordinal:
            continue
        command_id = native_entry_portfolio.key(week, "decide", slot)
        result = native_entry_portfolio._entry(runtime, pilot, command_id, allow_missing=True)
        if result is None:
            continue
        if (result.get("stage"), result.get("week"), result.get("ordinal")) != ("decide", week, slot):
            raise ValueError("Commitment warning has a mismatched Saved Entry slot")
        for item in result.get("cutoff_attention", ()):
            if (not isinstance(item, dict) or not isinstance(item.get("editions"), (tuple, list))
                    or len(item["editions"]) != 2 or not isinstance(item.get("player_id"), str)):
                raise ValueError("Commitment warning has a mismatched Saved scope")
            a, b = item["editions"]
            pid = item["player_id"]
            if (a >= b or a not in current or b not in current or current[a][0] == current[b][0]
                    or (pid, a) not in confirmed or (pid, b) not in confirmed
                    or pid not in current[a][1] or pid not in current[b][1]):
                continue
            reason, timing = item["reason"], item["timing"]
            if reason not in ("potential_schedule_overlap", "travel_unresolved") or timing not in (
                "main_close", "final_commitment",
            ):
                raise ValueError("Commitment warning has an unrecognized Saved kind")
            warnings[(a, b, pid, timing)] = {
                "editions": [a, b], "player_id": pid, "reason": reason, "timing": timing,
                "warning_position": [week, slot],
            }
    if warnings:
        return {
            "schema_version": "gen2_saved_commitment_review_capability.v1",
            "saved_revision_id": runtime.head_id, "saved_root": runtime.head_root,
            "rows": [warnings[key] for key in sorted(warnings)],
        }
    return None


def _played_position(item):
    slot, _, record = item
    return record.week.ordinal, slot


def _sporting_state(player_id, last, progress, terminal_match_id):
    if last and last.result.loser_player_id == player_id:
        return "eliminated"
    if (last and last.result.winner_player_id == player_id
            and progress.champion_player_id == player_id and last.match_id == terminal_match_id):
        return "completed_champion"
    if last:
        return "advanced_in_owned_draw"
    return "drawn_without_accepted_match"


def _played_fact(item, player_id):
    if item is None:
        return None
    _, _, record = item
    return {
        "match_id": record.match_id, "position": list(_played_position(item)),
        "outcome": "win" if record.result.winner_player_id == player_id else "loss",
        "result_fingerprint": record.fingerprint,
    }


def _accepted_participation(source, source_play, target_play, player_id):
    """Retrospective facts: not an allocation, permission, excuse or sanction."""
    if {_played_position(item) for item in source_play} & {_played_position(item) for item in target_play}:
        raise ValueError("Commitment evidence cannot contain accepted play in two Editions in one physical slot")
    first_source = _played_fact(source_play[0] if source_play else None, player_id)
    first_target = _played_fact(target_play[0] if target_play else None, player_id)
    last_source = source["last_real_match"]
    relation = "not_yet_proven"
    if last_source is not None and first_target is not None:
        earlier_start, earlier_last, later_start = (
            _played_position(source_play[0]), _played_position(source_play[-1]), _played_position(target_play[0]),
        )
        if earlier_start < later_start < earlier_last:
            relation = "source_continued_after_target_started"
        elif earlier_last < later_start and source["sporting_state"] in ("eliminated", "completed_champion"):
            relation = "source_ended_before_target_started"
    return {"relation": relation, "first_source_match": first_source, "first_target_match": first_target}



def _side(runtime, edition_id, player_id, draw_fingerprint):
    if not native_qmain.owned_edition(runtime.native_qmain, edition_id):
        raise ValueError("Commitment review requires two owned Portfolio Editions")
    authority = next((row for row in runtime.signed.editions if row.edition.edition_id == edition_id), None)
    if not authority or not authority.canonical_binding or authority.edition.week != runtime.signed.week:
        raise ValueError("Commitment review requires two current Saved Edition Draws")
    draw, binding = authority.draw, authority.canonical_binding
    if not isinstance(binding.schedule, NativeCanonicalRoundSchedule) or draw.fingerprint != draw_fingerprint:
        raise ValueError("Commitment review requires the exact same-week Q/Main Draws")
    main_ids = set(binding.draw_input.direct_main_player_ids) | set(binding.draw_input.wild_card_player_ids)
    q_ids = set(binding.draw_input.qualification_player_ids)
    if player_id not in (main_ids | q_ids):
        raise ValueError("Commitment review requires a drawn participant in both Editions")
    nodes = {
        node.node_id: (bracket.draw_type, node.round_number)
        for bracket in (*draw.qualification_brackets, draw.main)
        for node in bracket.nodes
    }
    records = _records(runtime, edition_id, set(nodes))
    if any(slot.week.ordinal != authority.edition.week.ordinal or match.week.ordinal != slot.week.ordinal
           for slot, match in records.values()):
        raise ValueError("Commitment review cannot use accepted matches outside the owned play week")
    plan = binding.plan(draw)
    progress = native_progress(plan, tuple(row[1] for row in records.values()))
    personal = sorted(
        ((slot.number, record.sequence, record) for slot, record in records.values()
         if player_id in (record.result.player_a_id, record.result.player_b_id)),
        key=lambda row: (*_played_position(row), row[1]),
    )
    upcoming = [row for row in progress.ready_matches if player_id in row.player_ids]
    if len(upcoming) > 1:
        raise ValueError("Commitment review found multiple unresolved opponents for one player in an Edition")
    last = personal[-1][2] if personal else None
    scheduled = None
    stage = "main" if player_id in main_ids or player_id in dict(progress.qualification_winners).values() else "qualification"
    state = _sporting_state(player_id, last, progress, plan.topology.terminal_group_id)
    if upcoming:
        row = upcoming[0]
        if state in ("eliminated", "completed_champion"):
            raise ValueError("Commitment review found a schedule after terminal outcome")
        slots = binding.schedule.main if row.draw_type == "main" else binding.schedule.qualification
        number = slots[row.round_number - 1]
        scheduled = {
            "match_id": row.match_id, "draw_type": row.draw_type, "round": row.round_number,
            "position": [authority.edition.week.ordinal, number],
        }
    body = {
        "edition_id": edition_id, "draw_fingerprint": draw.fingerprint,
        "edition_authority_fingerprint": authority.execution_fingerprint, "sporting_state": state,
        "scheduled_start_position": [authority.edition.week.ordinal, binding.schedule.first_slot],
        "last_real_match": _played_fact(personal[-1] if personal else None, player_id),
        "known_unplayed_match": scheduled,
    }
    obligation = EntryObligation(
        player_id=player_id, edition_id=edition_id, field=stage,
        match_positions=(tuple(scheduled["position"]),) if scheduled else (),
        # No production authority currently records an explicit conditional
        # declaration. A real advance does not confer that legal entry state.
        still_competing_from=None,
    )
    return body, obligation, personal


def review(runtime, *, expected_revision_id, player_id, source_edition_id, target_edition_id,
           expected_source_draw, expected_target_draw):
    if (runtime.pending or runtime.head_id != expected_revision_id or runtime.pointer_id != runtime.branch_id
            or source_edition_id == target_edition_id or not isinstance(runtime.native_qmain, native_entry_portfolio.EntryPortfolio)):
        raise ValueError("Commitment review requires distinct owned Editions and the exact clean Saved revision")
    source, a, source_play = _side(runtime, source_edition_id, player_id, expected_source_draw)
    target, b, target_play = _side(runtime, target_edition_id, player_id, expected_target_draw)
    if source["scheduled_start_position"] >= target["scheduled_start_position"]:
        raise ValueError("Commitment review source must have the earlier exact scheduled start")
    entries, entry_position = native_entry_portfolio.saved_application_context(runtime)
    apps = {row.key: row for row in entries if row.player_id == player_id and row.status == "confirmed"}
    if (player_id, source_edition_id) not in apps or (player_id, target_edition_id) not in apps:
        raise ValueError("Commitment review requires two explicitly confirmed Saved applications")
    collisions = review_entry_obligations((a, b), apps)
    result = {
        "schema_version": "gen2_saved_commitment_review.v1",
        "run_id": runtime.run_id, "branch_id": runtime.pointer_id, "saved_revision_id": runtime.head_id,
        "saved_root": runtime.head_root, "player_id": player_id, "saved_application_position": entry_position,
        "source": source, "target": target,
        "accepted_participation": _accepted_participation(source, source_play, target_play, player_id),
        # No conclusion when either opponent/slot is unresolved. Even a
        # known different slot isn't evidence of travel feasibility.
        "same_known_match_slot": (bool(collisions) if source["known_unplayed_match"]
                                  and target["known_unplayed_match"] else None),
        "collision_position": source["known_unplayed_match"]["position"] if collisions else None,
        "conditional_declaration_verified": False, "travel_evaluated": False,
        "can_withdraw": False, "can_assign_sanction": False,
    }
    return {**result, "review_fingerprint": canonical_hash(result)}
