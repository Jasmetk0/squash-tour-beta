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
from beta_engine.domain.tournaments.post_draw_wild_card_repair import (
    TournamentPostDrawWildCardRepairAuthorityBuilder,
)
from beta_engine.domain.tournaments.qualification_wild_card_authority import QualificationWildCardAuthority
from beta_engine.domain.tournaments.replacement_cutoff_authority import (
    TournamentPlayedMatchCutoffEvidence, TournamentPlayerReplacementCutoffAuthorityBuilder,
)
from beta_engine.domain.tournaments.replacement_source_authority import (
    TournamentDrawStartEvidence, TournamentReplacementSourceAuthorityBuilder,
)
from beta_engine.domain.tournaments.wild_card_authority import TournamentWildCardAuthority
from beta_engine.experiment_gen2 import native_entry_portfolio
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.native_initial_wild_cards import remaining_reviewed_reserves
from beta_engine.experiment_gen2.ordinary_template_lucky_losers import _saved_qualification
from beta_engine.experiment_gen2.ordinary_template_publication import saved_review_position


class MainWithdrawal(FrozenInput):
    player_id: str = Field(min_length=1)
    vacancy_ordinal: int = Field(ge=1)


class CandidateResponse(FrozenInput):
    player_id: str = Field(min_length=1)
    status: Literal["available", "declined", "unavailable"]


class _WindowFacts(FrozenInput):
    schema_version: str
    revision_id: str = Field(min_length=1)
    process: TournamentDrawProcessAuthority
    main_window: int = Field(ge=1)
    withdrawals: tuple[MainWithdrawal, ...] = Field(min_length=1)
    responses: tuple[CandidateResponse, ...]
    order_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")


class FrozenWindow(_WindowFacts):
    schema_version: Literal["frozen-main-ll.v1"]


class ReserveAvailability(FrozenInput):
    player_id: str = Field(min_length=1)
    status: Literal["available", "withdrawn", "ineligible"]


class FrozenReserveWindow(_WindowFacts):
    """Reviewed facts at this exact head and process window, never a new nomination order."""
    schema_version: Literal["frozen-main-ll.v2"]
    nomination_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    reserves: tuple[ReserveAvailability, ...] = Field(min_length=1)


@dataclass(frozen=True)
class ReplacementPreview:
    request: FrozenWindow | FrozenReserveWindow
    revisions: tuple[TournamentDrawRevision, ...]
    topology_fingerprint: str

    @property
    def fingerprint(self):
        return canonical_hash(dict(request=self.request.model_dump(mode="json"),
                                   revisions=[r.fingerprint for r in self.revisions],
                                   topology=self.topology_fingerprint))


def _require_frozen_process(window, draw):
    process = window.process
    if (process.run_id, process.branch_id, process.event_id, process.draw_authority_fingerprint) != (
            draw.run_id, draw.branch_id, draw.event_id, draw.fingerprint):
        raise ValueError("LL_PROCESS_DRAW_MISMATCH")
    if process.qualification is None or process.phase_for(
        draw_type="main", process_window_ordinal=window.main_window,
    ) != "draw_frozen":
        raise ValueError("LL_MAIN_NOT_FROZEN")


def _chronological_withdrawals(withdrawals):
    queue = tuple(sorted(withdrawals, key=lambda row: row.vacancy_ordinal))
    if (tuple(row.vacancy_ordinal for row in queue) != tuple(range(1, len(queue) + 1))
            or len({row.player_id for row in queue}) != len(queue)):
        raise ValueError("LL_VACANCY_CHRONOLOGY")
    return queue


def _ordered_facts(facts, player_ids, error):
    """Require one fact per player, in the order of the supplying authority."""
    by_player = {fact.player_id: fact for fact in facts}
    if len(by_player) != len(facts) or set(by_player) != set(player_ids):
        raise ValueError(error)
    return tuple(by_player[pid] for pid in player_ids)


def _normalize(window, draw, order):
    schema = FrozenReserveWindow if isinstance(window, FrozenReserveWindow) else FrozenWindow
    window = schema.model_validate_json(window.model_dump_json())
    _require_frozen_process(window, draw)
    if window.order_fingerprint != order.fingerprint:
        raise ValueError("LL_STALE_ORDER")
    queue = _chronological_withdrawals(window.withdrawals)
    replies = _ordered_facts(window.responses, order.ordered_player_ids, "LL_RESPONSE_SET")
    return window.model_copy(update={"withdrawals": queue, "responses": replies})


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


def _vacancy_proof(draw, inputs, command, row, cutoff, source, start, winner):
    return TournamentLuckyLoserVacancyAuthorityBuilder.build(
        predecessor=draw, predecessor_draw_input=inputs, command_id=command,
        withdrawn_player_id=row.player_id, lucky_loser_ordinal=row.vacancy_ordinal,
        withdrawn_player_cutoff_authority=cutoff, replacement_source_authority=source,
        qualification_start_authority=start, qualification_origin_player_ids=inputs.qualification_player_ids,
        qualification_winner_evidence=winner,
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


def _qualification_nominations(receipt, inputs):
    """Keep the original Q authority when a Main reserve is assigned after Q."""
    raw = receipt.result.get("initial_qualification_wild_card_authority")
    if inputs.schema_version != "tournament_draw_input_authority.v13":
        if raw is not None:
            raise ValueError("LL_UNEXPECTED_Q_WC_AUTHORITY")
        return None
    if raw is None:
        raise ValueError("LL_Q_WC_AUTHORITY_REQUIRED")
    authority = QualificationWildCardAuthority.model_validate_json(u_text(raw))
    if (authority.fingerprint != inputs.qualification_wild_card_authority_fingerprint
            or authority.slot_count != inputs.qualification_wild_card_slot_count
            or authority.active_player_ids != inputs.qualification_wild_card_player_ids
            or authority.qualification_player_ids != inputs.qualification_player_ids):
        raise ValueError("LL_Q_WC_AUTHORITY_MISMATCH")
    return authority


def _reserve_window(window, inputs, field, nominations):
    if not isinstance(window, FrozenReserveWindow):
        return window
    if nominations is None or window.nomination_fingerprint != nominations.fingerprint:
        raise ValueError("LL_WC_STALE_NOMINATIONS")
    if not any(w.player_id in inputs.wild_card_player_ids for w in window.withdrawals):
        raise ValueError("LL_WC_WITHDRAWAL_REQUIRED")
    pending = remaining_reviewed_reserves(field, nominations)
    if set(pending).intersection(inputs.qualification_player_ids):
        # Neither mutate a played Q nor decide a dual role through an LL reply.
        raise ValueError("LL_WC_PLAYED_Q_RESERVE_UNSUPPORTED")
    reserves = _ordered_facts(window.reserves, pending, "LL_WC_RESERVE_SET")
    return window.model_copy(update={"reserves": reserves})


def _unavailable(window, nominations):
    if not isinstance(window, FrozenReserveWindow):
        return ()
    return tuple(sorted(set(nominations.unavailable_player_ids).union(
        r.player_id for r in window.reserves if r.status != "available"
    )))


@dataclass(frozen=True)
class _RevisionStep:
    draw: TournamentDrawAuthority
    inputs: TournamentDrawInputAuthority
    field: TournamentEntryField
    window: FrozenWindow | FrozenReserveWindow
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
            unavailable_player_ids=_unavailable(self.window, nominations),
        )
        # No LL response can waive the still-applicable priority of a reserve.
        if source.source != "lucky_loser_pending":
            raise ValueError("LL_WC_RESERVE_DECISION_REQUIRED")
        return source

    def assign_reserve(self, row, nominations, expected, q_nominations):
        command = f"rwc-{self.window.order_fingerprint}:{row.vacancy_ordinal}"
        proof = TournamentPostDrawWildCardRepairAuthorityBuilder.build(
            predecessor=self.draw, predecessor_draw_input=self.inputs, command_id=command,
            withdrawn_player_id=row.player_id, base_wild_card_authority=nominations,
            qualification_wild_card_authority=q_nominations,
            unavailable_player_ids=_unavailable(self.window, nominations),
            replacement_cutoff_authority=played_cutoff(self.draw, row.player_id, {}, (), "main"),
        )
        if proof.replacement_player_id != expected or proof.replacement_source == "qualification":
            raise ValueError("LL_WC_RESERVE_ORDER_MISMATCH")
        inputs = TournamentDrawInputAuthorityBuilder.build_post_draw_wild_card_repair(
            previous=self.inputs, command_id=command, withdrawn_player_id=row.player_id,
            replacement_player_id=proof.replacement_player_id, repair_authority_fingerprint=proof.fingerprint,
            main_vacated_seed_number=proof.vacated_main_seed_number,
        )
        return TournamentDrawRevisionBuilder.build_frozen_wild_card_repair(
            **self.common(inputs, command), wild_card_repair_authority=proof,
        )

    def vacancy(self, row, start, winner, first, nominations):
        command = f"ll-vacancy-{self.window.order_fingerprint}:{row.vacancy_ordinal}"
        cutoff = played_cutoff(self.draw, row.player_id, {}, (), "main")
        source = self._release_source(row.player_id, cutoff, first, nominations)
        proof = _vacancy_proof(self.draw, self.inputs, command, row, cutoff, source, start, winner)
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


def _partition(window, inputs):
    """Reserve fills are not LL vacancies. Preserve chronology within both queues."""
    if not isinstance(window, FrozenReserveWindow):
        return (), window.withdrawals
    available = iter(r.player_id for r in window.reserves if r.status == "available")
    repairs, vacancies = [], []
    for row in window.withdrawals:
        reserve = next(available, None) if row.player_id in inputs.wild_card_player_ids else None
        if reserve is not None:
            repairs.append((row, reserve))
        else:
            vacancies.append(row.model_copy(update={"vacancy_ordinal": len(vacancies) + 1}))
    return repairs, vacancies


def _project(window, draw, inputs, field, order, start, winners, first, nominations, q_nominations):
    window = _normalize(window, draw, order)
    window = _reserve_window(window, inputs, field, nominations)
    repairs, vacancies = _partition(window, inputs)
    blocked = tuple(r.player_id for r in window.responses if r.status != "available")
    if len(order.candidates) - len(blocked) < len(vacancies):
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

    for row, reserve in repairs:
        history.append(step().assign_reserve(row, nominations, reserve, q_nominations))
    for row in vacancies:
        history.append(step().vacancy(row, start, winners.get(row.player_id), first, nominations))
    for _ in vacancies:
        history.append(step().fill(order, blocked))
    topology = project_canonical_draw_nodes(draw=history[-1].successor_draw)
    return ReplacementPreview(window, tuple(history), topology.fingerprint)


def require_future_main(runtime, observed):
    schedule = observed.schedule
    if not hasattr(schedule, "calendar") or runtime.state.week.ordinal >= schedule.main[0].week.ordinal:
        raise ValueError("LL_REQUIRES_FUTURE_MAIN_WEEK")


def check_window_position(runtime, window, expected_root):
    revision, root = saved_review_position(runtime, "LL")
    if revision != window.revision_id:
        raise ValueError("LL_STALE_REVISION")
    if root != expected_root:
        raise ValueError("LL_SAVED_HEAD_CHANGED")


def preview_saved_replacements(runtime, request, observed, *, ranking_policy_sha256, window):
    """Project the first LL window. Main must still be in the future."""
    if runtime.head_id != window.revision_id:
        raise ValueError("LL_STALE_REVISION")
    if observed.draw_input.schema_version not in {
        "tournament_draw_input_authority.v2", "tournament_draw_input_authority.v3",
        "tournament_draw_input_authority.v13",
    }:
        raise ValueError("LL_DRAW_VERSION_UNSUPPORTED")
    require_future_main(runtime, observed)
    expected_root = runtime.head_root
    verified, order, records = _saved_qualification(runtime, request, observed, ranking_policy_sha256=ranking_policy_sha256)
    if not records:
        raise ValueError("LL_REQUIRES_REAL_QUALIFICATION_START")
    draw = verified.draw
    receipt = native_entry_portfolio.receipt(runtime, observed.draw_input.committed_by_command_id)
    if receipt is None or "approved_field" not in receipt.result:
        raise ValueError("LL_APPROVED_FIELD_REQUIRED")
    field = TournamentEntryField.model_validate_json(u_text(receipt.result["approved_field"]))
    if field.fingerprint != observed.draw_input.entry_field_fingerprint:
        raise ValueError("LL_APPROVED_FIELD_MISMATCH")
    positions = expected_positions(observed, draw)
    first = min(records, key=lambda match: (match.week.ordinal, match.sequence))
    start = played_cutoff(draw, first.result.winner_player_id, positions, records, "qualification")
    nominations = _main_nominations(receipt, observed.draw_input)
    q_nominations = _qualification_nominations(receipt, observed.draw_input)
    preview = _project(window, draw, observed.draw_input, field, order, start,
                       _qualifiers(draw, records, order), first, nominations, q_nominations)
    check_window_position(runtime, window, expected_root)
    return preview
