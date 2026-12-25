"""Frozen Main repair after a completed Q, before the first week of Main.

Build a complete set of common Draw revisions on an isolated projection. The
caller supplies the process policy, chronology and confirmed availability.
No speculative edits to a Saved event, revision, or root are permitted.
"""
from dataclasses import dataclass
from typing import Literal

from pydantic import Field

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.canonical_knockout_topology import project_canonical_draw_nodes
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthority, TournamentDrawInputAuthorityBuilder,
)
from beta_engine.domain.tournaments.draw_process_authority import TournamentDrawProcessAuthority
from beta_engine.domain.tournaments.draw_revision_authority import TournamentDrawRevision, TournamentDrawRevisionBuilder
from beta_engine.domain.tournaments.entry_field import TournamentEntryField
from beta_engine.domain.tournaments.lucky_loser_authority import (
    TournamentLuckyLoserFillAuthorityBuilder, TournamentLuckyLoserQualificationWinnerEvidence,
    TournamentLuckyLoserVacancyAuthorityBuilder,
)
from beta_engine.domain.tournaments.native_cross_week import expected_positions
from beta_engine.domain.tournaments.replacement_cutoff_authority import (
    TournamentPlayedMatchCutoffEvidence, TournamentPlayerReplacementCutoffAuthorityBuilder,
)
from beta_engine.domain.tournaments.replacement_source_authority import (
    TournamentDrawStartEvidence, TournamentReplacementSourceAuthorityBuilder,
)
from beta_engine.domain.tournaments.wild_card_authority import TournamentWildCardAuthority
from beta_engine.experiment_gen2 import native_entry_portfolio
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.ordinary_template_lucky_losers import _saved_qualification


class MainWithdrawal(FrozenInput):
    player_id: str = Field(min_length=1)
    vacancy_ordinal: int = Field(ge=1)


class CandidateResponse(FrozenInput):
    player_id: str = Field(min_length=1)
    status: Literal["available", "declined", "unavailable"]


class FrozenWindow(FrozenInput):
    schema_version: Literal["frozen-main-ll.v1"]
    revision_id: str = Field(min_length=1)
    process: TournamentDrawProcessAuthority
    main_window: int = Field(ge=1)
    withdrawals: tuple[MainWithdrawal, ...] = Field(min_length=1)
    responses: tuple[CandidateResponse, ...]
    order_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")


@dataclass(frozen=True)
class ReplacementPreview:
    request: FrozenWindow
    revisions: tuple[TournamentDrawRevision, ...]
    topology_fingerprint: str

    @property
    def fingerprint(self):
        return canonical_hash(dict(request=self.request.model_dump(mode="json"),
                                   revisions=[r.fingerprint for r in self.revisions],
                                   topology=self.topology_fingerprint))


def _normalize(window, draw, order):
    window = FrozenWindow.model_validate_json(window.model_dump_json())
    process = window.process
    if (process.run_id, process.branch_id, process.event_id, process.draw_authority_fingerprint) != (
            draw.run_id, draw.branch_id, draw.event_id, draw.fingerprint):
        raise ValueError("LL_PROCESS_DRAW_MISMATCH")
    if process.qualification is None or process.phase_for(
        draw_type="main", process_window_ordinal=window.main_window,
    ) != "draw_frozen":
        raise ValueError("LL_MAIN_NOT_FROZEN")
    if window.order_fingerprint != order.fingerprint:
        raise ValueError("LL_STALE_ORDER")
    queue = tuple(sorted(window.withdrawals, key=lambda x: x.vacancy_ordinal))
    if (tuple(w.vacancy_ordinal for w in queue) != tuple(range(1, len(queue)+1))
            or len({w.player_id for w in queue}) != len(queue)):
        raise ValueError("LL_VACANCY_CHRONOLOGY")
    replies = {r.player_id: r for r in window.responses}
    if len(replies) != len(window.responses) or set(replies) != set(order.ordered_player_ids):
        raise ValueError("LL_RESPONSE_SET")
    return window.model_copy(update=dict(withdrawals=queue,
                                         responses=tuple(replies[pid] for pid in order.ordered_player_ids)))


def _qualifiers(draw, records, order):
    winners = {m.match_id: m.result.winner_player_id for m in records}
    auto = {row.match_id: row.winner_player_id for row in order.qualification_auto_bye_terminals}
    result = {}
    for i, (mid, digest) in enumerate(zip(order.qualification_terminal_match_ids,
                                          order.qualification_terminal_result_fingerprints, strict=True)):
        player = auto[mid] if mid in auto else winners[mid]
        result[player] = TournamentLuckyLoserQualificationWinnerEvidence(
            section_id=draw.qualification_brackets[i].section_id or f"Q{i+1}",
            terminal_match_id=mid, winner_player_id=player, evidence_fingerprint=digest,
            evidence_kind="auto_bye_terminal" if mid in auto else "played_terminal",
        )
    return result


def played_cutoff(draw, player, positions, matches, draw_type):
    evidence = []
    for record in matches:
        result = record.result
        if player not in (result.winner_player_id, result.loser_player_id):
            continue
        pos = positions[record.match_id]
        won = result.winner_player_id == player
        evidence.append(TournamentPlayedMatchCutoffEvidence(
            match_id=record.match_id, week_ordinal=pos.week.ordinal, slot_ordinal=pos.slot,
            slot_id=f"w{pos.week.ordinal+1}:slot{pos.slot}", group_id=record.match_id,
            result_fingerprint=canonical_hash(result.model_dump(mode="json")),
            opponent_player_id=result.loser_player_id if won else result.winner_player_id,
            outcome="win" if won else "loss",
        ))
    return TournamentPlayerReplacementCutoffAuthorityBuilder.build(
        run_id=draw.run_id, branch_id=draw.branch_id, event_id=draw.event_id,
        player_id=player, draw_type=draw_type, played_matches=evidence,
    )


def _main_nominations(receipt, inputs):
    if not inputs.wild_card_player_ids:
        return None
    raw = receipt.result.get("initial_wild_card_authority")
    if raw is None:
        raise ValueError("LL_WC_AUTHORITY_REQUIRED")
    nominations = TournamentWildCardAuthority.model_validate_json(u_text(raw))
    if (nominations.fingerprint != inputs.wild_card_authority_fingerprint
            or nominations.active_wild_card_player_ids != inputs.wild_card_player_ids):
        raise ValueError("LL_WC_AUTHORITY_MISMATCH")
    return nominations


@dataclass(frozen=True)
class _RevisionStep:
    draw: TournamentDrawAuthority
    inputs: TournamentDrawInputAuthority
    field: TournamentEntryField
    window: FrozenWindow
    sequence: int

    def common(self, inputs, command):
        return dict(predecessor=self.draw, successor_field=self.field, successor_draw_input=inputs,
                    process_authority=self.window.process, main_process_window_ordinal=self.window.main_window,
                    sequence=self.sequence, command_id=command)

    def _release_source(self, player, cutoff, first, nominations):
        if player not in self.inputs.wild_card_player_ids:
            return None
        # A previous withdrawal must not turn an occupied reserve into an
        # apparently available one. Resolve on the actual predecessor at each step.
        evidence = TournamentDrawStartEvidence(
            match_id=first.match_id, result_fingerprint=canonical_hash(first.result.model_dump(mode="json")),
        )
        source = TournamentReplacementSourceAuthorityBuilder.build(
            predecessor=self.draw, predecessor_draw_input=self.inputs, withdrawn_player_id=player,
            replacement_cutoff_authority=cutoff, qualification_start_evidence=evidence, main_start_evidence=None,
            base_wild_card_authority=nominations, lucky_loser_order_authority=None, external_reserve_player_ids=(),
        )
        # Initial availability or an LL decline does not prove a later RWC
        # refusal. A remaining reserve needs a separate reviewed decision.
        if source.source != "lucky_loser_pending":
            raise ValueError("LL_WC_RESERVE_DECISION_REQUIRED")
        return source

    def vacancy(self, row, start, winner, first, nominations):
        command = f"ll-vacancy-{self.window.order_fingerprint}:{row.vacancy_ordinal}"
        cutoff = played_cutoff(self.draw, row.player_id, {}, (), "main")
        source = self._release_source(row.player_id, cutoff, first, nominations)
        proof = TournamentLuckyLoserVacancyAuthorityBuilder.build(
            predecessor=self.draw, predecessor_draw_input=self.inputs, command_id=command,
            withdrawn_player_id=row.player_id, lucky_loser_ordinal=row.vacancy_ordinal,
            withdrawn_player_cutoff_authority=cutoff, replacement_source_authority=source,
            qualification_start_authority=start, qualification_origin_player_ids=self.inputs.qualification_player_ids,
            qualification_winner_evidence=winner,
        )
        inputs = TournamentDrawInputAuthorityBuilder.build_lucky_loser_vacancy(
            previous=self.inputs, predecessor_draw=self.draw, command_id=command, withdrawn_player_id=row.player_id,
            placeholder_id=proof.placeholder_id, vacated_main_seed_number=proof.vacated_main_seed_number,
            vacated_qualifier_placeholder_id=winner.section_id if winner else None,
            replacement_source_authority_fingerprint=source.fingerprint if source else None,
        )
        return TournamentDrawRevisionBuilder.build_frozen_lucky_loser_vacancy(
            **self.common(inputs, command), lucky_loser_vacancy_authority=proof,
            replacement_source_authority=source,
        )

    def fill(self, order, blocked):
        command = f"ll-fill-{self.window.order_fingerprint}:{self.sequence}"
        proof = TournamentLuckyLoserFillAuthorityBuilder.build(
            predecessor=self.draw, predecessor_draw_input=self.inputs, command_id=command,
            order_authority=order, unavailable_player_ids=blocked,
        )
        inputs = TournamentDrawInputAuthorityBuilder.build_lucky_loser_fill(
            previous=self.inputs, command_id=command, placeholder_id=proof.placeholder_id,
            player_id=proof.selected_candidate.player_id,
        )
        return TournamentDrawRevisionBuilder.build_frozen_lucky_loser_fill(
            **self.common(inputs, command), lucky_loser_fill_authority=proof,
        )


def _project(window, draw, inputs, field, order, start, winners, first, nominations):
    window = _normalize(window, draw, order)
    blocked = tuple(r.player_id for r in window.responses if r.status != "available")
    if len(order.candidates) - len(blocked) < len(window.withdrawals):
        raise ValueError("LL_EXTERNAL_RESERVE_REQUIRED")
    occupants = set(inputs.direct_main_player_ids) | set(winners) | set(inputs.wild_card_player_ids)
    if any(w.player_id not in occupants for w in window.withdrawals):
        raise ValueError("LL_NOT_MAIN_OCCUPANT")
    history = []

    def step():
        if not history:
            return _RevisionStep(draw, inputs, field, window, 1)
        prior = history[-1]
        return _RevisionStep(prior.successor_draw, prior.successor_draw_input, field, window, len(history)+1)

    for row in window.withdrawals:
        history.append(step().vacancy(row, start, winners.get(row.player_id), first, nominations))
    for _ in window.withdrawals:
        history.append(step().fill(order, blocked))
    topology = project_canonical_draw_nodes(draw=history[-1].successor_draw)
    return ReplacementPreview(window, tuple(history), topology.fingerprint)


def preview_saved_replacements(runtime, request, observed, *, ranking_policy_sha256, window):
    """Project the first LL window. Main must still be in the future."""
    if runtime.head_id != window.revision_id:
        raise ValueError("LL_STALE_REVISION")
    if observed.draw_input.schema_version not in {"tournament_draw_input_authority.v2",
                                                    "tournament_draw_input_authority.v3"}:
        raise ValueError("LL_DRAW_VERSION_UNSUPPORTED")
    if not hasattr(observed.schedule, "calendar") or runtime.state.week.ordinal >= observed.schedule.main[0].week.ordinal:
        raise ValueError("LL_REQUIRES_FUTURE_MAIN_WEEK")
    verified, order, records = _saved_qualification(runtime, request, observed, ranking_policy_sha256=ranking_policy_sha256)
    if not records:
        raise ValueError("LL_REQUIRES_REAL_QUALIFICATION_START")
    draw = verified.draw
    receipt = native_entry_portfolio.receipt(runtime, observed.draw_input.committed_by_command_id)
    field = TournamentEntryField.model_validate_json(u_text(receipt.result["approved_field"]))
    positions = expected_positions(observed, draw)
    first = min(records, key=lambda match: (match.week.ordinal, match.sequence))
    start = played_cutoff(draw, first.result.winner_player_id, positions, records, "qualification")
    nominations = _main_nominations(receipt, observed.draw_input)
    preview = _project(window, draw, observed.draw_input, field, order, start,
                       _qualifiers(draw, records, order), first, nominations)
    runtime._check_head()
    if runtime.head_id != window.revision_id:
        raise ValueError("LL_STALE_REVISION")
    return preview
