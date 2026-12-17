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
    progress = native_progress(binding.plan(draw), tuple(row[1] for row in records.values()))
    personal = sorted(
        ((slot.number, record.sequence, record) for slot, record in records.values()
         if player_id in (record.result.player_a_id, record.result.player_b_id)),
        key=lambda row: row[:2],
    )
    upcoming = [row for row in progress.ready_matches if player_id in row.player_ids]
    if len(upcoming) > 1:
        raise ValueError("Commitment review found multiple unresolved opponents for one player in an Edition")
    last_number, _, last = personal[-1] if personal else (None, None, None)
    scheduled = None
    stage = "main" if player_id in main_ids or player_id in dict(progress.qualification_winners).values() else "qualification"
    if last and last.result.loser_player_id == player_id:
        state = "eliminated"
    elif progress.champion_player_id == player_id:
        state = "completed_champion"
    elif last:
        state = "advanced_in_owned_draw"
    else:
        state = "drawn_without_accepted_match"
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
        "last_real_match": {
            "match_id": last.match_id, "position": [last.week.ordinal, last_number],
            "outcome": "win" if last.result.winner_player_id == player_id else "loss",
            "result_fingerprint": last.fingerprint,
        } if last else None,
        "known_unplayed_match": scheduled,
    }
    obligation = EntryObligation(
        player_id=player_id, edition_id=edition_id, field=stage,
        match_positions=(tuple(scheduled["position"]),) if scheduled else (),
        # No production authority currently records an explicit conditional
        # declaration. A real advance does not confer that legal entry state.
        still_competing_from=None,
    )
    return body, obligation


def review(runtime, *, expected_revision_id, player_id, source_edition_id, target_edition_id,
           expected_source_draw, expected_target_draw):
    if (runtime.pending or runtime.head_id != expected_revision_id or runtime.pointer_id != runtime.branch_id
            or source_edition_id == target_edition_id or not isinstance(runtime.native_qmain, native_entry_portfolio.EntryPortfolio)):
        raise ValueError("Commitment review requires distinct owned Editions and the exact clean Saved revision")
    source, a = _side(runtime, source_edition_id, player_id, expected_source_draw)
    target, b = _side(runtime, target_edition_id, player_id, expected_target_draw)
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
        # No conclusion when either opponent/slot is unresolved. Even a
        # known different slot isn't evidence of travel feasibility.
        "same_known_match_slot": (bool(collisions) if source["known_unplayed_match"]
                                  and target["known_unplayed_match"] else None),
        "collision_position": source["known_unplayed_match"]["position"] if collisions else None,
        "conditional_declaration_verified": False, "travel_evaluated": False,
        "can_withdraw": False, "can_assign_sanction": False,
    }
    return {**result, "review_fingerprint": canonical_hash(result)}
