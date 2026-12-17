"""Read-only Main-slot withdrawal review over one authenticated native Save."""

import json
from dataclasses import dataclass

from beta_engine.domain.matches.models import MatchTerminationReason
from beta_engine.domain.players.calendar_continuation_match import (
    CalendarContinuationMatch,
)
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
from beta_engine.domain.tournaments.entry_field import TournamentEntryField
from beta_engine.domain.tournaments.lucky_loser_authority import (
    TournamentLuckyLoserOrderAuthority,
    TournamentLuckyLoserOrderAuthorityBuilder,
    TournamentLuckyLoserQualificationMatchEvidence,
)
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalRoundSchedule,
    native_progress,
)
from beta_engine.domain.tournaments.replacement_cutoff_authority import (
    TournamentPlayedMatchCutoffEvidence,
    TournamentPlayerReplacementCutoffAuthority,
    TournamentPlayerReplacementCutoffAuthorityBuilder,
)
from beta_engine.experiment_gen2 import native_entry_portfolio, native_qmain
from beta_engine.experiment_gen2.native_post_draw_activation import signed_main_freeze
from beta_engine.experiment_gen2.native_post_draw_successor import (
    NativeFreezeActivation,
    NativeRepairAnchor,
)


@dataclass(frozen=True)
class ReviewRepairEvidence:
    anchor: NativeRepairAnchor
    field: TournamentEntryField
    order: TournamentLuckyLoserOrderAuthority
    withdrawn_cutoff: TournamentPlayerReplacementCutoffAuthority
    qualification_start: TournamentPlayerReplacementCutoffAuthority
    qualification_receipts: tuple[tuple[int, CalendarContinuationMatch], ...]
    freeze_activation: NativeFreezeActivation | None


def _records(runtime, edition_id, node_ids):
    records = {}
    for slot in runtime.saved.events:
        if not isinstance(slot, GlobalSlot):
            continue
        owned = {item.match_id for item in slot.scheduled if item.edition_id == edition_id}
        if not owned <= node_ids:
            raise ValueError("Saved slot evidence is detached from the Edition's exact Draw")
        if owned.intersection(slot.inherited_match_ids):
            raise ValueError("Withdrawal review does not yet support inherited match evidence")
        for match in slot.accepted:
            if match.match_id in owned:
                if match.match_id in records:
                    raise ValueError("Duplicate real match evidence for Draw review")
                records[match.match_id] = (slot, match)
    return records


def _cutoff(runtime, edition_id, player_id, records, scoped_nodes, draw_type="main"):
    played = []
    for match_id, (slot, match) in records.items():
        result = match.result
        if match_id not in scoped_nodes or player_id not in (result.winner_player_id, result.loser_player_id):
            continue
        won = result.winner_player_id == player_id
        played.append(TournamentPlayedMatchCutoffEvidence(
            match_id=match_id,
            week_ordinal=slot.week.ordinal,
            slot_id=f"native-slot:{slot.week.ordinal}:{slot.number}",
            slot_ordinal=slot.number,
            group_id=match_id,
            result_fingerprint=match.fingerprint,
            opponent_player_id=result.loser_player_id if won else result.winner_player_id,
            outcome="win" if won else "loss",
        ))
    return TournamentPlayerReplacementCutoffAuthorityBuilder.build(
        run_id=runtime.run_id, branch_id=runtime.branch_id, event_id=edition_id,
        player_id=player_id, played_matches=played, draw_type=draw_type,
    )


def _qualification(runtime, spec, authority, progress, records):
    draw, inputs = authority.draw, authority.canonical_binding.draw_input
    q_nodes = {node.node_id: (bracket.section_id or f"Q{index}", node.round_number)
               for index, bracket in enumerate(draw.qualification_brackets, start=1)
               for node in bracket.nodes}
    played = tuple(records[mid][1] for mid in sorted(q_nodes.keys() & records.keys()))
    if not played:
        return "qualification_not_started", None
    if progress.main_blocked_by_qualification:
        return "qualification_in_progress", None
    # The published ordered loss set needs every relevant terminal. Do not
    # approximate the Master policy with a retirement or a structural BYE.
    if len(played) != len(q_nodes) or any(row.result.termination_reason != MatchTerminationReason.COMPLETED
                                        for row in played):
        return "qualification_loss_evidence_unsupported", None
    ranking = native_entry_portfolio._ranking_authority(
        spec, runtime.signed, native_entry_portfolio._snapshot(runtime, spec), authority.created_command_id,
    )
    if (ranking.fingerprint != inputs.tournament_ranking_authority_fingerprint
            or ranking.ranking_snapshot_fingerprint != inputs.ranking_snapshot_fingerprint):
        raise ValueError("Withdrawal review could not recover the exact frozen Draw ranking")
    ranked = {row.player_id for row in ranking.ranking_snapshot.rows}
    if any(row.result.loser_player_id not in ranked for row in played):
        return "qualification_loser_not_ranked", None
    order = TournamentLuckyLoserOrderAuthorityBuilder.build(
        draw=draw, tournament_ranking_authority=ranking,
        completed_qualification_matches=tuple(TournamentLuckyLoserQualificationMatchEvidence(
            match_id=row.match_id, section_id=q_nodes[row.match_id][0], round_number=q_nodes[row.match_id][1],
            winner_player_id=row.result.winner_player_id, loser_player_id=row.result.loser_player_id,
            result_fingerprint=row.fingerprint,
        ) for row in played),
    )
    return "qualification_order_bound", order


def _reviewable(runtime, authority):
    """One support gate for the current inspection selector and exact review."""
    if not authority or not authority.canonical_binding or not authority.edition.ranked:
        return False
    return (authority.edition.week.ordinal >= runtime.signed.week.ordinal
            and isinstance(authority.canonical_binding.schedule, NativeCanonicalRoundSchedule)
            and bool(authority.draw.qualification_brackets)
            and native_qmain.owned_edition(runtime.native_qmain, authority.edition.edition_id) is not None)


def inspection_selectors(runtime):
    """Publish authenticated exact Draw identities, never withdrawal availability."""
    if runtime.pending or runtime.pointer_id != runtime.branch_id or not isinstance(
        runtime.native_qmain, native_entry_portfolio.EntryPortfolio
    ):
        return None
    editions = {}
    for authority in runtime.signed.editions:
        edition_id = authority.edition.edition_id
        if _reviewable(runtime, authority):
            editions[edition_id] = {
                "draw_fingerprint": authority.draw.fingerprint,
                "physical_main_slots": [row.slot_index for row in authority.draw.main.slots],
            }
    if editions:
        return {"saved_root": runtime.head_root, "editions": editions}
    return None


def review(
    runtime, *, expected_revision_id, edition_id, physical_slot_index, expected_draw_fingerprint,
):
    return review_with_evidence(
        runtime, expected_revision_id=expected_revision_id, edition_id=edition_id,
        physical_slot_index=physical_slot_index, expected_draw_fingerprint=expected_draw_fingerprint,
    )[0]


def review_with_evidence(runtime, *, expected_revision_id, edition_id, physical_slot_index, expected_draw_fingerprint):
    if runtime.pending or runtime.head_id != expected_revision_id:
        raise ValueError("Withdrawal review requires the exact clean Saved revision")
    if runtime.pointer_id != runtime.branch_id:
        raise ValueError("Withdrawal review does not yet support inherited Branches")
    if not isinstance(runtime.native_qmain, native_entry_portfolio.EntryPortfolio):
        raise TypeError("Withdrawal review requires a native Entry Portfolio")
    authority = next((row for row in runtime.signed.editions if row.edition.edition_id == edition_id), None)
    if not _reviewable(runtime, authority) or authority.draw.fingerprint != expected_draw_fingerprint:
        raise ValueError("Withdrawal review requires the exact current or upcoming same-week Q/Main Draw")
    spec = native_qmain.owned_edition(runtime.native_qmain, edition_id)
    draw, binding = authority.draw, authority.canonical_binding
    position = next((row for row in draw.main.slots if row.slot_index == physical_slot_index), None)
    if position is None:
        raise ValueError("Main slot is outside this exact Draw")
    main_nodes = {node.node_id for node in draw.main.nodes}
    q_nodes = {node.node_id for b in draw.qualification_brackets for node in b.nodes}
    node_ids = main_nodes | q_nodes
    records = _records(runtime, edition_id, node_ids)
    progress = native_progress(binding.plan(draw), tuple(row[1] for row in records.values()))
    if position.entrant_kind == "player":
        player_id = position.player_id
    elif position.entrant_kind == "qualifier_placeholder":
        player_id = dict(progress.qualification_winners).get(position.placeholder_id)
    else:
        player_id = None
    cutoff = _cutoff(runtime, edition_id, player_id, records, main_nodes) if player_id else None
    order, qualification_status = None, "not_requested_for_closed_or_unoccupied_slot"
    if not player_id:
        disposition = "slot_not_occupied"
    elif progress.champion_player_id:
        disposition = "edition_complete"
    elif cutoff.status != "replacement_open":
        disposition = cutoff.status
    else:
        qualification_status, order = _qualification(runtime, spec, authority, progress, records)
        disposition = ("availability_and_policy_required" if order
                       else "replacement_review_blocked")
    repair = None
    if (order and position.player_id in binding.draw_input.direct_main_player_ids
            and authority.edition.week == runtime.signed.week
            and 0 < runtime.signed.slot_cursor < min(binding.schedule.main)
            and not (main_nodes & records.keys())):
        ordered_q = sorted(((slot.number, mid, match) for mid, (slot, match) in records.items() if mid in q_nodes),
                           key=lambda row: row[:2])
        first_id, first_result = ordered_q[0][1:]
        start = _cutoff(
            runtime, edition_id, first_result.result.winner_player_id, records, {first_id}, draw_type="qualification",
        )
        anchor = NativeRepairAnchor(
            run_id=runtime.run_id, branch_id=runtime.pointer_id, edition_id=edition_id,
            saved_revision_id=runtime.head_id, saved_root=runtime.head_root,
            edition_authority_fingerprint=authority.execution_fingerprint, draw_fingerprint=draw.fingerprint,
            requested_physical_slot=position.slot_index, withdrawn_player_id=position.player_id,
            qualification_receipts_fingerprint=canonical_hash([
                (number, mid, match.fingerprint) for number, mid, match in ordered_q
            ]),
            qualification_start_fingerprint=start.fingerprint,
            order_fingerprint=order.fingerprint, main_cutoff_fingerprint=cutoff.fingerprint,
            week_ordinal=runtime.signed.week.ordinal, saved_slot_cursor=runtime.signed.slot_cursor,
        )
        receipt = native_entry_portfolio.receipt(runtime, authority.created_command_id)
        if not receipt or receipt.result.get("adopted_source_plan_fingerprint") != binding.source_plan_fingerprint:
            raise ValueError("Withdrawal successor lacks the exact signed Draw receipt")
        field = TournamentEntryField.model_validate_json(json.dumps(receipt.result.get("approved_field")))
        if field.fingerprint != binding.draw_input.entry_field_fingerprint:
            raise ValueError("Withdrawal successor receipt differs from the original Draw Entry Field")
        repair = ReviewRepairEvidence(
            anchor, field, order, cutoff, start, tuple((slot, match) for slot, _, match in ordered_q),
            signed_main_freeze(runtime, spec, authority, anchor),
        )
    body = {
        "schema_version": "gen2_post_draw_withdrawal_review.v1",
        "run_id": runtime.run_id,
        "branch_id": runtime.pointer_id,
        "saved_revision_id": runtime.head_id,
        "saved_root": runtime.head_root,
        "edition_id": edition_id,
        "edition_authority_fingerprint": authority.execution_fingerprint,
        "draw_fingerprint": draw.fingerprint,
        "physical_main_slot": {
            "index": position.slot_index, "player_id": player_id, "entrant_kind": position.entrant_kind,
            "placeholder_id": position.placeholder_id, "seed_number": position.seed_number,
        },
        "replacement_cutoff": cutoff.model_dump(mode="json") if cutoff else None,
        "qualification_status": qualification_status,
        "lucky_loser_order": order.model_dump(mode="json") if order else None,
        "disposition": disposition,
        "draw_freeze_inferred": False,
        "availability_evaluated": False,
        "can_execute": False,
    }
    if repair:
        # A stable exact anchor only, not a phase/availability or permission claim.
        body["repair_anchor_fingerprint"] = repair.anchor.fingerprint
    return {**body, "review_fingerprint": canonical_hash(body)}, repair
