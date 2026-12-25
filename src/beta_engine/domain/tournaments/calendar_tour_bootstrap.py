"""Construct an initial Tour without opening a persistence service."""

from beta_engine.domain.rankings.calendar_official import (
    calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarTourPolicy,
    CalendarTourState,
    ranking_week,
)


def initial_tour(clock, cp, lifecycle, effective_week, *, best_n=15, pre_tour=None, timeline=None):
    """Initial native policy and empty Official ranking for a configured Tour."""
    policy = CalendarTourPolicy(
        effective_week=effective_week,
        ranking=timeline.at(effective_week) if timeline else OfficialRankingPolicy(
            policy_id="native-tour.initial.v1",
            best_n=best_n,
        ),
    )
    policies = (policy,)
    if timeline:
        policies += tuple(
            CalendarTourPolicy(effective_week=c.effective_week, ranking=c.ranking)
            for c in timeline.changes if c.effective_week.ordinal > effective_week.ordinal
        )
    ranking = calculate_calendar_official_ranking(
        run_id=cp.run_id,
        branch_id=cp.branch_id,
        run_calendar=clock,
        week=ranking_week(cp.week),
        policy=policy.ranking,
        players=(),
        results=(),
    )
    return CalendarTourState(
        run_id=cp.run_id,
        branch_id=cp.branch_id,
        week=effective_week,
        checkpoint_fingerprint=cp.fingerprint,
        lifecycle_fingerprint=lifecycle.fingerprint,
        policies=policies,
        rankings=(ranking,),
        pre_tour_turn_pro=pre_tour,
    )
