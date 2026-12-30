"""Z2 A: an ephemeral segmented index over the complete I1 ranking inputs."""

from __future__ import annotations

from dataclasses import dataclass
from heapq import nsmallest
from operator import attrgetter, itemgetter

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.canonical_records import ascii_hash
from beta_engine.domain.rankings.calendar_official import (
    CalendarDisciplinaryZero as Zero,
    CalendarOfficialRankingSnapshot as Snapshot,
    CalendarRankingPlayer as Player,
    CalendarRankingResult as Result,
    CalendarRankingRow as Row,
    CalendarRankingWeek as Week,
    OfficialRankingPolicy,
    calculate_calendar_official_ranking as stock,
)


@dataclass(slots=True)
class Prepared:
    """All index vectors refer to the current call's original tuples."""

    run_id: str
    branch_id: str
    run_calendar: RunCalendar
    week: Week
    policy: OfficialRankingPolicy
    players: tuple[Player, ...]
    results: tuple[Result, ...]
    previous: Snapshot | None
    disciplinary_zeros: tuple[Zero, ...]
    target: int
    eligible: list[int]
    groups: list[list[int]]
    completed: dict[int, int]
    editions: dict[str, int]
    zeros: list[tuple[Zero, ...]]
    prior: dict[str, int]


Order = list[tuple[int, int, tuple[int, ...]]]


def _ordinal(clock, week):
    return clock.ordinal(week.season_index, week.week)


def validate_previous(previous, calendar, target, run_id, branch_id):
    if previous is None:
        return None
    prior = Snapshot.model_validate_json(previous.model_dump_json())
    old = RunCalendar.from_metadata(prior.run_calendar)
    if (
        (prior.run_id, prior.branch_id) != (run_id, branch_id)
        or old.schema_version != calendar.schema_version
        or old.weeks_per_year != calendar.weeks_per_year
        or old.season_start_year_week != calendar.season_start_year_week
        or old.start_year != calendar.start_year
        or old.season_count > calendar.season_count
        or _ordinal(calendar, prior.week) + 1 != target
    ):
        raise ValueError("Previous calendar ranking candidate must be exact preceding week and scope")
    return prior


def roster(players, calendar, target):
    index = {p.player_id: i for i, p in enumerate(players)}
    if len(index) != len(players):
        raise ValueError("Duplicate ranking player identity")
    if len({p.tie_break_token for p in players}) != len(players):
        raise ValueError("Duplicate ranking tie-break token")
    eligible = []
    for i, player in enumerate(players):
        entry = _ordinal(calendar, player.tour_entry_week)
        if entry > target:
            raise ValueError("Future Tour entrant is not valid input for this week")
        if entry < target and not player.retired:
            eligible.append(i)
    return index, eligible


class NonstandardEdition(Exception):
    """No compact sort key for a damaged in-memory identifier."""


def group(results, index, calendar, target):
    # Identity and scope errors precede all result-date errors, including those
    # on otherwise invisible records. Release the historical set before sorting.
    if len({(r.edition_id, r.player_id) for r in results}) != len(results):
        raise ValueError("One resolved result per Edition/player required")
    if any(r.player_id not in index for r in results):
        raise ValueError("Unknown ranking result player")
    segments = [[] for _ in index]
    completed = {}
    editions = set()
    for i, r in enumerate(results):
        end = _ordinal(calendar, r.completed_week)
        public = _ordinal(calendar, r.first_publication_week)
        if not end < public <= target:
            raise ValueError("Ranking publication must follow completion without future leakage")
        duration = calendar.weeks_per_year if r.validity_weeks is None else r.validity_weeks
        if r.ranked and target - public < duration:
            completed[i] = end
            if type(r.edition_id) is not str:
                raise NonstandardEdition
            editions.add(r.edition_id)
            segments[index[r.player_id]].append(i)
    return segments, completed, {e: i for i, e in enumerate(sorted(editions))}


def penalties(zeros, index, run_id, branch_id, calendar, target):
    verified = tuple(Zero.model_validate_json(z.model_dump_json()) for z in zeros)
    if len({z.zero_id for z in verified}) != len(verified):
        raise ValueError("Duplicate disciplinary zero identity")
    if any(
        (z.run_id, z.branch_id) != (run_id, branch_id) or z.player_id not in index
        for z in verified
    ):
        raise ValueError("Disciplinary zero has foreign scope or unknown player")
    active = {}
    for z in verified:
        start = _ordinal(calendar, z.effective_week)
        if start > target:
            raise ValueError("Future disciplinary zero cannot enter this snapshot")
        if target - start < z.duration_weeks:
            active.setdefault(index[z.player_id], []).append(z)
    segments = [()] * len(index)
    for i, entries in active.items():
        segments[i] = tuple(sorted(entries, key=attrgetter("zero_id")))
    return verified, segments


def prepare(*, run_id, branch_id, run_calendar, week, policy, players, results,
            previous=None, disciplinary_zeros=()) -> Prepared:
    if run_calendar.schema_version != "run_calendar.v1":
        raise ValueError("Calendar ranking requires explicit versioned Run clock")
    target = _ordinal(run_calendar, week)
    prior = validate_previous(previous, run_calendar, target, run_id, branch_id)
    index, eligible = roster(players, run_calendar, target)
    groups, completed, editions = group(results, index, run_calendar, target)
    verified, zeros = penalties(disciplinary_zeros, index, run_id, branch_id, run_calendar, target)
    return Prepared(
        run_id, branch_id, run_calendar, week, policy, players, results, prior, verified,
        target, eligible, groups, completed, editions, zeros,
        {row.player_id: row.rank for row in prior.rows} if prior else {},
    )


def order_key(p: Prepared, j: int):
    result = p.results[j]
    return -result.points, -p.completed[j], p.editions[result.edition_id]


def top_k(p: Prepared, group, k: int, strategy: str):
    """Return original result indices, even when two awards have equal points."""
    if k <= 0 or not group:
        return ()
    if len(group) == 1:
        return (group[0],)

    def key(j):
        return order_key(p, j)

    if strategy == "heap" or (strategy == "auto" and len(group) >= 32 * k):
        return tuple(nsmallest(k, group, key=key))
    return tuple(sorted(group, key=key)[:k])


def rank_selected(p: Prepared, selections) -> Order:
    """Common final comparison for A and B. Use exact Python integers."""
    k = p.policy.best_n
    zero_profile = (0,) * k if p.eligible else ()
    ordered = []
    for i, counted in selections:
        player = p.players[i]
        if counted:
            scores = tuple(p.results[j].points for j in counted)
            total = sum(scores)
            missing = k - len(counted)
            profile = tuple(-s for s in scores) + (0,) * missing
            ages = tuple(-p.completed[j] for j in counted) + (1,) * missing if total else ()
        else:
            total, profile, ages = 0, zero_profile, ()
        key = (
            -total, profile, ages, p.prior.get(player.player_id, float("inf")),
            player.tie_break_token,
        )
        ordered.append((key, (i, total, counted)))
    ordered.sort(key=itemgetter(0))
    return [entry for _, entry in ordered]


def select(p: Prepared, strategy="sort") -> Order:
    if strategy not in ("sort", "heap", "auto"):
        raise ValueError("unknown laboratory selection strategy")
    return rank_selected(p, (
        (i, top_k(p, p.groups[i], p.policy.best_n - len(p.zeros[i]), strategy))
        for i in p.eligible
    ))


def fingerprint(p: Prepared) -> str:
    """Historical proof with the exact I1 keys, array order and escaped JSON."""
    payload = {}
    if p.disciplinary_zeros:
        payload["disciplinary_zeros"] = [
            z.model_dump(mode="json") for z in sorted(p.disciplinary_zeros, key=attrgetter("zero_id"))
        ]
    payload["players"] = [
        player.model_dump(mode="json") for player in sorted(p.players, key=attrgetter("player_id"))
    ]
    payload["results"] = [
        r.model_dump(mode="json") for r in sorted(p.results, key=attrgetter("edition_id", "player_id"))
    ]
    payload["run_calendar"] = p.run_calendar.to_metadata()
    return ascii_hash(payload)


def rows(p: Prepared, ordered: Order):
    return tuple(
        Row(
            rank=rank, player_id=p.players[i].player_id, points=total,
            counted_results=tuple(p.results[j] for j in counted),
            disciplinary_zeros=p.zeros[i],
        )
        for rank, (i, total, counted) in enumerate(ordered, 1)
    )


def materialize(p: Prepared, ordered: Order, fingerprint=fingerprint) -> Snapshot:
    return Snapshot(
        run_id=p.run_id, branch_id=p.branch_id, run_calendar=p.run_calendar.to_metadata(),
        week=p.week, policy=p.policy,
        previous_fingerprint=p.previous.fingerprint if p.previous else None,
        input_fingerprint=fingerprint(p),
        rows=rows(p, ordered),
    )


def calculate(*, strategy="sort", selector=None, fingerprint=fingerprint, **kwargs):
    try:
        prepared = prepare(**kwargs)
    except NonstandardEdition:
        return stock(**kwargs)
    ordered = select(prepared, strategy) if selector is None else selector(prepared)
    return materialize(prepared, ordered, fingerprint)
