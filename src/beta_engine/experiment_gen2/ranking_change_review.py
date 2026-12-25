"""Admin-only impact of a prospective Best N. Reads an exact Saved position."""
from pydantic import Field

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import effective_policy
from beta_engine.experiment_gen2.native_entry_portfolio import EntryPortfolio


class RankingChangeReview(FrozenInput):
    expected_revision: str = Field(min_length=1, max_length=128)
    season_index: int = Field(ge=0)
    week: int = Field(ge=1)
    best_n: int = Field(ge=1)


def _publication_roles(spec, dates):
    timing = getattr(spec, "phase_timing", None)
    if timing is None:
        return ((None, dates["ranking_publication_week"].ordinal),)
    play = timing.first_play.ordinal
    policy = spec.phase_policy
    return (
        ("main_entry", timing.nominal_ordinals.main_ranking_publication),
        ("qualification_entry", timing.nominal_ordinals.qualification_ranking_publication),
        ("main_seed", play - policy.main_seed_before_play_weeks),
        ("qualification_seed", play - policy.qualification_seed_before_play_weeks),
    )


def _entry_impacts(portfolio, first, stop):
    impacts = []
    for spec in portfolio.editions:
        dates = spec.dates()
        for role, publication in _publication_roles(spec, dates):
            if first <= publication < stop:
                impacts.append({"edition_id": spec.edition_id, "publication": publication,
                                "main_close": dates["main_close"].ordinal,
                                "qualification_close": dates["qualification_close"].ordinal,
                                **({"role": role, "phase_policy": spec.phase_policy.fingerprint} if role else {})})
    return sorted(impacts, key=lambda row: (row["publication"], row["edition_id"]))


def review_change(runtime, request):
    if runtime.pending or runtime.sink.pending or request.expected_revision != runtime.head_id:
        raise ValueError("RANKING_REVIEW_REQUIRES_CURRENT_CLEAN_SAVE")
    portfolio = runtime.native_qmain
    if not isinstance(portfolio, EntryPortfolio):
        raise ValueError("RANKING_REVIEW_REQUIRES_ENTRY_PORTFOLIO")
    target = RunWeekPosition(calendar=runtime.clock, season_index=request.season_index, week=request.week)
    if target.ordinal <= runtime.state.week.ordinal:
        raise ValueError("RANKING_REVIEW_ALREADY_PUBLISHED")
    changes = runtime.state.policies
    if any(p.effective_week.ordinal == target.ordinal for p in changes):
        raise ValueError("RANKING_REVIEW_EXPLICIT_VERSION_AT_TARGET")
    horizon = runtime.clock.season_count * runtime.clock.weeks_per_year
    stop = next((p.effective_week.ordinal for p in changes if p.effective_week.ordinal > target.ordinal), horizon)
    previous = effective_policy(runtime.state, target).ranking
    if request.best_n == previous.best_n:
        raise ValueError("RANKING_REVIEW_NO_CHANGE")
    warnings = []
    if target.week != 1:
        warnings.append("MID_SEASON_CHANGE")
    if not 10 <= request.best_n <= 18:
        warnings.append("OUTSIDE_RECOMMENDED_BEST_N")
    details = {
        "schema": "ordinary-ranking-impact.v1", "run_id": runtime.run_id,
        "branch_id": runtime.pointer_id, "saved_root": runtime.head_root,
        "request": request.model_dump(mode="json"), "effective_ordinal": target.ordinal,
        "previous": previous.model_dump(mode="json"), "exclusive_stop_ordinal": stop,
        "publications_in_scope": stop-target.ordinal, "warnings": warnings,
        "entry_references": _entry_impacts(portfolio, target.ordinal, stop),
        "review_only": True, "player_positions_projected": False,
    }
    return {**details, "review_fingerprint": canonical_hash(details)}
