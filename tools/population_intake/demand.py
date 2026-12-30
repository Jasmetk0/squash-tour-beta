"""Demographic capacity bounds for a user's simultaneous tournament scenarios.

Active prospects count towards supply. No Turn Pro, ranking, application,
travel or Health model runs here. A positive deficit is unavoidable under the
given constraints. A zero deficit cannot establish actual sporting readiness.
"""

import json
from collections import Counter, defaultdict, deque
from collections.abc import Iterable
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

from beta_engine.domain.calendar.run_calendar import RunCalendar


class Demand(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    season_index: int = Field(ge=0)
    week: int = Field(ge=1)
    tournament: str
    category: str
    places: int = Field(ge=1)
    min_age: int | None = Field(default=None, ge=0)
    max_age: int | None = Field(default=None, ge=0)
    region: str | None = None

    @model_validator(mode="after")
    def check_filters(self):
        for label in (self.tournament, self.category, self.region):
            if label is not None and (not label or label != label.strip()):
                raise ValueError("Scenario labels must be nonempty and unpadded")
        if self.min_age is not None and self.max_age is not None and self.min_age > self.max_age:
            raise ValueError("Scenario minimum age exceeds maximum")
        return self

    def accepts(self, age: int, region: str) -> bool:
        return (
            (self.min_age is None or self.min_age <= age)
            and (self.max_age is None or age <= self.max_age)
            and (self.region is None or self.region == region)
        )


def _unique_fields(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("Duplicate field in tournament demand")
    return row


def _ordered(demands):
    by_key = {}
    for event in demands:
        key = event.season_index, event.week, event.tournament
        if key in by_key:
            raise ValueError(f"Duplicate tournament in one week: {event.tournament}")
        by_key[key] = event
    return tuple(by_key[key] for key in sorted(by_key))


def read_demands(path: Path | str, clock: RunCalendar) -> tuple[Demand, ...]:
    rows = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique_fields)
    if not isinstance(rows, list):
        raise ValueError("Tournament demand must be a JSON list")
    events = _ordered(Demand.model_validate(row) for row in rows)
    for event in events:
        clock.ordinal(event.season_index, event.week)
    return events


def _augment(graph, source, sink):
    """Find a shortest residual path, allowing earlier choices to be rerouted."""
    queue = deque([source])
    parent = {source: None}
    while queue and sink not in parent:
        node = queue.popleft()
        for other, capacity in graph[node].items():
            if capacity and other not in parent:
                parent[other] = node
                queue.append(other)
    if sink not in parent:
        return 0
    path = []
    node = sink
    while node != source:
        path.append((parent[node], node))
        node = parent[node]
    amount = min(graph[a][b] for a, b in path)
    for a, b in path:
        graph[a][b] -= amount
        graph[b][a] += amount
    return amount


def _maximum(events, supply):
    # Integral max flow, with one capacity per population bucket. The graph
    # scales with the number of demographic groups, never the number of seats.
    source, sink = 0, 1
    graph = defaultdict(Counter)
    for index, event in enumerate(events, start=2):
        graph[source][index] = event.places
        for bucket, count in supply.items():
            if event.accepts(*bucket):
                graph[index][bucket] = min(event.places, count)
                graph[bucket][sink] = count
    total = 0
    while amount := _augment(graph, source, sink):
        total += amount
    return total


def _capacity(events, supply):
    places = sum(event.places for event in events)
    if len(events) == 1:
        eligible = sum(n for group, n in supply.items() if events[0].accepts(*group))
        fillable = min(places, eligible)
    else:
        fillable = _maximum(events, supply)
    return {"places": places, "fillable": fillable, "shortfall": places - fillable}


def analyse(demands: Iterable[Demand], population: Counter[tuple[int, str]]) -> dict:
    """Evaluate events and categories independently, then jointly for one week."""
    events = _ordered(demands)
    if len({(e.season_index, e.week) for e in events}) > 1:
        raise ValueError("Demand analysis requires one simultaneous week")
    if any(type(n) is not int or n < 0 for n in population.values()):
        raise ValueError("Population counts must be nonnegative integers")
    supply = {group: n for group, n in population.items() if n}
    groups = defaultdict(list)
    for event in events:
        groups[event.category].append(event)
    return {
        "events": [
            {**event.model_dump(exclude_none=True), **_capacity([event], supply)}
            for event in events
        ],
        "categories": [
            {"category": category, **_capacity(groups[category], supply)}
            for category in sorted(groups)
        ],
        "joint": _capacity(events, supply),
    }
