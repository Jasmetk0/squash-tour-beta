"""The historical giant "compatible" season as an engine-neutral command plan.

The schedule, point tables, seeds, entrant rotation and command payloads are
those of ``scripts/giant_native_five_season_load.py`` at ``HARNESS_SHA``. They
are restated here without HTTP so that every engine version can receive them.
The runner compares this copy with the pinned harness before each new world,
and a unit test freezes its digest.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import types

HARNESS_SHA = "51dbde8990e0118af9827485ac12d3f27286c3e4"
HARNESS_PATH = "scripts/giant_native_five_season_load.py"
HARNESS_SHA256 = "1a379533adfe9a6e5e648300207c4ced6b00077fb310d2f29a63897646757ceb"
HISTORICAL_ENGINE_SHA = "c1d3b8964c51805f86569b0d953caab271f3f8a7"

RUN, BRANCH = "run", "branch"
WEEKS = 52
HORIZON = 6  # five signed seasons need a six-season clock in the harness
COMMAND_SEED = 231
# The world is prepared by Gen I up to this Saved week. Its first transition
# with a v2 Edition creates checkpoint v13 / Tour v5, the oldest shared format.
FIRST_WEEK = 3
# Later seasons need new signed prospect sources, a command only Gen I has.
LAST_WEEK = 51

_MAIN_WEEKS = tuple(range(4, 51))
_EXTRA_WEEKS = (*range(8, 49, 4), 44)
_TIERS = (("regional", 16, 100), ("challenger", 32, 250), ("international", 64, 500),
          ("major", 128, 1000), ("elite", 32, 1500))
_STAGES = ("champion", "finalist", "semifinal", "quarterfinal")


@dataclass(frozen=True)
class Edition:
    edition_id: str
    name: str
    week: int
    size: int
    points: int
    number: int
    entrant_offset: int

    @property
    def point_table(self):
        return {stage: round(self.points * 0.60 ** i)
                for i, stage in enumerate(_STAGES[:self.size.bit_length()])}


def digest(value) -> str:
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def season_schedule() -> tuple[Edition, ...]:
    """The 60 supported Main-only events of the first giant season."""
    rows = [(week, i, *_TIERS[i % len(_TIERS)]) for i, week in enumerate(_MAIN_WEEKS)]
    rows += [(week, len(_MAIN_WEEKS) + i, "side", (16, 32, 64)[i % 3], 125 + 50 * (i % 3))
             for i, week in enumerate(_EXTRA_WEEKS)]
    rows.append((51, 59, "world-championship", 128, 3000))
    schedule, previous, offset = [], None, 0
    for week, number, tier, requested, points in sorted(rows):
        if week != previous:
            previous, offset = week, 0
        size, tier = 4 if requested <= 32 else 8, tier + "-compatible"
        # The harness names its championship stand-in by the compatible draw.
        name = (f"World Championship compatibility surrogate ({size}-entrant Main)"
                if number == 59 else f"{tier.title()} Load Cup S1 W{week}")
        schedule.append(Edition(f"load-s01-w{week:02d}-{number:03d}-{tier}", name,
                                week, size, points, number, offset))
        offset += size
    return tuple(schedule)


def schedule_digest() -> str:
    return digest([asdict(e) | {"point_table": e.point_table} for e in season_schedule()])


def load_harness(source: bytes):
    """Load the pinned harness. Its only POSIX import is used for RSS, not here."""
    if hashlib.sha256(source).hexdigest() != HARNESS_SHA256:
        raise ValueError("Historical giant harness differs from its pinned content")
    text = source.decode("utf-8")
    if text.count("import resource\n") != 1:
        raise ValueError("Historical giant harness no longer matches the portable adapter")
    module = types.ModuleType("pinned_giant_harness")
    # dataclasses resolves string annotations through sys.modules.
    import sys
    sys.modules[module.__name__] = module
    exec(compile(text.replace("import resource\n", ""), HARNESS_PATH, "exec"), module.__dict__)
    return module


def check_schedule(harness) -> None:
    """Fail when this restatement and the pinned harness disagree on any event."""
    pinned = [e for e in harness.make_schedule(5, 60, profile="compatible") if e.season == 0]
    mine = season_schedule()
    fields = ("edition_id", "week", "size", "points", "number", "entrant_offset", "point_table")
    if [[getattr(e, f) for f in fields] for e in pinned] != [[getattr(e, f) for f in fields] for e in mine]:
        raise ValueError("Benchmark schedule differs from the pinned giant harness")


@dataclass(frozen=True)
class Workload:
    players: int
    born: int
    until_week: int  # last week that is played and transitioned

    def __post_init__(self):
        if self.players < 16:
            raise ValueError("Two simultaneous eight-player draws need at least 16 players")
        if self.born < 0:
            raise ValueError("Births cannot be negative")
        if not FIRST_WEEK <= self.until_week <= LAST_WEEK:
            raise ValueError(f"until_week must be {FIRST_WEEK}..{LAST_WEEK}")

    def identity(self):
        return {**asdict(self), "weeks_per_season": WEEKS, "first_week": FIRST_WEEK,
                "command_seed": COMMAND_SEED, "schedule": schedule_digest(),
                "harness_sha": HARNESS_SHA}


def planned_in(week: int):
    return [e for e in season_schedule() if e.week - 2 == week]


def played_in(week: int):
    return [e for e in season_schedule() if e.week == week]


def create_payload(edition: Edition, clock_week: dict) -> dict:
    return {
        "schema_version": "calendar_tournament_edition.v2",
        "edition_id": edition.edition_id,
        "name": edition.name,
        "week": {**clock_week, "week": edition.week},
        "announcement_week": {**clock_week, "week": edition.week - 1},
        "start_slot": 1,
        "simulation_seed": 90100 + edition.number,
        "main_entrant_count": edition.size,
        "ranked": True,
        "validity_weeks": WEEKS,
        "point_table": edition.point_table,
    }


def fields_for(editions, active_ids, initial_ids) -> dict[str, list[str]]:
    """Disjoint fields from the initial professionals, rotated by week."""
    active = set(active_ids)
    eligible = [p for p in initial_ids if p in active]
    needed = max((e.entrant_offset + e.size for e in editions), default=0)
    if len(eligible) < needed:
        raise ValueError(f"Need {needed} eligible initial players; got {len(eligible)}")
    base = editions[0].week * 19 % len(eligible) if editions else 0
    fields = {e.edition_id: [eligible[(base + e.entrant_offset + n) % len(eligible)]
                             for n in range(e.size)] for e in editions}
    flat = [p for ids in fields.values() for p in ids]
    if len(flat) != len(set(flat)):
        raise ValueError("A player cannot enter two simultaneous draws")
    return fields


def command(view, action, name, *, edition_id=None, data=None) -> dict:
    """One reviewed Admin command bound to the state the client last inspected."""
    return {
        "action": action, "command_id": name, "edition_id": edition_id,
        "expected_saved_head": view["saved_head_revision_id"],
        "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
        "expected_tour_fingerprint": view["tour_fingerprint"],
        "seed": COMMAND_SEED, "operator_label": "Admin",
        "audit_reason": "Reviewed actual configured native Tour operation",
        "data": data or {},
    }
