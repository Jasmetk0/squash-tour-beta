"""Reconstruct the existing LL order at a clean Saved position. No slot mutation."""

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.lucky_loser_authority import (
    TournamentLuckyLoserOrderAuthorityBuilder, TournamentLuckyLoserQualificationMatchEvidence,
)
from beta_engine.domain.tournaments.native_canonical_knockout import native_progress
from beta_engine.experiment_gen2.ordinary_template_publication import verify_saved_template_draw


def _qualification_records(runtime, plan, draw):
    nodes = {
        node.node_id: (bracket.section_id or f"Q{number}", node.round_number)
        for number, bracket in enumerate(draw.qualification_brackets, 1)
        for node in bracket.nodes
    }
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
    return tuple(_evidence(record, nodes[record.match_id]) for record in records)


def _evidence(record, position):
    section, number = position
    result = record.result
    loser, = {result.player_a_id, result.player_b_id} - {result.winner_player_id}
    return TournamentLuckyLoserQualificationMatchEvidence(
        match_id=record.match_id, section_id=section, round_number=number,
        winner_player_id=result.winner_player_id, loser_player_id=loser,
        result_fingerprint=canonical_hash(result.model_dump(mode="json")),
    )


def saved_lucky_loser_order(runtime, request, observed, *, ranking_policy_sha256):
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
    order = TournamentLuckyLoserOrderAuthorityBuilder.build(
        draw=verified.draw, tournament_ranking_authority=verified.publication,
        completed_qualification_matches=records,
    )
    runtime._check_head()
    if before != (runtime.head_id, runtime.head_root):
        raise ValueError("LL_SAVED_HEAD_CHANGED")
    return order
