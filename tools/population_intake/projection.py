"""Weekly, calendar-native demographic flow. Age changes precede same-week capacity checks."""

from collections import Counter, defaultdict
from hashlib import sha256

from beta_engine.core.numerics_v3 import VERSION as MATH
from beta_engine.core.sport_arithmetic import selected
from beta_engine.domain.players.sport_rng_v3 import VERSION, world_stream
from beta_engine.experiment_gen2 import native_creation

from .demand import analyse
from .schedule import Schedule, countries


class Population:
    """Ordinary birthdays move entire age/region cells together in their year week."""

    def __init__(self, world, regions):
        self.retire_at = world.lifecycle_policy.automatic_retirement_age
        self.seen = set()
        self.active = Counter()
        self.birthdays = defaultdict(Counter)
        self.regions = regions
        for person in world.players:
            self.add(person.player_id, person.country_code, person.age_years_at_season_start, person.birth_year_week)

    def add(self, pid, country, age, year_week):
        if pid in self.seen or age >= self.retire_at:
            raise ValueError("Duplicate or retired arrival")
        self.seen.add(pid)
        key = age, self.regions[country]
        self.active[key] += 1
        self.birthdays[year_week][key] += 1

    def advance(self, year_week):
        retired = 0
        aged = Counter()
        for (age, region), count in self.birthdays[year_week].items():
            self.active[age, region] -= count
            if age + 1 == self.retire_at:
                retired += count
            else:
                aged[age + 1, region] += count
        self.active.update(aged)
        self.birthdays[year_week] = aged
        return retired

    def snapshot(self):
        ages, regions = Counter(), Counter(dict.fromkeys(self.regions.values(), 0))
        for (age, region), count in self.active.items():
            if count:
                ages[age] += count
                regions[region] += count
        return {"active": ages.total(), "by_age": dict(sorted(ages.items())),
                "by_region": dict(sorted(regions.items()))}


def _season(pop, plan, index, volumes, demands, skip_opening):
    before = pop.active.total()
    admissions = retired = estimated = skipped = 0
    digest = sha256()
    capacity = []
    weekly = []
    for week, count in enumerate(volumes, 1):
        clock = plan.clock
        pos = clock.season_to_calendar(index, week)
        first = index == 0 and week == 1
        # The generated pool's age already includes its opening birthday.
        exits = 0 if first else pop.advance(pos.year_week)
        retired += exits
        admitted = 0
        for row in plan.arrivals(index, week, count):
            if first and skip_opening:
                skipped += 1
                continue
            pop.add(row.player_id, row.country, 15, pos.year_week)
            digest.update(f"{week}\t{row.country}\t{row.player_id}\n".encode())
            estimated += row.estimated_population
            admitted += 1
        admissions += admitted
        if events := demands.get((index, week)):
            capacity.append({"week": week, **analyse(events, +pop.active)})
        weekly.append([week, admitted, exits, before + admissions - retired])
    final = pop.snapshot()
    if final["active"] != before + admissions - retired or admissions + skipped != sum(volumes):
        raise ValueError("Season does not conserve active population or admissions")
    return {
        "season_index": index, "start_year": clock.start_year + index,
        "before": before, "planned": sum(volumes), "omitted_opening": skipped,
        "admitted": admissions, "retired": retired, **final, "capacity": capacity,
        "estimated_population_admissions": estimated, "admitted_sha256": digest.hexdigest(),
        "weekly": weekly,
    }


def project(clock, generation, *, target=None, skip_opening=False, demands=()):
    if skip_opening and target is None:
        raise ValueError("Opening omission requires an explicit intake target")
    # Use the genuine preview for the initial pool, never construct or publish a Saved career.
    opening, _ = native_creation._prepare(
        "Population study", clock, generation, None,
        weekly_rng=VERSION if target is not None else "logical-week.v2",
        numerics=MATH if target is not None else None,
    )
    world = opening.world
    projection = countries(opening)
    regions = {country.code: country.region for country in projection.countries}
    by_week = defaultdict(list)
    for event in demands:
        clock.ordinal(event.season_index, event.week)
        if event.region is not None and event.region not in regions.values():
            raise ValueError(f"Unknown geographic region {event.region!r}")
        by_week[event.season_index, event.week].append(event)

    pop = Population(world, regions)
    initial = pop.snapshot()
    seasons = []
    with selected(world_stream(world)):
        plan = Schedule(opening, projection, target)
        for index in range(clock.season_count):
            volumes = plan.volumes(index)
            if volumes is None:
                break
            seasons.append(_season(pop, plan, index, volumes, by_week, skip_opening))

    return {
        "schema": "population_intake.study.v1",
        "scope": "Non-retired players including prospects. No future Turn Pro, matches, Health or Entry.",
        "status": "complete" if plan.limit_at is None else "native_annual_limit_exceeded",
        "first_unmodelled_season_index": plan.limit_at,
        "clock": clock.to_metadata(), "generation": generation.model_dump(mode="json"),
        "world_country_fingerprint": projection.content_fingerprint,
        "pool_fingerprint": world.fingerprint,
        "weekly_rng": world.weekly_rng, "numerics": world.numerics,
        "automatic_retirement_age": pop.retire_at,
        "target": target, "skip_opening": skip_opening, "initial": initial,
        "weekly_columns": ["week", "admitted", "retired", "active"],
        "seasons": seasons,
    }
