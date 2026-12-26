"""Read-only Main seat proposals for signed template draws after qualification.

All vacancies describe the same Saved bracket, never a successor Draw. A wild
card needs its own reserve decision before an LL vacancy can be considered.
"""
from dataclasses import dataclass

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.draw_input_authority import TEMPLATE_DRAW
from beta_engine.domain.tournaments.lucky_loser_authority import (
    TournamentLuckyLoserCandidate, TournamentLuckyLoserVacancyAuthority,
)
from beta_engine.domain.tournaments.native_cross_week import expected_positions
from beta_engine.experiment_gen2.ordinary_replacement_window import (
    FrozenWindow, _normalize, _qualifiers, _vacancy_proof, played_cutoff,
)
from beta_engine.experiment_gen2.ordinary_template_lucky_losers import _saved_qualification


@dataclass(frozen=True)
class ProposedSeat:
    vacancy: TournamentLuckyLoserVacancyAuthority
    candidate: TournamentLuckyLoserCandidate
    skipped: tuple[str, ...]


@dataclass(frozen=True)
class TemplateSeatPreview:
    window: FrozenWindow
    seats: tuple[ProposedSeat, ...]

    @property
    def fingerprint(self):
        return canonical_hash({
            "schema": "template-ll-seats.v1",
            "window": self.window.model_dump(mode="json"),
            "seats": [(s.vacancy.fingerprint, s.candidate.model_dump(mode="json"), list(s.skipped))
                      for s in self.seats],
        })


def _require_window(runtime, observed, window):
    if type(window) is not FrozenWindow:
        raise ValueError("LL_TEMPLATE_WINDOW_REQUIRED")
    if window.revision_id != runtime.head_id:
        raise ValueError("LL_STALE_REVISION")
    if observed.draw_input.schema_version != TEMPLATE_DRAW:
        raise ValueError("LL_TEMPLATE_DRAW_REQUIRED")
    if not hasattr(observed.schedule, "calendar") or runtime.state.week.ordinal >= observed.schedule.main[0].week.ordinal:
        raise ValueError("LL_REQUIRES_FUTURE_MAIN_WEEK")


def _seats(window, draw, inputs, order, start, winners):
    unavailable = tuple(row.player_id for row in window.responses if row.status != "available")
    selected = ()
    for row in window.withdrawals:
        if row.player_id in inputs.wild_card_player_ids:
            raise ValueError("LL_WC_RESERVE_DECISION_REQUIRED")
        command = f"ll-preview-{order.fingerprint}:{row.vacancy_ordinal}"
        cutoff = played_cutoff(draw, row.player_id, {}, (), "main")
        vacancy = _vacancy_proof(draw, inputs, command, row, cutoff, None, start, winners.get(row.player_id))
        candidate, skipped = order.next_available(selected, unavailable)
        selected += (candidate.player_id,)
        yield ProposedSeat(vacancy, candidate, skipped)


def preview_template_seats(runtime, request, observed, *, ranking_policy_sha256, window):
    """Map confirmed direct or qualified withdrawals to slots without reseeding or writing."""
    _require_window(runtime, observed, window)
    verified, order, records = _saved_qualification(
        runtime, request, observed, ranking_policy_sha256=ranking_policy_sha256,
    )
    if not records:
        raise ValueError("LL_REQUIRES_REAL_QUALIFICATION_START")
    draw = verified.draw
    normalized = _normalize(window, draw, order)
    first = min(records, key=lambda match: (match.week.ordinal, match.sequence))
    start = played_cutoff(draw, first.result.winner_player_id, expected_positions(observed, draw),
                          records, "qualification")
    winners = _qualifiers(draw, records, order)
    seats = tuple(_seats(normalized, draw, observed.draw_input, order, start, winners))
    runtime._check_head()
    if runtime.head_id != normalized.revision_id:
        raise ValueError("LL_STALE_REVISION")
    return TemplateSeatPreview(normalized, seats)
