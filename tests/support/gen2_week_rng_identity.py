"""Non-adoption prototype: shadow the W-aware development kernel in tests only.

A sporting namespace is not proof of ancestry, authorization, Save ownership,
equivalent player state, or an audit anchor. Do not pass it to runtime service
or persistence APIs.
"""

import re
from dataclasses import dataclass
from typing import Literal

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.calendar_native_sporting_intake import (
    CalendarNativeSportingBirthAdvance,
)
from beta_engine.domain.players.calendar_sporting_week import (
    CalendarAnnualDevelopmentPolicy,
    develop_and_recover,
)
from beta_engine.domain.players.sporting import PlayerSportingRecord
from beta_engine.domain.run_packages import canonical_hash

LEGACY = "checkpoint-fingerprint.v1"
EXPERIMENT = "week-sporting-coordinate.v1"
Scope = Literal["official-tour", "exhibition"]


def _check_week(week: RunWeekPosition) -> None:
    if type(week) is not RunWeekPosition or type(week.calendar) is not RunCalendar:
        raise ValueError("Expected a typed Run week")
    c = week.calendar
    # Detect bypassed model construction (bool/int equality is insufficient).
    if any(type(x) is not int for x in (
        c.weeks_per_year, c.season_start_year_week, c.start_year, c.season_count,
        week.season_index, week.week,
    )) or type(c.schema_version) is not str:
        raise ValueError("Run week coordinates must have exact types")
    c.__post_init__()
    c.season_to_calendar(week.season_index, week.week)


def sporting_week_namespace(week: RunWeekPosition, *, scope: Scope) -> str:
    """Supply only stable W-aware coordinates to the kernel's source salt.

    Preserve the logical week and calendar basis; ignore horizon extensions.
    The existing kernel adds explicit seed, policy ID, player ID and canonical
    attribute name. Other effective inputs are retained as values applied to
    this draw, not globally mixed into every player's random stream.
    """
    _check_week(week)
    if type(scope) is not str or scope not in ("official-tour", "exhibition"):
        raise ValueError("Unknown weekly development scope")
    return canonical_hash({
        "domain": "annual-development.fractional-step",
        "version": EXPERIMENT,
        "scope": scope,
        "week": [week.calendar.schema_version, week.calendar.start_year,
                 week.calendar.weeks_per_year, week.calendar.season_start_year_week,
                 week.season_index, week.week],
    })


@dataclass(frozen=True)
class _DevelopmentInput:
    week: RunWeekPosition
    players: tuple[PlayerSportingRecord, ...]
    fingerprint: str  # Private test facade; not a checkpoint object.


@dataclass(frozen=True)
class _WorldInputs:
    players: tuple
    lifecycle_policy: object


def project_native_week_shadow(
    advance: CalendarNativeSportingBirthAdvance,
    completed_lifecycle,
    *,
    rng_policy: str,
):
    """Reuse the production arithmetic on one already authenticated W advance.

    Select the candidate only explicitly. A legacy control must reconstruct
    exact completed-week output from the original signed checkpoint source.
    Newborn/admission and all non-development event handling remain untouched.
    """
    if type(rng_policy) is not str or rng_policy not in (LEGACY, EXPERIMENT):
        raise ValueError("Unknown development RNG policy")
    if (
        type(advance) is not CalendarNativeSportingBirthAdvance
        or type(advance.seed) is not int
        or type(advance.policy) is not CalendarAnnualDevelopmentPolicy
    ):
        raise ValueError("Expected exact typed native sporting advance, policy and integer seed")
    _check_week(advance.completed_week)
    _check_week(completed_lifecycle.week)
    signed_source = advance.source_checkpoint_fingerprint
    if type(signed_source) is not str or re.fullmatch(r"[0-9a-f]{64}", signed_source) is None:
        raise ValueError("Expected original signed checkpoint source")
    if (
        completed_lifecycle.fingerprint != advance.source_lifecycle_fingerprint
        or (completed_lifecycle.run_id, completed_lifecycle.branch_id) != (advance.run_id, advance.branch_id)
        or completed_lifecycle.week != advance.completed_week
    ):
        raise ValueError("Expected exact owned completed lifecycle")
    if (
        type(advance.completed_players) is not tuple
        or any(type(p) is not PlayerSportingRecord for p in advance.completed_players)
        or type(advance.played_counts) is not tuple
        or any(type(item) is not tuple or len(item) != 2 for item in advance.played_counts)
    ):
        raise ValueError("Expected typed completed-week rosters and counts")
    ids = tuple(p.player_id for p in advance.completed_players)
    if (
        not ids
        or ids != tuple(sorted(set(ids)))
        or ids != tuple(p.player_id for p in completed_lifecycle.players)
        or ids != tuple(pid for pid, _ in advance.played_counts)
        or any(type(pid) is not str or type(n) is not int or n < 0 for pid, n in advance.played_counts)
    ):
        raise ValueError("Expected canonical and complete completed-week inputs")
    salt = (
        signed_source if rng_policy == LEGACY
        else sporting_week_namespace(advance.completed_week, scope="official-tour")
    )

    return develop_and_recover(
        _DevelopmentInput(advance.completed_week, advance.completed_players, salt),
        _WorldInputs(completed_lifecycle.players, completed_lifecycle.policy),
        completed_week=advance.completed_week,
        seed=advance.seed,
        policy=advance.policy,
        counts=advance.played_counts,
        official=True,
    )
