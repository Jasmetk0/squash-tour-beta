"""Admin-only impact of a prospective Best N. Reads an exact Saved position."""
import json
from contextlib import nullcontext
from itertools import chain

from pydantic import Field

from beta_engine.application.calendar_tour_contracts import CalendarTourCommand

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import effective_policy
from beta_engine.experiment_gen2.native_entry_portfolio import EntryPortfolio


class TransitionWitness(FrozenInput):
    command: CalendarTourCommand
    expected_preview_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")


class RankingChangeReview(FrozenInput):
    expected_revision: str = Field(min_length=1, max_length=128)
    season_index: int = Field(ge=0)
    week: int = Field(ge=1)
    best_n: int = Field(ge=1)
    transition: TransitionWitness | None = Field(default=None, exclude_if=lambda value: value is None)


def _publication_roles(spec, dates):
    timing = getattr(spec, "phase_timing", None)
    if timing is None:
        yield None, dates["ranking_publication_week"].ordinal
        return
    play = timing.first_play.ordinal
    policy = spec.phase_policy
    yield "main_entry", timing.nominal_ordinals.main_ranking_publication
    yield "qualification_entry", timing.nominal_ordinals.qualification_ranking_publication
    yield "main_seed", play - policy.main_seed_before_play_weeks
    yield "qualification_seed", play - policy.qualification_seed_before_play_weeks


def _entry_reference(spec, dates, role, publication):
    ref = {"edition_id": spec.edition_id, "publication": publication,
           "main_close": dates["main_close"].ordinal,
           "qualification_close": dates["qualification_close"].ordinal}
    if role is not None:
        policy = spec.phase_policy
        ref.update(role=role, phase_policy=policy.fingerprint)
        if role == getattr(policy, "lucky_loser_reference", None):
            ref["also_used_for_lucky_losers"] = True
    return ref


def _entry_impacts(portfolio, first, stop):
    impacts = []
    for spec in portfolio.editions:
        dates = spec.dates()
        for role, publication in _publication_roles(spec, dates):
            if first <= publication < stop:
                impacts.append(_entry_reference(spec, dates, role, publication))
    return sorted(impacts, key=lambda row: (row["publication"], row["edition_id"]))


def _review_portfolio(runtime, request):
    if runtime.pending or runtime.sink.pending or request.expected_revision != runtime.head_id:
        raise ValueError("RANKING_REVIEW_REQUIRES_CURRENT_CLEAN_SAVE")
    portfolio = runtime.native_qmain
    if not isinstance(portfolio, EntryPortfolio):
        raise ValueError("RANKING_REVIEW_REQUIRES_ENTRY_PORTFOLIO")
    return portfolio


def _later_policy_ordinals(state, first):
    for change in chain(state.policies, getattr(state, "ranking_amendments", ())):
        ordinal = change.effective_week.ordinal
        if ordinal == first:
            raise ValueError("RANKING_REVIEW_EXPLICIT_VERSION_AT_TARGET")
        if ordinal > first:
            yield ordinal


def _exclusive_stop(state, target):
    """Neither a package version nor a Saved amendment may be silently overwritten."""
    first = target.ordinal
    if first <= state.week.ordinal:
        raise ValueError("RANKING_REVIEW_ALREADY_PUBLISHED")
    stop = min(_later_policy_ordinals(state, first), default=None)
    if stop is None:
        return target.calendar.season_count * target.calendar.weeks_per_year
    return stop


def _review_warnings(target, best_n):
    warnings = []
    if target.week != 1:
        warnings.append("MID_SEASON_CHANGE")
    if not 10 <= best_n <= 18:
        warnings.append("OUTSIDE_RECOMMENDED_BEST_N")
    return warnings


def review_change(runtime, request, *, in_step=False):
    portfolio = _review_portfolio(runtime, request)
    target = RunWeekPosition(calendar=runtime.clock, season_index=request.season_index, week=request.week)
    stop = _exclusive_stop(runtime.state, target)
    previous = effective_policy(runtime.state, target).ranking
    if request.best_n == previous.best_n:
        raise ValueError("RANKING_REVIEW_NO_CHANGE")
    details = {
        "schema": "ordinary-ranking-impact.v1", "run_id": runtime.run_id,
        "branch_id": runtime.header["branch_id"] if getattr(runtime, "_replay", False) else runtime.pointer_id,
        "saved_root": runtime.head_root,
        "request": request.model_dump(mode="json"), "effective_ordinal": target.ordinal,
        "previous": previous.model_dump(mode="json"), "exclusive_stop_ordinal": stop,
        "publications_in_scope": stop - target.ordinal, "warnings": _review_warnings(target, request.best_n),
        "entry_references": _entry_impacts(portfolio, target.ordinal, stop),
        "review_only": True, "player_positions_projected": False,
    }
    if request.transition is not None:
        details.update(schema="ordinary-ranking-impact.v2", player_positions_projected=True,
                       projection=_next_publication(runtime, request, target, in_step))
    return {**details, "review_fingerprint": canonical_hash(details)}


def matches_transition(cmd, target, head, tour_fingerprint, checkpoint_fingerprint):
    """The reviewed transition and its policy must start at the same Saved position."""
    action = "season-transition" if target.week == 1 else "transition"
    return (
        cmd.action == action and cmd.edition_id is None and not cmd.data
        and cmd.expected_saved_head == head
        and cmd.expected_tour_fingerprint == tour_fingerprint
        and cmd.expected_checkpoint_fingerprint == checkpoint_fingerprint
    )


def _require_transition_command(runtime, target, cmd):
    if target.ordinal != runtime.state.week.ordinal + 1:
        raise ValueError("RANKING_PROJECTION_NEXT_PUBLICATION_ONLY")
    if not matches_transition(cmd, target, runtime.head_id, runtime.tour_fingerprint, runtime.cp_fp):
        raise ValueError("RANKING_PROJECTION_TRANSITION_MISMATCH")


def _transition(runtime, request, target, in_step):
    witness = request.transition
    cmd = witness.command
    _require_transition_command(runtime, target, cmd)
    # A policy confirmation is already inside the L5 step. Never install
    # the history adapters twice over the same transition.
    preview = (runtime._preview_general(cmd) if in_step else runtime.preview(cmd))[0]
    if preview["preview_fingerprint"] != witness.expected_preview_fingerprint:
        raise ValueError("RANKING_PROJECTION_STALE_PREVIEW")
    impact = preview["impact"]
    if impact["target_week"] != target.model_dump(mode="json"):
        raise ValueError("RANKING_PROJECTION_TARGET_MISMATCH")
    return impact


def _change_rows(original, proposed):
    previous = {row.player_id: row for row in original.rows}
    if set(previous) != {row.player_id for row in proposed.rows}:
        raise ValueError("RANKING_PROJECTION_ROSTER_CHANGED")
    changes = []
    for row in proposed.rows:
        prior = previous[row.player_id]
        if (row.rank, row.points, row.counted_results) == (prior.rank, prior.points, prior.counted_results):
            continue
        old = {r.edition_id for r in prior.counted_results}
        new = {r.edition_id for r in row.counted_results}
        changes.append(dict(player_id=row.player_id, prior_rank=prior.rank, proposed_rank=row.rank,
                            prior_points=prior.points, proposed_points=row.points,
                            newly_counted=sorted(new-old), no_longer_counted=sorted(old-new)))
    return sorted(changes, key=lambda row: row["player_id"])


def proposed_policy(previous, request):
    from beta_engine.domain.rankings.official import propose_next_season_policy

    # Operator names, preview IDs and branch pointers belong to the receipt.
    # Only sporting inputs determine the identity of the projected policy.
    key = dict(season_index=request.season_index, week=request.week, best_n=request.best_n,
               tie_break_version=previous.tie_break_version)
    return propose_next_season_policy(policy_id="best-n-" + canonical_hash(key),
                                      previous_effective=previous, best_n_override=request.best_n)


def _next_publication(runtime, request, target, in_step):
    """Reuse the reviewed transition's exact roster. Never execute it or edit a Saved root."""
    impact = _transition(runtime, request, target, in_step)
    # Include expired, archived results in both input fingerprints just
    # like the actual transition, even when called by the read-only API.
    with nullcontext() if in_step else runtime._step_scope():
        return _compare(runtime, request, target, impact)


def _projection_calculator(runtime, target, impact, lifecycle):
    state = runtime.state
    if impact.get("native_transition"):
        # The verified transition already owns the successor lifecycle. Keep
        # its entire native roster and L5 result history for both projections.
        from beta_engine.domain.players.calendar_native_ranking_bridge import native_ranking_players
        from beta_engine.domain.rankings import calendar_official
        from beta_engine.domain.tournaments.calendar_tour import ranking_week

        players = native_ranking_players(lifecycle)
        results = runtime.ranking_results(state, runtime.cp, target, target.calendar)

        def calculate(candidate):
            return calendar_official.calculate_calendar_official_ranking(
                run_id=state.run_id, branch_id=state.branch_id, run_calendar=target.calendar,
                week=ranking_week(target), policy=effective_policy(candidate, target).ranking,
                players=players, results=results, previous=state.rankings[-1],
            )

        return calculate

    def ordinary(candidate):
        return runtime.calculate_tour_ranking(
            candidate, runtime.cp, target=target, retired=tuple(impact["retired_player_ids"]), lifecycle=lifecycle,
        )

    return ordinary


def _compare(runtime, request, target, impact):
    from beta_engine.infrastructure.db.player_lifecycle_state import _parse_lifecycle_json

    lifecycle = _parse_lifecycle_json(json.dumps(impact["lifecycle"]))
    calculate = _projection_calculator(runtime, target, impact, lifecycle)
    state = runtime.state
    baseline = calculate(state)
    if baseline.fingerprint != impact["ranking_fingerprint"] or baseline.model_dump(mode="json") != impact["ranking"]:
        raise ValueError("RANKING_PROJECTION_BASELINE_MISMATCH")
    base = effective_policy(state, target)
    policy = proposed_policy(base.ranking, request)
    amendment = base.model_copy(update=dict(effective_week=target, ranking=policy))
    changes = tuple(sorted((*state.policies, amendment), key=lambda row: row.effective_week.ordinal))
    proposed = calculate(state.model_copy(update=dict(policies=changes)))
    return dict(baseline_fingerprint=baseline.fingerprint, proposed_fingerprint=proposed.fingerprint,
                roster_size=len(baseline.rows), changes=_change_rows(baseline, proposed))
