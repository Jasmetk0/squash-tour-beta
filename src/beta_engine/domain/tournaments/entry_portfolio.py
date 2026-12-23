"""One simultaneous portfolio decision slot, with no mutable or inferred policy.

The caller supplies then-public openings and resolved sporting evidence. A calendar
week is not a match collision. Neither personal priorities nor technical row order
can resolve a commitment or issue a sanction.
"""

import hashlib
from itertools import combinations
from typing import Literal

from pydantic import Field, FiniteFloat, model_validator

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.canonical_records import dumped_bytes
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash

Window = Literal["main", "qualification"]
Position = tuple[int, int]
FieldStatus = Literal["main", "qualification", "reserve", "outside_cut", "unresolved"]
TravelStatus = Literal["feasible", "infeasible", "unknown"]
# Frozen at the creation of a career. A career without it keeps the v1 result.
EntryResultFormat = Literal["entry_portfolio_result.v2"]


class EntryOpening(FrozenInput):
    edition_id: str = Field(min_length=1)
    window: Window
    source_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    field_frozen: bool = False
    final_commitment: bool = False


class PortfolioApplication(FrozenInput):
    edition_id: str = Field(min_length=1)
    player_id: str = Field(min_length=1)
    origin: Window
    application_id: str = Field(min_length=1)
    priority: int = Field(ge=1)
    origin_position: Position
    status: Literal["provisional", "confirmed", "withdrawn"] = "provisional"
    locked_through: Position | None = None

    @property
    def key(self):
        return (self.player_id, self.edition_id)


class EntryObligation(FrozenInput):
    """Known latest accepted status, not a forecast of progressing in a draw."""

    player_id: str = Field(min_length=1)
    edition_id: str = Field(min_length=1)
    field: FieldStatus
    match_positions: tuple[Position, ...] = ()
    still_competing_from: str | None = None

    @model_validator(mode="after")
    def check_positions(self):
        if self.match_positions != tuple(sorted(set(self.match_positions))) or any(
            week < 0 or slot < 1 for week, slot in self.match_positions
        ):
            raise ValueError("Scheduled obligations require unique canonical positions")
        if self.still_competing_from == self.edition_id:
            raise ValueError("Still Competing must name a different Edition")
        return self


class EntryTravelCheck(FrozenInput):
    player_id: str = Field(min_length=1)
    editions: tuple[str, str]
    feasibility: TravelStatus
    source_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def check_editions(self):
        if self.editions[0] >= self.editions[1]:
            raise ValueError("Travel evidence needs a canonical pair")
        return self


class OccupiedPriorities(FrozenInput):
    """Priority numbers one player used in Editions that already left the live list.

    A priority number is a technical label. It never decides an admission, a
    Draw or a ranking. It is retained only so that later applications receive
    the exact numbers of the v1 result, which keeps every earlier application.
    """

    player_id: str = Field(min_length=1)
    ranges: tuple[tuple[int, int], ...] = Field(min_length=1)

    @model_validator(mode="after")
    def check_ranges(self):
        previous = -1
        for first, last in self.ranges:
            if first < 1 or last < first or first <= previous + 1:
                raise ValueError("Occupied priorities require disjoint canonical ranges")
            previous = last
        return self


class ClosedEntryList(FrozenInput):
    """One Edition whose complete final list stays in the preceding decision."""

    edition_id: str = Field(min_length=1)
    applications: int = Field(ge=1)
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")


class FrozenEntryPortfolio(FrozenInput):
    schema_version: Literal["frozen_entry_portfolio.v1"] = "frozen_entry_portfolio.v1"
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    week: RunWeekPosition
    slot: int = Field(ge=1)
    eligible: tuple[tuple[str, str], ...]
    openings: tuple[EntryOpening, ...]
    applications: tuple[PortfolioApplication, ...]
    obligations: tuple[EntryObligation, ...] = ()
    travel: tuple[EntryTravelCheck, ...] = ()

    @model_validator(mode="after")
    def check_keys(self):
        for keys in (
            self.eligible,
            tuple(row.edition_id for row in self.openings),
            tuple(row.key for row in self.applications),
            tuple((row.player_id, row.edition_id) for row in self.obligations),
            tuple((row.player_id, row.editions) for row in self.travel),
        ):
            if keys != tuple(sorted(set(keys))):
                raise ValueError("Entry portfolio inputs require unique canonical keys")
        if not {edition for _, edition in self.eligible} <= {row.edition_id for row in self.openings}:
            raise ValueError("Eligibility cannot refer to an unavailable Edition")
        if len({row.application_id for row in self.applications}) != len(self.applications):
            raise ValueError("Application identities must be unique")
        return self

    @property
    def position(self):
        return (self.week.ordinal, self.slot)

    @property
    def fingerprint(self):
        return hashlib.sha256(dumped_bytes(self)).hexdigest()


class FrozenEntryPortfolioV2(FrozenEntryPortfolio):
    """The same decision input over live Editions, plus evidence of the closed ones."""

    schema_version: Literal["frozen_entry_portfolio.v2"] = "frozen_entry_portfolio.v2"
    occupied_priorities: tuple[OccupiedPriorities, ...] = ()
    closed: tuple[ClosedEntryList, ...] = ()

    @model_validator(mode="after")
    def check_closed(self):
        _check_history(self.occupied_priorities, self.closed, self.applications)
        if {row.edition_id for row in self.closed} & {row.edition_id for row in self.openings}:
            raise ValueError("A closed Entry list cannot open again")
        return self


def _check_history(occupied, closed, applications):
    for keys in (tuple(row.player_id for row in occupied), tuple(row.edition_id for row in closed)):
        if keys != tuple(sorted(set(keys))):
            raise ValueError("Closed Entry evidence requires unique canonical keys")
    if {row.edition_id for row in closed} & {row.edition_id for row in applications}:
        raise ValueError("A closed Entry list cannot also be live")


class EntryPreference(FrozenInput):
    player_id: str = Field(min_length=1)
    edition_id: str = Field(min_length=1)
    interested: bool
    score: FiniteFloat
    evidence: str = Field(pattern=r"^[a-f0-9]{64}$")

    @property
    def key(self):
        return (self.player_id, self.edition_id)


class EntryAttention(FrozenInput):
    player_id: str
    editions: tuple[str, str]
    reason: Literal["match_collision", "travel_infeasible", "travel_unresolved", "still_competing"]
    timing: Literal["provisional", "main_close", "final_commitment"]


class EntryPortfolioResult(FrozenInput):
    schema_version: Literal["entry_portfolio_result.v1"] = "entry_portfolio_result.v1"
    frozen_fingerprint: str
    preferences_fingerprint: str
    applications: tuple[PortfolioApplication, ...]
    changed: tuple[tuple[str, str], ...]
    attention: tuple[EntryAttention, ...]


class EntryPortfolioResultV2(EntryPortfolioResult):
    """One decision without repeating the lists of Editions that were already drawn.

    ``applications`` holds every application of a live Edition, including the
    withdrawn ones. ``closed`` names the lists dropped at this decision; their
    full rows are the preceding decision's, which is never rewritten.
    """

    schema_version: Literal["entry_portfolio_result.v2"] = "entry_portfolio_result.v2"
    occupied_priorities: tuple[OccupiedPriorities, ...]
    closed: tuple[ClosedEntryList, ...]

    @model_validator(mode="after")
    def check_closed(self):
        _check_history(self.occupied_priorities, self.closed, self.applications)
        return self


def read_entry_portfolio_result(text, result_format: EntryResultFormat | None) -> EntryPortfolioResult:
    """Read one stored result in exactly the format that its career owns."""
    model = EntryPortfolioResult if result_format is None else EntryPortfolioResultV2
    return model.model_validate_json(text)


def _merged(ranges):
    """Canonical disjoint ranges of the union, without listing single numbers."""
    merged = []
    for first, last in sorted(ranges):
        if merged and first <= merged[-1][1] + 1:
            merged[-1][1] = max(merged[-1][1], last)
        else:
            merged.append([first, last])
    return tuple(tuple(row) for row in merged)


class _FreePriorities:
    """Rising priority numbers that are neither in ``taken`` nor in ``ranges``."""

    def __init__(self, taken, ranges):
        self.number, self.taken, self.ranges, self.at = 0, taken, ranges, 0

    def next(self):
        self.number += 1
        while True:
            while self.at < len(self.ranges) and self.ranges[self.at][1] < self.number:
                self.at += 1
            if self.at < len(self.ranges) and self.ranges[self.at][0] <= self.number:
                self.number = self.ranges[self.at][1] + 1
            elif self.number in self.taken:
                self.number += 1
            else:
                return self.number


def entry_list_fingerprint(rows):
    """Identity of one Edition's complete list in canonical player order."""
    return canonical_hash([row.model_dump(mode="json") for row in rows])


def close_entry_lists(applications, occupied, closed_editions):
    """Split canonical applications into the live list and closed evidence.

    A withdrawn application never occupied its number for later decisions, so
    its number becomes free again exactly as in the v1 result.
    """
    closed_editions = frozenset(closed_editions)
    live, lists, numbers = [], {}, {}
    for row in applications:
        if row.edition_id not in closed_editions:
            live.append(row)
            continue
        lists.setdefault(row.edition_id, []).append(row)
        if row.status != "withdrawn":
            numbers.setdefault(row.player_id, []).append((row.priority, row.priority))
    kept = {row.player_id: row for row in occupied}
    for player, added in numbers.items():
        if player in kept:
            added.extend(kept[player].ranges)
        kept[player] = OccupiedPriorities(player_id=player, ranges=_merged(added))
    return tuple(live), tuple(kept[player] for player in sorted(kept)), tuple(
        ClosedEntryList(edition_id=edition, applications=len(rows), fingerprint=entry_list_fingerprint(rows))
        for edition, rows in sorted(lists.items())
    )


def resolve_entry_portfolio(frozen: FrozenEntryPortfolio, preferences) -> EntryPortfolioResult:
    """Apply one complete set of scored choices only after everyone has decided."""
    choices = tuple(sorted(preferences, key=lambda row: row.key))
    if tuple(row.key for row in choices) != frozen.eligible:
        raise ValueError("Entry decisions do not exactly cover the frozen eligible players/Editions")
    openings = {row.edition_id: row for row in frozen.openings}
    existing = {row.key: row for row in frozen.applications}
    scores = {row.key: row.score for row in choices if row.interested}
    requested = set(scores)
    eligible = set(frozen.eligible)
    v2 = isinstance(frozen, FrozenEntryPortfolioV2)
    closed_ranges = {row.player_id: row.ranges for row in frozen.occupied_priorities} if v2 else {}
    by_player = {}
    for key in requested | set(existing):
        player, edition = key
        prior = existing.get(key)
        opening = openings.get(edition)
        locked = prior and prior.locked_through is not None and frozen.position <= prior.locked_through
        if prior and (locked or not opening or opening.field_frozen or prior.status == "confirmed"):
            if prior.status != "withdrawn":
                by_player.setdefault(player, []).append((key, prior))
        elif key in requested:
            by_player.setdefault(player, []).append((key, prior))
    after = dict(existing)
    for player, rows in sorted(by_player.items()):
        def order(pair):
            key, _row = pair
            return (-scores[key], key[1]) if key in scores else (float("inf"), key[1])

        occupied = {row.priority for key, row in rows if row and (
            key[1] not in openings or openings[key[1]].field_frozen or row.status == "confirmed"
            or (row.locked_through is not None and frozen.position <= row.locked_through)
        )}
        free = _FreePriorities(occupied, closed_ranges.get(player, ()))
        for key, prior in sorted(rows, key=order):
            opening = openings.get(key[1])
            locked = prior and prior.locked_through is not None and frozen.position <= prior.locked_through
            if locked or not opening or opening.field_frozen or (prior and prior.status == "confirmed"):
                continue
            priority = free.next()
            if prior is None:
                application_id = canonical_hash([frozen.run_id, frozen.branch_id, *key, frozen.position])
                prior = PortfolioApplication(edition_id=key[1], player_id=player, origin=opening.window,
                                             application_id=application_id, priority=priority, origin_position=frozen.position)
            elif prior.status == "withdrawn":
                # A fresh application must not inherit earlier Main eligibility.
                application_id = canonical_hash([frozen.run_id, frozen.branch_id, *key, frozen.position])
                prior = prior.model_copy(update={"origin": opening.window, "application_id": application_id,
                                                      "origin_position": frozen.position})
            after[key] = prior.model_copy(update={
                "priority": priority,
                "status": "confirmed" if opening.final_commitment else "provisional",
            })
    for key, prior in existing.items():
        opening = openings.get(prior.edition_id)
        locked = prior.locked_through is not None and frozen.position <= prior.locked_through
        # A lock controls AI choice, not a real Final Commitment transition.
        if (locked or (opening and opening.field_frozen)) and opening and opening.final_commitment and prior.status == "provisional":
            after[key] = prior.model_copy(update={"status": "confirmed"})
        if (key in eligible and key not in requested and opening and not opening.field_frozen
                and not locked and prior.status == "provisional"):
            after[key] = prior.model_copy(update={"status": "withdrawn"})
    attention = _attention(frozen, after)
    values = dict(
        frozen_fingerprint=frozen.fingerprint,
        preferences_fingerprint=canonical_hash([row.model_dump(mode="json") for row in choices]),
        applications=tuple(after[key] for key in sorted(after)),
        changed=tuple(key for key in sorted(after) if after[key] != existing.get(key)),
        attention=attention,
    )
    if v2:
        return EntryPortfolioResultV2(**values, occupied_priorities=frozen.occupied_priorities, closed=frozen.closed)
    return EntryPortfolioResult(**values)


def _attention(frozen, after):
    obligations = {}
    for row in frozen.obligations:
        app = after.get((row.player_id, row.edition_id))
        if app and app.status != "withdrawn":
            obligations.setdefault(row.player_id, []).append(row)
    travel = {(row.player_id, row.editions): row.feasibility for row in frozen.travel}
    results = []
    for player, rows in sorted(obligations.items()):
        for a, b in combinations(rows, 2):
            pair = (a.edition_id, b.edition_id)
            if set(a.match_positions) & set(b.match_positions):
                reason = "match_collision"
            elif a.still_competing_from == b.edition_id or b.still_competing_from == a.edition_id:
                reason = "still_competing"
            elif travel.get((player, pair)) in {"infeasible", "unknown"}:
                reason = "travel_infeasible" if travel[(player, pair)] == "infeasible" else "travel_unresolved"
            else:
                continue
            apps = after[(player, pair[0])], after[(player, pair[1])]
            timing = ("final_commitment" if all(app.status == "confirmed" for app in apps)
                      else "main_close" if a.field == b.field == "main" else "provisional")
            results.append(EntryAttention(player_id=player, editions=pair, reason=reason, timing=timing))
    return tuple(results)
