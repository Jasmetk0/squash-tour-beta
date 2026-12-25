"""Simulate the two reviewed FAX opening windows from the native population."""

from collections import Counter
from dataclasses import dataclass

from beta_engine.application.calendar_package_run_adapter import (
    CalendarPackageRunAdapter,
)
from beta_engine.application.fax_preseason import PreseasonSource, preseason_decisions
from beta_engine.application.fax_reference_entry_schedule import (
    REGULAR_IDS,
    plan_regular_entries,
)
from beta_engine.application.pre_alpha_fax_reference_opening import opening_plan_for
from beta_engine.application.prestart_entry_timing import planned_opening
from beta_engine.application.season_entry_list_service import SeasonEntryListService
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.core import DeterministicRng, SeedScope
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.calendar.season_weeks import age_at_calendar_position
from beta_engine.domain.entries import EntryEngine, EntryTarget
from beta_engine.domain.players.calendar_lifecycle import (
    CalendarInitialProfessionalIdentity,
)
from beta_engine.domain.players.prestart_turn_pro import TURN_PRO, PrestartTurnPro
from beta_engine.domain.prestart_history import historical_records
from beta_engine.domain.rankings.official import (
    OfficialRankingPolicy,
    ranking_order_key,
)
from beta_engine.domain.run_packages import (
    CanonicalPackageDocument,
    PackageEntity,
    PackageType,
    canonical_hash,
)
from beta_engine.domain.tournaments.edition_entry_timing import (
    PrestartEntryTiming,
    resolve_entry_timing,
)
from beta_engine.domain.tournaments.opening_main import (
    AnnouncedOpeningMain,
    OpeningMainTiming,
)
from beta_engine.domain.tournaments.prestart_entry import (
    ANNOUNCEMENT,
    PUBLICATION,
    OfficialPublication,
    PublicAnnouncement,
    Standing,
    edition_version,
    unbound_edition,
)
from beta_engine.domain.tournaments.prestart_participation import (
    PARTICIPATION,
    PrestartParticipation,
)

CALENDAR = "calendar-2000-2001"
HISTORY = "fax-opening-history-v1"


# Separate, owner-approved opt-in for a fresh test Run. Never extend the v1
# fixture or infer this plan merely from an Edition's place on the calendar.
_FOLLOWING_V1 = {
    "schema_version": "fax_test_following.v1",
    "approval": "Radim 2026-12-12, fresh disposable copy only",
    "editions": {
        "FAX-ACCEPT-WT-003": {
            "notice": 30,
            "main": 31,
            "draw": 1,
            "play": 2,
            "category": "GOLD",
        },
        "FAX-ACCEPT-WT-004": {
            "notice": 31,
            "main": 32,
            "draw": 2,
            "play": 3,
            "category": "PLATINUM",
        },
    },
}


FOLLOWING = {
    **_FOLLOWING_V1,
    "schema_version": "fax_test_following.v2",
    "entry_availability": "automatic_retirement_at_play.v1",
}


# Pin the approved Draw and play scope. All Entry dates come from the
# planner against the unbound calendar, on both creation and replay.
SEVEN = {
    **FOLLOWING,
    "schema_version": "fax_test_following.v3",
    "approval": "Work 2026-12-12, fresh disposable copy only, #2108",
    "editions": {
        **FOLLOWING["editions"],
        "FAX-ACCEPT-WT-005": {"draw": 3, "play": 4},
        "FAX-ACCEPT-WT-006": {"draw": 3, "play": 4},
        "FAX-ACCEPT-WT-007": {"draw": 4, "play": 5},
    },
}


# Edition 008 closes Main in YW36. Its Q and WC are live W1 operations.
FIRST_LIVE = "FAX-ACCEPT-WT-008"
EIGHT_MAIN = {
    **SEVEN,
    "schema_version": "fax_test_following.v4",
    "approval": "Work 2026-12-12, #2108, fresh copy through the last prestart Main",
    "editions": {**SEVEN["editions"], FIRST_LIVE: {"draw": 5, "play": 6}},
    "live_qualification": FIRST_LIVE,
}


# v5 freezes only what actually happened before the opening of W1.
OPENING_MAIN = ("FAX-ACCEPT-WT-009", "FAX-ACCEPT-WT-010", "FAX-ACCEPT-WT-011")
ELEVEN_NOTICE = {
    **EIGHT_MAIN,
    "schema_version": "fax_test_following.v5",
    "approval": "Work 2026-12-12, fresh #2108 copy through the last prestart notice",
    "archived_main": list(OPENING_MAIN[:2]),
    "notice_only": OPENING_MAIN[2],
}


def reviewed_plan(value):
    stored = canonical_hash(value)
    for plan in (ELEVEN_NOTICE, EIGHT_MAIN, SEVEN, FOLLOWING, _FOLLOWING_V1):
        if stored == canonical_hash(plan):
            return plan
    raise ValueError("Unreviewed following FAX schedule")


def following_plan(packages):
    for version in packages.package_versions:
        if version.package_id == HISTORY and "following" in version.provenance:
            return reviewed_plan(version.provenance["following"])
    return None


def document(name, records, provenance, *, scope="entry_history"):
    return CanonicalPackageDocument(
        package_type=PackageType.CALENDAR,
        package_id=name,
        source_version=1,
        explicit_scope=(scope,),
        provenance=provenance,
        entities=tuple(
            PackageEntity(
                source_entity_id=r["record_id"],
                entity_kind=r["schema_version"],
                scope=scope,
                payload=r,
            )
            for r in records
        ),
    )


def _approved_timing(dates, expected):
    if expected != {"draw": dates.draw.week, "play": dates.play.week}:
        raise ValueError("Changed approved FAX Draw or play week")
    if dates.event_id != FIRST_LIVE:
        return dates.prestart_timing()
    if dates.main_close.ordinal != -1 or dates.qualification.ordinal != 0:
        raise ValueError("Expected the last prestart Main and live W1 Qualification")
    return PrestartEntryTiming(
        schema_version="prestart_entry_timing.v1",
        announcement=dates.announcement,
        main_open=dates.main_open,
        draw=dates.draw,
    )


def _regular_sources(packages, events, scope):
    entities = {
        e.source_entity_id: e
        for e in packages.entities
        if e.source_package_id == CALENDAR and e.source_entity_id in REGULAR_IDS
    }
    originals = []
    for event in events:
        if event.event_id not in REGULAR_IDS:
            continue
        entity = entities[event.event_id]
        original = unbound_edition(entity) if event.event_id in scope else entity
        if original.content_fingerprint != entity.source_baseline_fingerprint:
            raise ValueError("Edited regular FAX Edition")
        originals.append(
            event.model_copy(
                update={
                    "event_level_overrides": original.payload["event_level_overrides"]
                }
            )
        )
    return originals


def _regular_timings(packages, events, clock, scope):
    originals = _regular_sources(packages, events, scope)
    return {
        dates.event_id: _approved_timing(dates, scope[dates.event_id])
        for dates in plan_regular_entries(originals, clock)
        if dates.event_id in scope
    }


def _following_week(event, plan, play):
    return (
        event.season == plan["season"]
        and event.start_season_week == play
        and event.end_season_week == play
        and event.calendar_year == plan["calendar_year"]
        and event.year_week == plan["play_year_week"] + play - 1
    )


def _validate_following_event(event, plan, row):
    error = "Changed following test Edition"
    if event.category != row["category"] or not _following_week(event, plan, row["play"]):
        raise ValueError(error)
    expected_sizes = (24, 16) if row["category"] == "GOLD" else (32, 24)
    if (event.wild_cards, event.qualifier_spots, event.ranking_status) != (2, 4, "ranked"):
        raise ValueError(error)
    if (event.main_draw_size, event.qualification_draw_size) != expected_sizes:
        raise ValueError(error)


def _event_timing(packages, play, event, entity, plan, extra, regular):
    eid = event.event_id
    if eid not in extra:
        return planned_opening(packages, entity, play)
    if eid in regular:
        return regular[eid]
    row = extra[eid]
    _validate_following_event(event, plan, row)
    return PrestartEntryTiming(
        schema_version="prestart_entry_timing.v1",
        announcement=entry_position(
            play.calendar, row["notice"] - plan["play_year_week"]
        ),
        main_open=entry_position(
            play.calendar, row["main"] - plan["play_year_week"]
        ),
        draw=entry_position(play.calendar, row["draw"] - 1),
    )


def opening_events(packages, play, *, following=None):
    plan = opening_plan_for(packages, CALENDAR)
    if not plan or play.ordinal != 0:
        raise ValueError("Missing reviewed FAX opening")
    calendar = CalendarPackageRunAdapter.project_calendar(
        packages, package_id=CALENDAR
    ).calendar
    extra = following["editions"] if following else {}
    regular = (
        _regular_timings(packages, calendar.events, play.calendar, extra)
        if following in (SEVEN, EIGHT_MAIN, ELEVEN_NOTICE)
        else {}
    )
    for eid in [*plan["edition_ids"], *extra]:
        (entity,) = [
            e
            for e in packages.entities
            if e.source_package_id == CALENDAR and e.source_entity_id == eid
        ]
        (event,) = [e for e in calendar.events if e.event_id == eid]
        yield event, entity, _event_timing(
            packages, play, event, entity, plan, extra, regular
        )


def _require_original_population(world, life):
    evidence = world.initial_turn_pro
    if (
        not evidence
        or evidence.history_branch_id != life.branch_id
        or (
            life.source_initial_world_fingerprint != world.fingerprint
            or world.lifecycle_policy != life.policy
            or life.policy.policy_id != "fax-opening-native.v1"
        )
    ):
        raise ValueError(
            "Need the original native FAX v87 population with dated simulation"
        )
    return evidence


def _professionals(world, life):
    evidence = _require_original_population(world, life)
    players = {p.player_id: p for p in life.players}
    decisions = preseason_decisions(
        PreseasonSource(world.run_id, world.branch_id, world.run_calendar, evidence.seed, life.sport_rng),
        players=world.players,
        model=evidence.model,
        bootstrap=evidence.sporting_bootstrap_policy,
    )
    pros = {}
    for d in decisions:
        p = players[d.player_id]
        record = PrestartTurnPro(
            schema_version=TURN_PRO,
            run_id=life.run_id,
            branch_id=life.branch_id,
            record_id="pro-" + d.player_id,
            effective=d.effective_week,
            provenance="Simulated FAX weekly v87, first positive decision from age 15",
            source_fingerprint=d.fingerprint,
            decision=d,
            generation_fingerprint=p.source_generation_fingerprint,
            lifecycle_policy=life.policy,
            model=evidence.model,
            seed=evidence.seed,
        )
        record.verify_at(life, p, d.effective_week)
        pros[p.player_id] = record
    if set(pros) != {
        p.player_id
        for p in life.players
        if isinstance(p, CalendarInitialProfessionalIdentity)
    }:
        raise ValueError("Opening roster differs from simulated v87 decisions")
    return pros


def _eligible_roster(life, pros, cutoff):
    eligible = [
        p
        for p in life.players
        if p.player_id in pros and pros[p.player_id].effective.ordinal <= cutoff.ordinal
    ]
    if not eligible or len({p.tie_break_token for p in eligible}) != len(eligible):
        raise ValueError(
            "Opening classification needs distinct Saved professional tokens"
        )
    return eligible


def _prior_ranks(previous, cutoff, policy):
    if previous is None:
        return {}
    if previous.effective != cutoff or previous.policy != policy:
        raise ValueError("Missing immediately preceding test publication")
    return {r.player_id: r.rank for r in previous.rows}


def initial_publication(life, pros, dates, previous=None):
    """No played results. Preserve prior positions for the next weekly tie-break. NR is the complement of the eligible roster."""
    cutoff = dates["default_ranking_completed_week"]
    policy = OfficialRankingPolicy(policy_id="fax-opening-zero-best15.v1", best_n=15)
    eligible = _eligible_roster(life, pros, cutoff)
    ranks = _prior_ranks(previous, cutoff, policy)
    label = dates["ranking_publication_week"].year_week
    ranked = sorted(
        eligible, key=lambda p: ranking_order_key(p, (), ranks, policy.best_n)
    )
    source = {
        "schema_version": "fax_official_zero_source.v1",
        "record_id": f"fax-official-source-{label}"
        if previous
        else "fax-official-source",
        "run_id": life.run_id,
        "branch_id": life.branch_id,
        "completed_through": cutoff.model_dump(mode="json"),
        "policy": policy.model_dump(mode="json"),
        "results": [],
        "previous": previous.fingerprint if previous else None,
        "roster": [
            {
                "player_id": p.player_id,
                "tie_break_token": p.tie_break_token,
                "turn_pro_fingerprint": pros[p.player_id].fingerprint,
            }
            for p in eligible
        ],
    }
    return source, OfficialPublication(
        schema_version=PUBLICATION,
        record_id=f"fax-official-yw{label}",
        run_id=life.run_id,
        branch_id=life.branch_id,
        provenance="Approved disposable FAX zero baseline, Official ordering, no results or Race points",
        source_fingerprint=canonical_hash(source),
        effective=dates["ranking_publication_week"],
        completed_through=cutoff,
        policy=policy,
        rows=tuple(
            Standing(player_id=p.player_id, rank=n, points=0)
            for n, p in enumerate(ranked, 1)
        ),
    )


def participation(life, player, notice, at, kind, source, publication_fingerprint):
    return PrestartParticipation(
        schema_version=PARTICIPATION,
        run_id=life.run_id,
        branch_id=life.branch_id,
        record_id=(
            f"{notice.event_id}-{kind}-{player.player_id}"
            if notice.event_id in EIGHT_MAIN["editions"] or notice.event_id in OPENING_MAIN
            else f"{kind}-{player.player_id}"
        ),
        event_id=notice.event_id,
        player_id=player.player_id,
        action=kind,
        effective=at,
        decision_slot_ordinal=1,
        provenance="Disposable FAX opening " + kind,
        source_fingerprint=canonical_hash(source),
        announcement_fingerprint=notice.fingerprint,
        known_publication_fingerprint=publication_fingerprint,
        policy_fingerprint=canonical_hash(life.policy.model_dump(mode="json")),
        generation_fingerprint=player.source_generation_fingerprint,
    )


def _active_at_play(player, event, calendar, policy):
    """Master §12. Use only the known birthday, event date and policy."""
    age = age_at_calendar_position(
        birth_year=player.birth_year,
        birth_year_week=player.birth_year_week,
        calendar_year=event.calendar_year,
        year_week=event.year_week,
        weeks_per_calendar_year=calendar.weeks_per_year,
    )
    return age < policy.automatic_retirement_age


def _available_profiles(world, pros, already, at, date):
    for player in world.players:
        pid = player.player_id
        if (
            pid in already
            or pid not in pros
            or pros[pid].effective.ordinal > at.ordinal
        ):
            continue
        age = age_at_calendar_position(
            birth_year=player.birth_year,
            birth_year_week=player.birth_year_week,
            calendar_year=date.calendar_year,
            year_week=date.year_week,
            weeks_per_calendar_year=at.calendar.weeks_per_year,
        )
        profile = SeasonEntryListService._adapt_player(player).model_copy(update={"age": age})
        yield player, profile


def _eligible_decisions(player, life, choices, events, at, target, check_retirement):
    # Keep the original draws from the Entry RNG for the rest of the
    # population. Filter before committing, including the pool for WCs.
    return [
        decision
        for event, decision in zip(events, choices, strict=True)
        if decision.target == target
        and (
            not check_retirement
            or _active_at_play(player, event, at.calendar, life.policy)
        )
    ]


def window_choices(
    world,
    life,
    pros,
    countries,
    events,
    engine,
    at,
    target,
    already,
    *,
    check_retirement,
):
    """One commitment at most. Break simultaneous choices by Entry score then event ID."""
    if check_retirement:
        events = sorted(events, key=lambda event: event.event_id)
    date = at.calendar_position if isinstance(at, RunWeekPosition) else at
    adapter = SeasonEntryListService
    templates = {e.event_id: adapter._template_from_event_snapshot(e) for e in events}
    generators = {
        e.event_id: engine.rng.branch(
            SeedScope.WEEK, date.calendar_year, date.year_week, e.event_id
        )
        for e in events
    }
    for player, profile in _available_profiles(world, pros, already, at, date):
        pid = player.player_id
        choices = [
            engine.decide_entry(
                player=profile,
                player_country=countries[profile.nationality],
                event=e,
                template=templates[e.event_id],
                event_rng=generators[e.event_id],
            )
            for e in events
        ]
        interested = _eligible_decisions(
            player, life, choices, events, at, target, check_retirement
        )
        if interested:
            decision = min(interested, key=lambda d: (-d.entry_score, d.event_id))
            source = {
                "week": at.model_dump(mode="json"),
                "decisions": [d.model_dump(mode="json") for d in choices],
                "selected": decision.event_id,
                "turn_pro": pros[pid].fingerprint,
            }
            yield player, decision, source


@dataclass(frozen=True)
class _OpeningSimulation:
    """One deterministic stream shared by consecutive historical windows."""

    world: object
    life: object
    pros: dict
    countries: dict
    notices: dict
    engine: EntryEngine
    check_retirement: bool

    def window(self, events, at, target, already, publication):
        publication_fingerprint = publication.fingerprint if publication else None
        for player, decision, source in window_choices(
            self.world, self.life, self.pros, self.countries, events, self.engine,
            at, target, already, check_retirement=self.check_retirement,
        ):
            yield participation(
                self.life, player, self.notices[decision.event_id], at,
                target.value.lower(), source, publication_fingerprint,
            )

    def crossing_main(self, packages):
        # Only the two concurrent W7 Editions were already open in YW36.
        # 011 was announced then, but its Main cannot be sampled before W1.
        openings = opening_main_dates(packages, self.life.week.calendar)
        for eid, (entity, _, timing, _) in openings.items():
            self.notices[eid] = _notice(self.world, self.life, entity, timing)
        at = entry_position(self.life.week.calendar, -1)
        if tuple(eid for eid, (_, _, timing, _) in openings.items()
                 if timing.main_open == at) != OPENING_MAIN[:2]:
            raise ValueError("Expected two simultaneous opening Main decisions in YW36")
        return list(self.window(
            [openings[eid][1] for eid in OPENING_MAIN[:2]], at, EntryTarget.MAIN,
            set(), None,
        ))


def regular_entry_sources(packages, clock):
    """Use only the original approved 005–079 sources, even on a later replay."""
    from beta_engine.domain.tournaments.models import SeasonCalendarEvent

    entities = {}
    events = []
    for entity in packages.entities:
        eid = entity.source_entity_id
        if entity.source_package_id != CALENDAR or eid not in REGULAR_IDS:
            continue
        original = unbound_edition(entity) if eid in EIGHT_MAIN["editions"] else entity
        if eid in entities or original.content_fingerprint != entity.source_baseline_fingerprint:
            raise ValueError("Duplicate or edited FAX Edition at the opening boundary")
        event = SeasonCalendarEvent.model_validate(original.payload)
        if eid != event.event_id:
            raise ValueError("Foreign FAX Edition identity")
        events.append(event)
        entities[eid] = (entity, event)
    return entities, plan_regular_entries(events, clock)


def opening_main_dates(packages, clock):
    entities, plans = regular_entry_sources(packages, clock)
    result = {}
    for plan in plans:
        if plan.event_id not in OPENING_MAIN:
            continue
        timing = OpeningMainTiming(
            announcement=plan.announcement, main_open=plan.main_open, draw=plan.draw
        )
        dates = timing.resolve(plan.play)
        if (
            dates["ranking_publication_week"] != plan.ranking_publication_week
            or dates["qualification_close"] != plan.qualification
        ):
            raise ValueError("Opening Main differs from the reviewed Calendar")
        result[plan.event_id] = (*entities[plan.event_id], timing, plan.play)
    return result


def confirmed_opening_mains(packages, clock):
    if following_plan(packages) != ELEVEN_NOTICE or not opening_plan_for(packages, CALENDAR):
        raise ValueError("Requires the reviewed opening notices and approved FAX Calendar")
    notices = tuple(historical_records(packages, ANNOUNCEMENT, PublicAnnouncement))
    result = {}
    for eid, (entity, _, timing, play) in opening_main_dates(packages, clock).items():
        matches = [r for r in notices if r.event_id == eid]
        if len(matches) != 1:
            raise ValueError("Expected one archived opening notice per Edition")
        binding = AnnouncedOpeningMain(announcement=matches[0], timing=timing)
        result[eid] = binding.verify(
            run_id=packages.run_id, branch_id=packages.branch_id, event_id=eid,
            version=edition_version(entity), play=play,
        ), play
    return result


def _uses_archived_main(packages, entity):
    if entity.source_package_id != CALENDAR or entity.source_entity_id not in OPENING_MAIN:
        return False
    return following_plan(packages) == ELEVEN_NOTICE


def archived_main_binding(packages, entity, play, lifecycle):
    """Only v5 can validate an original Main with a future publication."""
    eid = entity.source_entity_id
    if not _uses_archived_main(packages, entity):
        return None
    if lifecycle.policy.policy_id != "fax-opening-native.v1" or not lifecycle.policy.requires_turn_pro:
        raise ValueError("Archived opening Main requires the reviewed FAX lifecycle")
    binding, expected = confirmed_opening_mains(packages, play.calendar)[eid]
    if play != expected or eid == OPENING_MAIN[2]:
        raise ValueError("No historical Main for this opening Edition")
    return binding


def _notice(world, life, entity, timing):
    version = edition_version(entity)
    schedule = canonical_hash(timing.model_dump(mode="json"))
    eid = entity.source_entity_id
    source = {
        "command": world.adopted_by_command_id,
        "publication": "fax-simulated-public-notice.v1",
        "event": eid,
        "edition_version": version,
        "schedule": schedule,
    }
    return PublicAnnouncement(
        schema_version=ANNOUNCEMENT,
        record_id="notice-" + eid,
        run_id=life.run_id,
        branch_id=life.branch_id,
        effective=timing.announcement,
        provenance="Public FAX opening bulletin on the simulated calendar",
        source_fingerprint=canonical_hash(source),
        event_id=eid,
        edition_version=version,
        timing_fingerprint=schedule,
    )


def _opening_groups(world, life, packages, following):
    notices = {}
    groups = {}
    timings = []
    for event, entity, timing in opening_events(
        packages, life.week, following=following
    ):
        play = entry_position(life.week.calendar, event.start_season_week - 1)
        dates = resolve_entry_timing(timing, play)
        _, events = groups.setdefault(timing.main_open.ordinal, (dates, []))
        eid = event.event_id
        timings.append((eid, timing))
        notices[eid] = _notice(world, life, entity, timing)
        # On replay the Saved event also carries the binding. Entry AI must
        # only see the approved unbound event even when recomputing YW30.
        original = unbound_edition(entity)
        if original.content_fingerprint != entity.source_baseline_fingerprint:
            raise ValueError("Edited opening Edition")
        events.append(
            event.model_copy(
                update={
                    "event_level_overrides": original.payload["event_level_overrides"]
                }
            )
        )
    return groups, notices, tuple(timings)


def _prestart_windows(groups, plan):
    windows = sorted(
        {
            dates[k].ordinal
            for dates, _ in groups.values()
            for k in ("main_open", "ranking_publication_week", "qualification_open")
        }
    )
    for ordinal in windows:
        if ordinal >= 0:
            # There is no live Run in this generator. No action, RNG draw or
            # publication at W1 may be manufactured during this command.
            if plan not in (EIGHT_MAIN, ELEVEN_NOTICE) or ordinal != 0:
                raise ValueError("Opening history reached a live operation")
            continue
        yield ordinal


def _window_parameters(key, ordinal, dates, decisions, publications):
    if key == ordinal:
        return dates["main_open"], EntryTarget.MAIN, set(), None
    if dates["qualification_open"].ordinal == ordinal:
        already = {a.player_id for a in decisions[key]}
        return dates["qualification_open"], EntryTarget.QUALIFICATION, already, publications[key]
    return None


class _OpeningWindows:
    """Track one sequence of publications and independent play-week decisions."""

    def __init__(self, simulation):
        self.simulation = simulation
        self.previous = None
        self.sources = []
        self.publications = {}
        self.decisions = {}

    def publish(self, ordinal, groups):
        for key, (dates, _) in groups.items():
            if dates["ranking_publication_week"].ordinal != ordinal:
                continue
            source, self.previous = initial_publication(
                self.simulation.life, self.simulation.pros, dates, self.previous
            )
            self.sources.append(source)
            self.publications[key] = self.previous

    def decide(self, ordinal, groups):
        for key, (dates, events) in groups.items():
            params = _window_parameters(
                key, ordinal, dates, self.decisions, self.publications
            )
            if params is not None:
                rows = self.decisions.setdefault(key, [])
                rows.extend(self.simulation.window(events, *params))


def _resolve_windows(simulation, groups, plan):
    # Publish every due ranking before the first choice at that position.
    # Preserve group order because the windows share a deterministic RNG.
    windows = _OpeningWindows(simulation)
    for ordinal in _prestart_windows(groups, plan):
        windows.publish(ordinal, groups)
        windows.decide(ordinal, groups)
    return windows.sources, windows.publications, windows.decisions


def _recorded_actions(pros, notices, publications, decisions, crossing_main):
    actions = [item for group in decisions.values() for item in group] + crossing_main
    records = [*pros.values(), *notices.values()]
    for key, group in decisions.items():
        records.extend(a for a in group if a.action == "main")
        records.append(publications[key])
        records.extend(a for a in group if a.action == "qualification")
    records.extend(crossing_main)
    return actions, records


def _entry_provenance(world, tuning, following, plan):
    provenance = {
        "population": world.fingerprint,
        "tuning": tuning.model_dump(mode="json"),
        "seed": world.bootstrap_seed,
        "schedule": "Main at YW30, qualification at YW32, best Entry score then event ID",
    }
    if following:
        provenance["following"] = plan
        provenance["schedule"] = (
            "At each Main and Q opening, best Entry score then event ID per play week"
        )
    return provenance


def _event_publications(groups, publications):
    return {
        event.event_id: publications[key]
        for key, (_, events) in groups.items()
        for event in events
    }


@dataclass(frozen=True, slots=True)
class PreparedOpeningHistory:
    """Derived planning only; installation still owns Save and authorization."""

    document: CanonicalPackageDocument
    publications: dict[str, OfficialPublication]
    counts: Counter[tuple[str, str]]
    timings: tuple[tuple[str, PrestartEntryTiming], ...]

    @property
    def primary_publication(self) -> OfficialPublication:
        return next(iter(self.publications.values()))


def check_opening_history(following, counts, publications):
    if following == ELEVEN_NOTICE and any(not counts[(eid, "main")] for eid in OPENING_MAIN[:2]):
        raise ValueError("Missing simultaneous YW36 Main submissions")
    publication = next(iter(publications.values()))
    for eid in publications:
        # The first live edition has no prestart qualification window.
        windows = ("main",) if eid == FIRST_LIVE else ("main", "qualification")
        if any(not counts[(eid, kind)] for kind in windows):
            raise ValueError("Missing opening applications for one of the reviewed windows")
    return publication


def _calculate_history(world, life, packages, tuning, *, following=None):
    # Existing disposable Saves must replay the exact selection they used.
    plan = reviewed_plan(following) if following else None
    pros = _professionals(world, life)
    groups, notices, timings = _opening_groups(world, life, packages, following)
    countries = {
        c.code: c
        for c in WorldPackageRunAdapter.project_countries(
            packages, package_id=world.world_package_id
        ).countries
    }
    engine = EntryEngine(rng=DeterministicRng(world.bootstrap_seed), tuning=tuning)
    simulation = _OpeningSimulation(
        world, life, pros, countries, notices, engine,
        bool(plan and "entry_availability" in plan),
    )
    sources, publications, decisions = _resolve_windows(simulation, groups, plan)
    crossing_main = simulation.crossing_main(packages) if plan == ELEVEN_NOTICE else []
    actions, records = _recorded_actions(pros, notices, publications, decisions, crossing_main)
    provenance = _entry_provenance(world, tuning, following, plan)
    return PreparedOpeningHistory(
        document(
            HISTORY,
            [*sources, *(r.model_dump(mode="json") for r in records)],
            provenance,
        ),
        _event_publications(groups, publications),
        Counter((a.event_id, a.action) for a in actions),
        timings,
    )


def generate_history(world, life, packages, tuning, *, following=None):
    """Legacy replay contract: derive the same exact document, counts and publications."""
    result = _calculate_history(world, life, packages, tuning, following=following)
    return result.document, result.publications, result.counts


def prepare_opening_history(world, life, packages, tuning, *, following=None):
    """Prepare one reviewed History and exact timings before any persistence."""
    result = _calculate_history(world, life, packages, tuning, following=following)
    check_opening_history(following, result.counts, result.publications)
    return result
