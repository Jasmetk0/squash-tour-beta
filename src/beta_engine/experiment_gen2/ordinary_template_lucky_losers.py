"""Reconstruct the existing LL order at a clean Saved position. No slot mutation."""

from beta_engine.domain.matches import MatchTerminationReason
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.lucky_loser_authority import (
    TournamentLuckyLoserAutoByeTerminalEvidence, TournamentLuckyLoserOrderAuthorityBuilder,
    TournamentLuckyLoserQualificationMatchEvidence,
)
from beta_engine.domain.tournaments.native_canonical_knockout import native_progress
from beta_engine.experiment_gen2.ordinary_template_publication import verify_saved_template_draw


def _qualification_records(runtime, plan, draw):
    nodes = {node.node_id for bracket in draw.qualification_brackets for node in bracket.nodes}
    ids = tuple(p.match_id for p in plan.topology.plans if p.match_id in nodes)
    try:
        records = tuple(
            match for i in range(0, len(ids), 64)
            for match in runtime.match_details(ids[i:i+64])
        )
    except KeyError as exc:
        raise ValueError("LL_REQUIRES_ALL_PLAYED_QUALIFICATION_MATCHES") from exc
    progress = native_progress(plan, records)
    if progress.main_blocked_by_qualification or len(progress.qualification_winners) != len(draw.qualification_brackets):
        raise ValueError("LL_INCOMPLETE_QUALIFICATION")
    return records


def _auto_terminals(draw, topology):
    winners = dict(topology.bye_winners)
    for index, bracket in enumerate(draw.qualification_brackets, 1):
        terminal = max(bracket.nodes, key=lambda node: (node.round_number, node.round_sequence))
        if terminal.node_id in winners:
            yield TournamentLuckyLoserAutoByeTerminalEvidence(
                section_id=bracket.section_id or f"Q{index}", match_id=terminal.node_id,
                winner_player_id=winners[terminal.node_id], qualification_bracket_fingerprint=bracket.fingerprint,
            )


def _evidence(record, position):
    section, number = position
    result = record.result
    loser, = {result.player_a_id, result.player_b_id} - {result.winner_player_id}
    return TournamentLuckyLoserQualificationMatchEvidence(
        match_id=record.match_id, section_id=section, round_number=number,
        winner_player_id=result.winner_player_id, loser_player_id=loser,
        result_fingerprint=canonical_hash(result.model_dump(mode="json")),
    )


def _played_order(draw, ranking, topology, records):
    """Keep terminal evidence even when a retirement confers no LL eligibility (§15.8)."""
    nodes = {
        node.node_id: (bracket.section_id or f"Q{number}", node.round_number)
        for number, bracket in enumerate(draw.qualification_brackets, 1)
        for node in bracket.nodes
    }
    played = tuple(_evidence(record, nodes[record.match_id]) for record in records)
    order = TournamentLuckyLoserOrderAuthorityBuilder.build(
        draw=draw, tournament_ranking_authority=ranking, completed_qualification_matches=played,
        auto_bye_terminal_evidence=tuple(_auto_terminals(draw, topology)),
    )
    eligible = {r.match_id for r in records if r.result.termination_reason == MatchTerminationReason.COMPLETED}
    if len(eligible) == len(records):
        return order
    kept = (row for row in order.candidates if row.elimination_match_id in eligible)
    candidates = tuple(row.model_copy(update={"priority_ordinal": i}) for i, row in enumerate(kept, 1))
    filtered = order.model_copy(update={"candidates": candidates})
    return type(order).model_validate_json(filtered.model_dump_json())


def _order_publication(runtime, observed, verified):
    inputs = observed.draw_input
    if inputs.tournament_ranking_authority_fingerprint == verified.publication.fingerprint:
        return verified.publication
    from beta_engine.experiment_gen2 import native_qmain, native_phase_rankings
    from beta_engine.experiment_gen2.native_entry_portfolio import PhasePortfolioEdition

    pilot = runtime.native_qmain
    spec = native_qmain.owned_edition(pilot, inputs.event_id)
    if not isinstance(spec, PhasePortfolioEdition):
        raise ValueError("LL_EXPLICIT_RANKING_ROLE_REQUIRED")
    pubs = native_phase_rankings.for_draw(runtime, pilot, spec, inputs.committed_by_command_id, pilot.fingerprint)
    if (pubs.fingerprint != inputs.tournament_ranking_authority_fingerprint
            or pubs.ranking_snapshot_fingerprint != inputs.ranking_snapshot_fingerprint):
        raise ValueError("LL_PHASE_BINDING_MISMATCH")
    return pubs.lucky_loser_publication()


def _saved_qualification(runtime, request, observed, *, ranking_policy_sha256):
    """Use only the original signed tournament ranking and actual Q elimination records."""
    if runtime.pending or runtime.sink.pending or runtime.store.db.in_transaction:
        raise ValueError("LL_REQUIRES_CLEAN_HEAD")
    runtime._check_head()
    before = runtime.head_id, runtime.head_root
    verified = verify_saved_template_draw(
        runtime, request, observed, ranking_policy_sha256=ranking_policy_sha256,
    )
    authority = runtime.history_edition(verified.draw.event_id)
    if authority is None or authority.canonical_binding != observed or authority.draw != verified.draw:
        raise ValueError("LL_SAVED_DRAW_MISMATCH")
    plan = authority.canonical_binding.plan(verified.draw)
    records = _qualification_records(runtime, plan, verified.draw)
    ranking = _order_publication(runtime, observed, verified)
    order = _played_order(verified.draw, ranking, plan.topology, records)
    runtime._check_head()
    if before != (runtime.head_id, runtime.head_root):
        raise ValueError("LL_SAVED_HEAD_CHANGED")
    return verified, order, records


def saved_lucky_loser_order(runtime, request, observed, *, ranking_policy_sha256):
    """Rank eligible losers against the original signed tournament publication."""
    _, order, _ = _saved_qualification(runtime, request, observed, ranking_policy_sha256=ranking_policy_sha256)
    return order
