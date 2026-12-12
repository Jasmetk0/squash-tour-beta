"""Simulate the two reviewed FAX opening windows from the native population."""

from collections import Counter

from beta_engine.application.calendar_package_run_adapter import (
    CalendarPackageRunAdapter,
)
from beta_engine.application.fax_preseason import preseason_decisions
from beta_engine.application.pre_alpha_fax_reference_opening import opening_plan_for
from beta_engine.application.prestart_entry_timing import planned_opening
from beta_engine.application.season_entry_list_service import SeasonEntryListService
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.core import DeterministicRng, SeedScope
from beta_engine.domain.calendar.season_weeks import age_at_calendar_position
from beta_engine.domain.entries import EntryEngine, EntryTarget
from beta_engine.domain.players.calendar_lifecycle import (
    CalendarInitialProfessionalIdentity,
)
from beta_engine.domain.players.prestart_turn_pro import TURN_PRO, PrestartTurnPro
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
from beta_engine.domain.tournaments.edition_entry_timing import resolve_entry_timing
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


def opening_events(packages, play):
    plan = opening_plan_for(packages, CALENDAR)
    if not plan or play.ordinal != 0:
        raise ValueError("Missing reviewed FAX opening")
    calendar = CalendarPackageRunAdapter.project_calendar(
        packages, package_id=CALENDAR
    ).calendar
    for eid in plan["edition_ids"]:
        (entity,) = [
            e
            for e in packages.entities
            if e.source_package_id == CALENDAR and e.source_entity_id == eid
        ]
        (event,) = [e for e in calendar.events if e.event_id == eid]
        yield event, entity, planned_opening(packages, entity, play)


def _professionals(world, life):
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
    players = {p.player_id: p for p in life.players}
    decisions = preseason_decisions(
        run_id=world.run_id,
        branch_id=world.branch_id,
        players=world.players,
        calendar=world.run_calendar,
        model=evidence.model,
        seed=evidence.seed,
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


def initial_publication(life, pros, dates):
    """No played results or previous rank. NR is the complement of the eligible roster."""
    cutoff = dates["default_ranking_completed_week"]
    policy = OfficialRankingPolicy(policy_id="fax-opening-zero-best15.v1", best_n=15)
    eligible = [
        p
        for p in life.players
        if p.player_id in pros and pros[p.player_id].effective.ordinal <= cutoff.ordinal
    ]
    if not eligible or len({p.tie_break_token for p in eligible}) != len(eligible):
        raise ValueError(
            "Opening classification needs distinct Saved professional tokens"
        )
    ranked = sorted(eligible, key=lambda p: ranking_order_key(p, (), {}, policy.best_n))
    source = {
        "schema_version": "fax_official_zero_source.v1",
        "record_id": "fax-official-source",
        "run_id": life.run_id,
        "branch_id": life.branch_id,
        "completed_through": cutoff.model_dump(mode="json"),
        "policy": policy.model_dump(mode="json"),
        "results": [],
        "previous": None,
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
        record_id="fax-official-yw31",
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


def participation(life, player, notice, at, kind, source, publication):
    return PrestartParticipation(
        schema_version=PARTICIPATION,
        run_id=life.run_id,
        branch_id=life.branch_id,
        record_id=f"{kind}-{player.player_id}",
        event_id=notice.event_id,
        player_id=player.player_id,
        action=kind,
        effective=at,
        decision_slot_ordinal=1,
        provenance="Disposable FAX opening " + kind,
        source_fingerprint=canonical_hash(source),
        announcement_fingerprint=notice.fingerprint,
        known_publication_fingerprint=publication.fingerprint if publication else None,
        policy_fingerprint=canonical_hash(life.policy.model_dump(mode="json")),
        generation_fingerprint=player.source_generation_fingerprint,
    )


def _window(
    world,
    life,
    pros,
    countries,
    events,
    notices,
    engine,
    at,
    target,
    already,
    publication,
):
    """One commitment at most. Break simultaneous choices by Entry score then event ID."""
    adapter = SeasonEntryListService
    templates = {e.event_id: adapter._template_from_event_snapshot(e) for e in events}
    generators = {
        e.event_id: engine.rng.branch(
            SeedScope.WEEK, at.calendar_year, at.year_week, e.event_id
        )
        for e in events
    }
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
            calendar_year=at.calendar_year,
            year_week=at.year_week,
            weeks_per_calendar_year=at.calendar.weeks_per_year,
        )
        profile = adapter._adapt_player(player).model_copy(update={"age": age})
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
        interested = [d for d in choices if d.target == target]
        if interested:
            decision = min(interested, key=lambda d: (-d.entry_score, d.event_id))
            source = {
                "week": at.model_dump(mode="json"),
                "decisions": [d.model_dump(mode="json") for d in choices],
                "selected": decision.event_id,
                "turn_pro": pros[pid].fingerprint,
            }
            yield participation(
                life,
                player,
                notices[decision.event_id],
                at,
                target.value.lower(),
                source,
                publication,
            )


def generate_history(world, life, packages, tuning):
    pros = _professionals(world, life)
    notices = {}
    events = []
    for event, entity, timing in opening_events(packages, life.week):
        version = edition_version(entity)
        schedule = canonical_hash(timing.model_dump(mode="json"))
        eid = event.event_id
        source = {
            "command": world.adopted_by_command_id,
            "publication": "fax-simulated-public-notice.v1",
            "event": eid,
            "edition_version": version,
            "schedule": schedule,
        }
        notices[eid] = PublicAnnouncement(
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
    dates = resolve_entry_timing(timing, life.week)
    countries = {
        c.code: c
        for c in WorldPackageRunAdapter.project_countries(
            packages, package_id=world.world_package_id
        ).countries
    }
    engine = EntryEngine(rng=DeterministicRng(world.bootstrap_seed), tuning=tuning)
    # No publication object even exists when the first decisions are taken.
    main = list(
        _window(
            world,
            life,
            pros,
            countries,
            events,
            notices,
            engine,
            dates["main_open"],
            EntryTarget.MAIN,
            set(),
            None,
        )
    )
    source, publication = initial_publication(life, pros, dates)
    late = list(
        _window(
            world,
            life,
            pros,
            countries,
            events,
            notices,
            engine,
            dates["qualification_open"],
            EntryTarget.QUALIFICATION,
            {a.player_id for a in main},
            publication,
        )
    )
    records = [
        r.model_dump(mode="json")
        for r in (*pros.values(), *notices.values(), *main, publication, *late)
    ]
    return (
        document(
            HISTORY,
            [source, *records],
            {
                "population": world.fingerprint,
                "tuning": tuning.model_dump(mode="json"),
                "seed": world.bootstrap_seed,
                "schedule": "Main at YW30, qualification at YW32, best Entry score then event ID",
            },
        ),
        timing,
        publication,
        Counter((a.event_id, a.action) for a in main + late),
    )
