"""Native Gen II L5 post-draw withdrawal and repair integration.

Delegates all sporting replacement rules strictly to the canonical domain
authorities (RWC, Q-RWC backfill/Q-BYE, pre-Q promotion, Lucky Loser vacancy+fill,
external reserve, and late Main BYE) while binding every step to real L5
GlobalSlot match evidence and Saved receipt provenance.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from pydantic import Field, model_validator

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.tournaments.canonical_knockout_feeders import (
    freeze_knockout_feeder_plan,
)
from beta_engine.domain.tournaments.draw_authority import (
    TournamentDrawAuthority,
    TournamentDrawType,
)
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthority,
    TournamentDrawInputAuthorityBuilder,
)
from beta_engine.domain.tournaments.draw_process_authority import (
    TournamentDrawProcessAuthority,
    TournamentDrawProcessWindowPolicy,
)
from beta_engine.domain.tournaments.draw_revision_authority import (
    TournamentDrawRevision,
    TournamentDrawRevisionBuilder,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryField
from beta_engine.domain.tournaments.fax_reference_player_draw import (
    FaxReferencePlayerDraw,
)
from beta_engine.domain.tournaments.lucky_loser_authority import (
    TournamentLuckyLoserAutoByeTerminalEvidence,
    TournamentLuckyLoserFillAuthorityBuilder,
    TournamentLuckyLoserOrderAuthority,
    TournamentLuckyLoserOrderAuthorityBuilder,
    TournamentLuckyLoserQualificationMatchEvidence,
    TournamentLuckyLoserVacancyAuthorityBuilder,
)
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalDrawBinding,
    native_progress,
)
from beta_engine.domain.tournaments.post_draw_wild_card_repair import (
    TournamentPostDrawWildCardRepairAuthorityBuilder,
)
from beta_engine.domain.tournaments.qualification_wild_card_authority import (
    QualificationWildCardAuthority,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)
from beta_engine.domain.tournaments.replacement_cutoff_authority import (
    TournamentPlayedMatchCutoffEvidence,
    TournamentPlayerReplacementCutoffAuthority,
    TournamentPlayerReplacementCutoffAuthorityBuilder,
)
from beta_engine.domain.tournaments.replacement_source_authority import (
    TournamentDrawStartEvidence,
    TournamentReplacementSourceAuthorityBuilder,
)
from beta_engine.domain.tournaments.wild_card_authority import (
    TournamentWildCardAuthority,
)
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.native_post_draw_repair_verify import (
    RepairVerificationRequest,
    verify_repaired_draw,
)

__all__ = [
    "SCHEMA",
    "STAGE",
    "ApplyRepairRequest",
    "PortfolioPostDrawRepairCommand",
    "RepairVerificationRequest",
    "apply_admin",
    "verify_repaired_draw",
]

SCHEMA = "native_entry_portfolio_post_draw_repair.v1"
STAGE = "post-draw-withdrawal"
_DEFAULT_PROCESS_WINDOWS = 3


def _is_normalized_id(value: str) -> bool:
    return bool(value) and value == value.strip()


class PortfolioPostDrawRepairCommand(FrozenInput):
    schema_version: Literal["native_entry_portfolio_post_draw_repair.v1"] = SCHEMA
    stage: Literal["post-draw-withdrawal"] = STAGE
    edition_id: str = Field(min_length=1, max_length=128)
    withdrawn_player_id: str = Field(min_length=1, max_length=128)
    unavailable_player_ids: tuple[str, ...] = Field(default=(), max_length=128)
    main_process_window_ordinal: int = Field(ge=1, le=_DEFAULT_PROCESS_WINDOWS)
    qualification_process_window_ordinal: int | None = Field(
        default=None, ge=1, le=_DEFAULT_PROCESS_WINDOWS
    )
    repair_draw_seed: int | None = Field(default=None, ge=0)
    reason_category: Literal[
        "injury", "illness", "personal", "travel", "ineligible", "other"
    ] = "injury"

    @model_validator(mode="after")
    def validate_command(self) -> PortfolioPostDrawRepairCommand:
        all_ids = (self.edition_id, self.withdrawn_player_id, *self.unavailable_player_ids)
        if not all(_is_normalized_id(item) for item in all_ids):
            raise ValueError("Post-draw repair identifiers must be normalized non-empty strings")
        if tuple(sorted(set(self.unavailable_player_ids))) != self.unavailable_player_ids:
            raise ValueError("Post-draw repair unavailable_player_ids must be sorted and unique")
        if self.withdrawn_player_id in self.unavailable_player_ids:
            raise ValueError("Withdrawn player cannot also be listed in unavailable_player_ids")
        return self


@dataclass(frozen=True, slots=True)
class ApplyRepairRequest:
    rt: Any
    pilot: Any
    state: Any
    authority: Any
    command: Any


@dataclass(frozen=True, slots=True)
class _EditionMatchLog:
    all_matches: tuple[Any, ...]
    q_matches: tuple[Any, ...]
    main_matches: tuple[Any, ...]
    slot_meta: dict[str, tuple[int, str, int]]


@dataclass(frozen=True, slots=True)
class _RepairContext:
    intent: PortfolioPostDrawRepairCommand
    command_id: str
    sequence: int
    draw: TournamentDrawAuthority
    draw_input: TournamentDrawInputAuthority
    base_field: TournamentEntryField
    base_wc: TournamentWildCardAuthority | None
    base_q_wc: QualificationWildCardAuthority | None
    process: TournamentDrawProcessAuthority
    cutoff: TournamentPlayerReplacementCutoffAuthority
    q_start: TournamentPlayerReplacementCutoffAuthority | None
    main_start: TournamentPlayerReplacementCutoffAuthority | None
    ll_order: TournamentLuckyLoserOrderAuthority | None
    qualification_started: bool


def _process_authority(
    draw: TournamentDrawAuthority, draw_command_id: str
) -> TournamentDrawProcessAuthority:
    policy = TournamentDrawProcessWindowPolicy.from_window_count(_DEFAULT_PROCESS_WINDOWS)
    return TournamentDrawProcessAuthority(
        run_id=draw.run_id,
        branch_id=draw.branch_id,
        event_id=draw.event_id,
        configured_by_command_id=draw_command_id,
        draw_authority_fingerprint=draw.fingerprint,
        qualification=policy if draw.qualification_brackets else None,
        main=policy,
    )


def _iter_edition_slot_records(rt, edition_id: str):
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

    slots = (event for event in rt.cp.events if isinstance(event, GlobalSlot))
    for event in slots:
        scheduled = {m.match_id for m in event.scheduled if m.edition_id == edition_id}
        meta = (event.week.ordinal, f"w{event.week.ordinal}:s{event.number}", event.number)
        yield from ((rec, meta) for rec in event.accepted if rec.match_id in scheduled)


def _edition_slot_matches(rt, authority) -> _EditionMatchLog:
    eid = authority.edition.edition_id
    q_nodes = {
        node.node_id
        for bracket in authority.draw.qualification_brackets
        for node in bracket.nodes
    }
    main_nodes = {node.node_id for node in authority.draw.main.nodes}
    all_matches, q_matches, main_matches = [], [], []
    slot_meta: dict[str, tuple[int, str, int]] = {}
    for record, meta in _iter_edition_slot_records(rt, eid):
        all_matches.append(record)
        slot_meta[record.match_id] = meta
        if record.match_id in q_nodes:
            q_matches.append(record)
        elif record.match_id in main_nodes:
            main_matches.append(record)
    return _EditionMatchLog(
        all_matches=tuple(all_matches),
        q_matches=tuple(q_matches),
        main_matches=tuple(main_matches),
        slot_meta=slot_meta,
    )


def _played_evidence_for(
    player_id: str, matches, slot_meta
) -> tuple[TournamentPlayedMatchCutoffEvidence, ...]:
    items = []
    for match in matches:
        res = match.result
        if player_id not in (res.player_a_id, res.player_b_id):
            continue
        week_ord, slot_id, slot_ord = slot_meta[match.match_id]
        opponent = res.player_b_id if res.player_a_id == player_id else res.player_a_id
        outcome = "win" if res.winner_player_id == player_id else "loss"
        items.append(
            TournamentPlayedMatchCutoffEvidence(
                match_id=match.match_id,
                week_ordinal=week_ord,
                slot_id=slot_id,
                slot_ordinal=slot_ord,
                group_id=match.match_id,
                result_fingerprint=match.fingerprint,
                opponent_player_id=opponent,
                outcome=outcome,
            )
        )
    return tuple(items)


def _cutoff_for(
    authority,
    player_id: str,
    draw_type: TournamentDrawType,
    log: _EditionMatchLog,
) -> TournamentPlayerReplacementCutoffAuthority:
    matches = log.q_matches if draw_type == "qualification" else log.main_matches
    return TournamentPlayerReplacementCutoffAuthorityBuilder.build(
        run_id=authority.draw.run_id,
        branch_id=authority.draw.branch_id,
        event_id=authority.draw.event_id,
        player_id=player_id,
        played_matches=_played_evidence_for(player_id, matches, log.slot_meta),
        draw_type=draw_type,
    )


def _first_started_evidence(
    authority, draw_type: TournamentDrawType, log: _EditionMatchLog
) -> TournamentPlayerReplacementCutoffAuthority | None:
    matches = log.q_matches if draw_type == "qualification" else log.main_matches
    if not matches:
        return None
    ordered = sorted(
        matches,
        key=lambda m: (log.slot_meta[m.match_id][0], log.slot_meta[m.match_id][2], m.match_id),
    )
    first_player = ordered[0].result.winner_player_id
    return _cutoff_for(authority, first_player, draw_type, log)


def _qualification_node_topology(draw: TournamentDrawAuthority):
    node_meta: dict[str, tuple[str, int]] = {}
    terminals: dict[str, tuple[str, object]] = {}
    for index, bracket in enumerate(draw.qualification_brackets, start=1):
        section_id = bracket.section_id or f"Q{index}"
        for node in bracket.nodes:
            node_meta[node.node_id] = (section_id, node.round_number)
        terminal = max(bracket.nodes, key=lambda n: (n.round_number, n.round_sequence))
        terminals[section_id] = (terminal.node_id, bracket)
    return node_meta, terminals


def _lucky_loser_order(
    authority,
    ranking_authority: TournamentRankingSnapshotAuthority,
    q_matches,
    progress,
) -> TournamentLuckyLoserOrderAuthority | None:
    if progress.main_blocked_by_qualification or not authority.draw.qualification_brackets:
        return None
    node_meta, terminals = _qualification_node_topology(authority.draw)
    completed = tuple(
        TournamentLuckyLoserQualificationMatchEvidence(
            match_id=match.match_id,
            section_id=node_meta[match.match_id][0],
            round_number=node_meta[match.match_id][1],
            winner_player_id=match.result.winner_player_id,
            loser_player_id=match.result.loser_player_id,
            result_fingerprint=match.fingerprint,
        )
        for match in q_matches
    )
    played_ids = {match.match_id for match in q_matches}
    q_winners = dict(progress.qualification_winners)
    auto_byes = tuple(
        TournamentLuckyLoserAutoByeTerminalEvidence(
            match_id=tid,
            section_id=sid,
            qualification_bracket_fingerprint=bracket.fingerprint,
            winner_player_id=q_winners[sid],
        )
        for sid, (tid, bracket) in terminals.items()
        if tid not in played_ids and sid in q_winners
    )
    return TournamentLuckyLoserOrderAuthorityBuilder.build(
        draw=authority.draw,
        tournament_ranking_authority=ranking_authority,
        completed_qualification_matches=completed,
        auto_bye_terminal_evidence=auto_byes,
    )


def _below_cut_backfill(ctx: _RepairContext, unavailable: set[str]) -> str | None:
    if ctx.base_q_wc is not None:
        pool = ctx.base_q_wc.below_cut_player_ids
    elif ctx.base_wc is not None:
        pool = ctx.base_wc.adjusted_below_qualification_cut_player_ids
    else:
        pool = ctx.base_field.below_qualification_cut_player_ids
    active = (
        set(ctx.draw_input.direct_main_player_ids)
        | set(ctx.draw_input.wild_card_player_ids)
        | set(ctx.draw_input.qualification_player_ids)
        | set(ctx.draw_input.lucky_loser_player_ids)
    )
    return next((p for p in pool if p not in unavailable and p not in active), None)


def _is_q_full_redraw(ctx: _RepairContext, q_window: int | None) -> bool:
    if q_window is None:
        return False
    return (
        ctx.process.phase_for(draw_type="qualification", process_window_ordinal=q_window)
        == "full_redraw"
    )


def _rwc_unavailable_ids(ctx: _RepairContext) -> tuple[str, ...]:
    unavailable = set(ctx.intent.unavailable_player_ids)
    if ctx.qualification_started:
        unavailable.update(
            slot.player_id
            for bracket in ctx.draw.qualification_brackets
            for slot in bracket.slots
            if slot.player_id is not None
        )
    return tuple(sorted(unavailable))


def _build_rwc_authority(ctx: _RepairContext):
    assert ctx.base_wc is not None
    try:
        return TournamentPostDrawWildCardRepairAuthorityBuilder.build(
            predecessor=ctx.draw,
            predecessor_draw_input=ctx.draw_input,
            base_wild_card_authority=ctx.base_wc,
            command_id=ctx.command_id,
            withdrawn_player_id=ctx.intent.withdrawn_player_id,
            unavailable_player_ids=_rwc_unavailable_ids(ctx),
            replacement_cutoff_authority=ctx.cutoff,
            qualification_wild_card_authority=ctx.base_q_wc,
        )
    except ValueError as exc:
        if "ordinary replacement fallback is required" in str(exc):
            return None
        raise


def _rwc_q_window(ctx: _RepairContext, cross_draw: bool) -> tuple[int | None, bool]:
    if not cross_draw:
        return None, False
    q_window = ctx.intent.qualification_process_window_ordinal
    if q_window is None:
        raise ValueError("Qualification RWC promotion requires qualification_process_window_ordinal")
    return q_window, _is_q_full_redraw(ctx, q_window)


def _try_rwc_repair(ctx: _RepairContext) -> TournamentDrawRevision | None:
    main_phase = ctx.process.phase_for(
        draw_type="main", process_window_ordinal=ctx.intent.main_process_window_ordinal
    )
    if main_phase != "draw_frozen":
        raise ValueError("Post-draw RWC repair requires frozen Main process window")
    wc_repair = _build_rwc_authority(ctx)
    if wc_repair is None:
        return None
    cross_draw = wc_repair.replacement_source == "qualification"
    q_window, q_full_redraw = _rwc_q_window(ctx, cross_draw)
    q_repl = wc_repair.replacement_player_id if cross_draw else None
    q_backfill = wc_repair.qualification_backfill_player_id if cross_draw else None
    successor_input = TournamentDrawInputAuthorityBuilder.build_post_draw_wild_card_repair(
        previous=ctx.draw_input,
        command_id=ctx.command_id,
        withdrawn_player_id=wc_repair.withdrawn_player_id,
        replacement_player_id=wc_repair.replacement_player_id,
        repair_authority_fingerprint=wc_repair.fingerprint,
        qualification_replacement_player_id=q_repl,
        qualification_backfill_player_id=q_backfill,
        main_vacated_seed_number=wc_repair.vacated_main_seed_number,
        qualification_vacated_seed_number=wc_repair.vacated_qualification_seed_number,
        qualification_full_redraw_reseed=q_full_redraw,
    )
    return TournamentDrawRevisionBuilder.build_frozen_wild_card_repair(
        predecessor=ctx.draw,
        successor_field=ctx.base_field,
        successor_draw_input=successor_input,
        process_authority=ctx.process,
        main_process_window_ordinal=ctx.intent.main_process_window_ordinal,
        qualification_process_window_ordinal=q_window,
        repair_draw_seed=ctx.intent.repair_draw_seed if q_full_redraw else None,
        sequence=ctx.sequence,
        command_id=ctx.command_id,
        wild_card_repair_authority=wc_repair,
    )


def _find_q_slot(draw: TournamentDrawAuthority, player_id: str):
    return next(
        (
            slot
            for bracket in draw.qualification_brackets
            for slot in bracket.slots
            if slot.player_id == player_id
        ),
        None,
    )


def _build_pre_q_promotion_revision(
    ctx: _RepairContext, source
) -> tuple[TournamentDrawRevision, ...]:
    assert source.selected_player_id is not None
    slot = ctx.draw.main.slots[source.physical_slot_index - 1]
    q_match = _find_q_slot(ctx.draw, source.selected_player_id)
    promoted_from_q = q_match is not None
    q_window = ctx.intent.qualification_process_window_ordinal if promoted_from_q else None
    if promoted_from_q and q_window is None:
        raise ValueError("Pre-Q promotion from Qualification requires qualification_process_window_ordinal")
    q_full_redraw = promoted_from_q and _is_q_full_redraw(ctx, q_window)
    unavailable = (
        set(ctx.intent.unavailable_player_ids)
        | set(ctx.draw_input.withdrawn_player_ids)
        | {ctx.intent.withdrawn_player_id, source.selected_player_id}
    )
    q_backfill = _below_cut_backfill(ctx, unavailable) if promoted_from_q else None
    successor_input = TournamentDrawInputAuthorityBuilder.build_source_bound_pre_q_promotion(
        previous=ctx.draw_input,
        command_id=ctx.command_id,
        withdrawn_player_id=ctx.intent.withdrawn_player_id,
        promoted_player_id=source.selected_player_id,
        replacement_source_authority_fingerprint=source.fingerprint,
        main_vacated_seed_number=slot.seed_number,
        qualification_backfill_player_id=q_backfill,
        qualification_vacated_seed_number=q_match.seed_number if q_match is not None else None,
        qualification_full_redraw_reseed=q_full_redraw,
    )
    revision = TournamentDrawRevisionBuilder.build_source_bound_pre_q_promotion(
        predecessor=ctx.draw,
        successor_field=ctx.base_field,
        successor_draw_input=successor_input,
        process_authority=ctx.process,
        main_process_window_ordinal=ctx.intent.main_process_window_ordinal,
        qualification_process_window_ordinal=q_window,
        sequence=ctx.sequence,
        command_id=ctx.command_id,
        repair_draw_seed=ctx.intent.repair_draw_seed if q_full_redraw else None,
        replacement_source_authority=source,
    )
    return (revision,)


def _build_ll_vacancy_revision(ctx: _RepairContext, source) -> TournamentDrawRevision:
    assert ctx.q_start is not None
    ll_ordinal = len(ctx.draw_input.lucky_loser_placeholder_ids) + 1
    q_origin = tuple(
        slot.player_id
        for bracket in ctx.draw.qualification_brackets
        for slot in bracket.slots
        if slot.player_id is not None
    )
    ll_source = (
        source
        if ctx.intent.withdrawn_player_id in set(ctx.draw_input.wild_card_player_ids)
        else None
    )
    vacancy_auth = TournamentLuckyLoserVacancyAuthorityBuilder.build(
        predecessor=ctx.draw,
        predecessor_draw_input=ctx.draw_input,
        command_id=ctx.command_id,
        withdrawn_player_id=ctx.intent.withdrawn_player_id,
        lucky_loser_ordinal=ll_ordinal,
        withdrawn_player_cutoff_authority=ctx.cutoff,
        qualification_start_authority=ctx.q_start,
        qualification_origin_player_ids=q_origin,
        replacement_source_authority=ll_source,
    )
    vacancy_input = TournamentDrawInputAuthorityBuilder.build_lucky_loser_vacancy(
        previous=ctx.draw_input,
        command_id=ctx.command_id,
        withdrawn_player_id=ctx.intent.withdrawn_player_id,
        placeholder_id=vacancy_auth.placeholder_id,
        vacated_main_seed_number=vacancy_auth.vacated_main_seed_number,
        replacement_source_authority_fingerprint=(
            ll_source.fingerprint if ll_source is not None else None
        ),
    )
    return TournamentDrawRevisionBuilder.build_frozen_lucky_loser_vacancy(
        predecessor=ctx.draw,
        successor_field=ctx.base_field,
        successor_draw_input=vacancy_input,
        process_authority=ctx.process,
        main_process_window_ordinal=ctx.intent.main_process_window_ordinal,
        sequence=ctx.sequence,
        command_id=ctx.command_id,
        lucky_loser_vacancy_authority=vacancy_auth,
        replacement_source_authority=ll_source,
    )


def _build_ll_fill_revision(
    ctx: _RepairContext, vacancy_rev: TournamentDrawRevision
) -> TournamentDrawRevision:
    assert ctx.ll_order is not None
    fill_cmd = f"{ctx.command_id}:ll-fill"
    fill_auth = TournamentLuckyLoserFillAuthorityBuilder.build(
        predecessor=vacancy_rev.successor_draw,
        predecessor_draw_input=vacancy_rev.successor_draw_input,
        command_id=fill_cmd,
        order_authority=ctx.ll_order,
        unavailable_player_ids=ctx.intent.unavailable_player_ids,
    )
    fill_input = TournamentDrawInputAuthorityBuilder.build_lucky_loser_fill(
        previous=vacancy_rev.successor_draw_input,
        command_id=fill_cmd,
        placeholder_id=fill_auth.placeholder_id,
        player_id=fill_auth.selected_candidate.player_id,
    )
    return TournamentDrawRevisionBuilder.build_frozen_lucky_loser_fill(
        predecessor=vacancy_rev.successor_draw,
        successor_field=ctx.base_field,
        successor_draw_input=fill_input,
        process_authority=ctx.process,
        main_process_window_ordinal=ctx.intent.main_process_window_ordinal,
        sequence=ctx.sequence + 1,
        command_id=fill_cmd,
        lucky_loser_fill_authority=fill_auth,
    )


def _build_lucky_loser_revisions(
    ctx: _RepairContext, source
) -> tuple[TournamentDrawRevision, ...]:
    if ctx.q_start is None or ctx.ll_order is None:
        raise ValueError("Lucky Loser repair requires completed Qualification evidence")
    vacancy_rev = _build_ll_vacancy_revision(ctx, source)
    return (vacancy_rev, _build_ll_fill_revision(ctx, vacancy_rev))


def _build_ordinary_fallback_revision(
    ctx: _RepairContext, source
) -> tuple[TournamentDrawRevision, ...]:
    slot = ctx.draw.main.slots[source.physical_slot_index - 1]
    fallback_input = TournamentDrawInputAuthorityBuilder.build_frozen_ordinary_fallback(
        previous=ctx.draw_input,
        command_id=ctx.command_id,
        withdrawn_player_id=ctx.intent.withdrawn_player_id,
        replacement_source_authority_fingerprint=source.fingerprint,
        replacement_player_id=(
            source.selected_player_id if source.source == "external_reserve" else None
        ),
        vacated_main_seed_number=slot.seed_number,
        create_bye=(source.source == "bye"),
    )
    fallback_rev = TournamentDrawRevisionBuilder.build_frozen_ordinary_fallback(
        predecessor=ctx.draw,
        successor_field=ctx.base_field,
        successor_draw_input=fallback_input,
        process_authority=ctx.process,
        main_process_window_ordinal=ctx.intent.main_process_window_ordinal,
        sequence=ctx.sequence,
        command_id=ctx.command_id,
        replacement_source_authority=source,
    )
    return (fallback_rev,)


def _draw_start_evidence(
    cutoff: TournamentPlayerReplacementCutoffAuthority | None,
) -> TournamentDrawStartEvidence | None:
    if cutoff is None or not cutoff.played_matches:
        return None
    first = cutoff.played_matches[0]
    return TournamentDrawStartEvidence(
        match_id=first.match_id,
        result_fingerprint=first.result_fingerprint,
    )


def _resolve_revisions(ctx: _RepairContext, main_slot) -> tuple[TournamentDrawRevision, ...]:
    if main_slot.entry_status == "wild_card" and ctx.base_wc is not None:
        rwc_rev = _try_rwc_repair(ctx)
        if rwc_rev is not None:
            return (rwc_rev,)
    source = TournamentReplacementSourceAuthorityBuilder.build(
        predecessor=ctx.draw,
        predecessor_draw_input=ctx.draw_input,
        withdrawn_player_id=ctx.intent.withdrawn_player_id,
        replacement_cutoff_authority=ctx.cutoff,
        qualification_start_evidence=_draw_start_evidence(ctx.q_start),
        main_start_evidence=_draw_start_evidence(ctx.main_start),
        lucky_loser_order_authority=ctx.ll_order,
        base_wild_card_authority=ctx.base_wc,
        unavailable_player_ids=ctx.intent.unavailable_player_ids,
        external_reserve_player_ids=(),
    )
    if source.source == "walkover":
        raise ValueError("Withdrawn player already played a real match; replacement cutoff is closed")
    if source.source == "qualification_promotion":
        return _build_pre_q_promotion_revision(ctx, source)
    if source.source == "lucky_loser":
        return _build_lucky_loser_revisions(ctx, source)
    return _build_ordinary_fallback_revision(ctx, source)


def _load_draw_provenance(rt, pilot, spec):
    from beta_engine.experiment_gen2.native_entry_portfolio import (
        _entry_from_receipt,
        _ranking_authority,
        _snapshot,
        key,
        receipt,
    )

    draw_id = key(spec.draw_week.ordinal, "draw", edition_id=spec.edition_id)
    draw_receipt = receipt(rt, draw_id)
    if draw_receipt is None:
        raise ValueError("Post-draw repair requires an existing Saved Draw receipt")
    entry = _entry_from_receipt(draw_receipt, pilot, portfolio_fingerprint=pilot.fingerprint)
    if entry.get("outcome") != "drawn":
        raise ValueError("Post-draw repair cannot target an undrawn or cancelled Edition")
    base_field = TournamentEntryField.model_validate_json(
        u_text(draw_receipt.result["approved_field"])
    )
    result = draw_receipt.result
    base_wc = (
        TournamentWildCardAuthority.model_validate_json(u_text(result["initial_wild_card_authority"]))
        if "initial_wild_card_authority" in result
        else None
    )
    base_q_wc = (
        QualificationWildCardAuthority.model_validate_json(u_text(result["initial_qualification_wild_card_authority"]))
        if "initial_qualification_wild_card_authority" in result
        else None
    )
    ranking_auth = _ranking_authority(spec, rt.state, _snapshot(rt, spec), draw_id)
    return draw_id, base_field, base_wc, base_q_wc, ranking_auth


def _build_repaired_binding(spec, binding, revisions):
    final_rev = revisions[-1]
    new_rev_fps = (
        *binding.post_draw_revision_fingerprints,
        *(rev.fingerprint for rev in revisions),
    )
    new_source = FaxReferencePlayerDraw(
        schema_version=spec.source_schema,
        run_package_state_fingerprint=binding.run_package_state_fingerprint,
        calendar_projection_fingerprint=binding.calendar_projection_fingerprint,
        source_event=binding.source_event,
        draw_input=final_rev.successor_draw_input,
        draw=final_rev.successor_draw,
        live_qualification=binding.live_qualification,
        post_draw_revision_fingerprints=new_rev_fps,
    )
    new_plan = freeze_knockout_feeder_plan(
        source=new_source,
        source_saved_revision_id=binding.saved_revision_id,
        source_saved_content_hash=binding.saved_content_hash,
        calendar=binding.calendar,
    )
    return new_plan, NativeCanonicalDrawBinding.from_plan(new_plan, binding.schedule)


def _repair_result_payload(req: ApplyRepairRequest, ctx: _RepairContext, revisions, new_plan):
    final_rev = revisions[-1]
    rev_fps = [rev.fingerprint for rev in revisions]
    return {
        "command_id": req.command.command_id,
        "action": req.command.action,
        "manual_save_required": True,
        "adopted_source_plan_fingerprint": new_plan.fingerprint,
        "draw": final_rev.successor_draw.model_dump(mode="json"),
        "entry": {
            "portfolio": req.pilot.fingerprint,
            "stage": STAGE,
            "edition_id": ctx.intent.edition_id,
            "week": req.state.week.ordinal,
            "ordinal": ctx.sequence,
            "outcome": "repaired",
            "withdrawn_player_id": ctx.intent.withdrawn_player_id,
            "reason_category": ctx.intent.reason_category,
            "repair_kinds": [rev.repair_kind for rev in revisions],
            "revision_fingerprints": rev_fps,
        },
        "post_draw_repair": {
            "schema_version": SCHEMA,
            "edition_id": ctx.intent.edition_id,
            "predecessor_draw_fingerprint": ctx.draw.fingerprint,
            "successor_draw_fingerprint": final_rev.successor_draw.fingerprint,
            "adopted_source_plan_fingerprint": new_plan.fingerprint,
            "revision_fingerprints": rev_fps,
            "revisions": [rev.model_dump(mode="json") for rev in revisions],
        },
    }


def _check_clean_apply_state(req: ApplyRepairRequest) -> None:
    clean = (req.command.edition_id, req.authority, req.state == req.rt.signed, bool(req.rt.pending))
    if clean != (None, None, True, False):
        raise ValueError("Post-draw repair requires a clean Saved state and explicit portfolio command")


def _find_active_target_edition(req: ApplyRepairRequest, edition_id: str):
    target = next(
        (row for row in req.state.editions if row.edition.edition_id == edition_id), None
    )
    if target is None or target.result_confirmed:
        raise ValueError("Post-draw repair requires a drawn, unconfirmed active Edition")
    if target.canonical_binding is None or target.draw is None:
        raise ValueError("Post-draw repair requires a drawn, unconfirmed active Edition")
    return target


def _find_main_slot(draw: TournamentDrawAuthority, player_id: str):
    matching = [slot for slot in draw.main.slots if slot.player_id == player_id]
    if len(matching) != 1:
        raise ValueError("Withdrawn player is not active in the current Main Draw")
    return matching[0]


def _resolve_target_edition_and_slot(
    req: ApplyRepairRequest, intent: PortfolioPostDrawRepairCommand
):
    _check_clean_apply_state(req)
    spec = next((e for e in req.pilot.editions if e.edition_id == intent.edition_id), None)
    if spec is None:
        raise ValueError("Post-draw repair targets an Edition outside this owned Portfolio")
    target = _find_active_target_edition(req, spec.edition_id)
    if target.canonical_binding.main_repair is not None:
        raise ValueError("Post-draw repair cannot replace a confirmed template seat repair")
    return spec, target, _find_main_slot(target.draw, intent.withdrawn_player_id)


def apply_admin(req: ApplyRepairRequest):
    """Apply one reviewed post-draw withdrawal/repair on a drawn unconfirmed L5 Edition."""
    intent = PortfolioPostDrawRepairCommand.model_validate_json(u_text(req.command.data))
    spec, target, main_slot = _resolve_target_edition_and_slot(req, intent)
    binding, draw = target.canonical_binding, target.draw
    draw_id, base_field, base_wc, base_q_wc, ranking_auth = _load_draw_provenance(
        req.rt, req.pilot, spec
    )
    log = _edition_slot_matches(req.rt, target)
    cutoff = _cutoff_for(target, intent.withdrawn_player_id, "main", log)
    if cutoff.status != "replacement_open":
        raise ValueError("Player has already played a real Main match; replacement cutoff is closed")

    progress = native_progress(binding.plan(draw), log.all_matches)
    ctx = _RepairContext(
        intent=intent,
        command_id=req.command.command_id,
        sequence=len(binding.post_draw_revision_fingerprints) + 1,
        draw=draw,
        draw_input=binding.draw_input,
        base_field=base_field,
        base_wc=base_wc,
        base_q_wc=base_q_wc,
        process=_process_authority(draw, draw_id),
        cutoff=cutoff,
        q_start=_first_started_evidence(target, "qualification", log),
        main_start=_first_started_evidence(target, "main", log),
        ll_order=_lucky_loser_order(target, ranking_auth, log.q_matches, progress),
        qualification_started=bool(log.q_matches),
    )
    revisions = _resolve_revisions(ctx, main_slot)
    new_plan, new_binding = _build_repaired_binding(spec, binding, revisions)
    final_draw = revisions[-1].successor_draw
    native_progress(new_binding.plan(final_draw), log.all_matches)
    updated = target.model_copy(
        update={
            "canonical_binding": new_binding,
            "draw": final_draw,
            "draw_command_id": final_draw.generated_by_command_id,
        }
    )
    next_editions = tuple(
        updated if row.edition.edition_id == spec.edition_id else row for row in req.state.editions
    )
    result = _repair_result_payload(req, ctx, revisions, new_plan)
    return req.state.model_copy(update={"editions": next_editions}), result
