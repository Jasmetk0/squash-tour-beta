"""Bind the reviewed Saved package pair to an unplayed W1 native population."""

import json

from sqlalchemy import text

from beta_engine.application.fax_opening_draw import (
    DRAWS,
    HistoricalCut,
    build_draws,
    draw_from_field,
    require_document,
)
from beta_engine.application.fax_opening_history import (
    CALENDAR,
    EIGHT_MAIN,
    ELEVEN_NOTICE,
    FIRST_LIVE,
    HISTORY,
    following_plan,
    opening_events,
    reviewed_plan,
)
from beta_engine.application.fax_opening_play import (
    _initial_race,
    opening_ranking,
    opening_schedule,
)
from beta_engine.application.pre_alpha_fax_reference_opening import opening_plan_for
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.players.fax_sporting_root import FaxSportingRoot
from beta_engine.domain.players.sporting import PlayerSportingBootstrapPolicy
from beta_engine.domain.players.sporting_bootstrap import derive_bootstrap_record
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarTourPolicy,
    CalendarTourState,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryField
from beta_engine.domain.tournaments.fax_reference_player_draw import (
    FaxReferencePlayerDraw,
)
from beta_engine.domain.tournaments.prestart_entry import confirmed_binding
from beta_engine.domain.tournaments.wild_card_authority import (
    TournamentWildCardAuthority,
)
from beta_engine.infrastructure.db.player_health_state import load_saved_health
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state


def _publications_by_week(publications):
    by_week = {}
    for publication in publications:
        first = by_week.setdefault(publication.effective.ordinal, publication)
        if first != publication or first.fingerprint != publication.fingerprint:
            raise ValueError("Conflicting Official publications in the same week")
    return by_week


def _latest_publication(publications):
    by_week = _publications_by_week(publications)
    weeks = sorted(by_week)
    previous = by_week[weeks[0]]
    for week in weeks[1:]:
        current = by_week[week]
        if (
            week != previous.effective.ordinal + 1
            or current.completed_through != previous.effective
        ):
            raise ValueError("Missing weekly test publication")
        previous = current
    return previous


def _owns_opening_population(world, life):
    return (
        world.lifecycle_policy.policy_id == "fax-opening-native.v1"
        and bool(getattr(world, "initial_turn_pro", None))
        and world.initial_turn_pro.history_branch_id == life.branch_id
    )


def _same_opening_snapshot(world, life, health):
    return (
        world.fingerprint == life.source_initial_world_fingerprint
        and health.source_initial_world_fingerprint == world.fingerprint
        and health.week == life.week
    )


def _opening_packages(packages):
    return bool(packages) and len(packages.package_versions) == 4


def _require_opening_sources(world, packages, life, health):
    error = "Opening requires the reviewed unplayed native copy and fresh Saved health"
    if not _opening_packages(packages) or not health:
        raise ValueError(error)
    if not _owns_opening_population(world, life):
        raise ValueError(error)
    if not _same_opening_snapshot(world, life, health):
        raise ValueError(error)


def _following_publications(packages, week, following):
    for event, entity, _ in opening_events(packages, week, following=following):
        if event.start_season_week > 1:
            play = entry_position(week.calendar, event.start_season_week - 1)
            yield confirmed_binding(packages, entity, play).publication


def _root_publication(packages, life):
    publications = [
        confirmed_binding(packages, e, life.week).publication
        for _, e, _ in opening_events(packages, life.week)
    ]
    if len(publications) != 2 or publications[0] != publications[1]:
        raise ValueError("Both opening Draws require the same YW31")
    following = following_plan(packages)
    if following:
        publications.extend(_following_publications(packages, life.week, following))
    return _latest_publication(publications)


def initial_root(head, world, packages, life, health):
    _require_opening_sources(world, packages, life, health)
    publication = _root_publication(packages, life)
    bootstrap = PlayerSportingBootstrapPolicy.model_validate(
        world.initial_turn_pro.sporting_bootstrap_policy
    )
    cp = FaxSportingRoot(
        run_id=life.run_id,
        branch_id=life.branch_id,
        week=life.week,
        source_saved_head=head,
        source_initial_world_fingerprint=world.fingerprint,
        source_health_fingerprint=health.fingerprint,
        package_fingerprint=packages.fingerprint,
        publication_fingerprint=publication.fingerprint,
        bootstrap_policy=bootstrap,
        players=tuple(derive_bootstrap_record(p, bootstrap) for p in world.players),
    )
    ranking = opening_ranking(life, publication)
    tour = CalendarTourState(
        run_id=life.run_id,
        branch_id=life.branch_id,
        week=life.week,
        checkpoint_fingerprint=cp.fingerprint,
        lifecycle_fingerprint=life.fingerprint,
        policies=(
            CalendarTourPolicy(effective_week=life.week, ranking=publication.policy),
        ),
        rankings=(ranking,),
        opening_finals_race=_initial_race(life, ranking),
    )
    return cp, tour


_ROOT_MISMATCH = "Native FAX root differs from its Saved W1 sources"


def _opening_record(rows):
    if not rows or len(rows) != 1:
        raise ValueError(_ROOT_MISMATCH)
    return rows[0]


def verify_root(state, cp, world, payload):
    if not world or payload["content"].get("calendar_standalone_match") is not None:
        raise ValueError(_ROOT_MISMATCH)
    scope = {"run_id": cp.run_id, "branch_id": cp.branch_id}
    life = _opening_record(load_saved_lifecycle(payload, **scope))
    health = _opening_record(load_saved_health(payload, **scope))
    packages = load_saved_run_package_state(payload, **scope)
    if (cp, state) != initial_root(cp.source_saved_head, world, packages, life, health):
        raise ValueError(_ROOT_MISMATCH)
    require_document(packages, build_draws(payload, packages, world, life))


def _original_draw(packages, event_id):
    """The unique untouched Draw entity is the authority for the initial pair."""
    (row,) = [
        e.payload
        for e in packages.entities
        if e.source_package_id == DRAWS
        and e.source_entity_id == "draw-" + event_id
        and e.provenance == "package"
        and e.content_fingerprint == e.source_baseline_fingerprint
    ]
    return row


def saved_opening_draw(packages, calendar, event, *, tour=None):
    plan = opening_plan_for(packages, CALENDAR)
    following = following_plan(packages)
    if following and event.event_id in following["editions"]:
        return _following_draw(
            packages, calendar, event, tour, following["editions"][event.event_id]
        )
    if not plan or event.event_id not in plan["edition_ids"]:
        raise ValueError("Edition is outside the approved opening pair")
    row = _original_draw(packages, event.event_id)
    return FaxReferencePlayerDraw.model_validate_json(
        json.dumps(
            {
                "run_package_state_fingerprint": packages.fingerprint,
                "calendar_projection_fingerprint": calendar.fingerprint,
                "source_event": event.model_dump(mode="json"),
                "draw_input": row["draw_input"],
                "draw": row["draw"],
            }
        )
    )


def _following_fields(packages, eid):
    return [
        e.payload
        for e in packages.entities
        if e.source_package_id == DRAWS
        and e.entity_kind == "fax_following_field.v1"
        and e.source_entity_id == "field-" + eid
        and e.provenance == "package"
        and e.content_fingerprint == e.source_baseline_fingerprint
    ]


def _frozen_draw(fields, eid, binding, week, tour):
    if len(fields) != 1:
        raise ValueError(f"{eid} requires one intact Saved field")
    (row,) = fields
    if (
        binding.timing.draw != week
        or row["draw_week"] != tour["week"]
        or row["event_id"] != eid
    ):
        raise ValueError("Following field differs from its Saved Draw week")
    field = TournamentEntryField.model_validate_json(json.dumps(row["field"]))
    wc = TournamentWildCardAuthority.model_validate_json(json.dumps(row["wild_cards"]))
    return draw_from_field(HistoricalCut(binding), field, wc, row["seed"])


def _require_draw_start(tour, schedule):
    if not tour or (
        tour["week"]["season_index"],
        tour["week"]["week"],
        tour["slot_cursor"],
    ) != (0, schedule["draw"], 0):
        raise ValueError("Following FAX Draw requires the start of its approved week")


def _following_source(packages, eid, fields, binding, week, tour):
    if eid != FIRST_LIVE or following_plan(packages) not in (EIGHT_MAIN, ELEVEN_NOTICE):
        return _frozen_draw(fields, eid, binding, week, tour)

    from beta_engine.application.fax_live_entry_draw import live_draw_at_cutoff

    if fields or not tour.get("receipts"):
        raise ValueError("Live Entry needs its unique W1 source, never a package field")
    return live_draw_at_cutoff(
        tour["receipts"][0], binding=binding, week=week, slot_cursor=tour["slot_cursor"]
    )


def _following_draw(packages, calendar, event, tour, schedule):
    """Build only in the approved Draw week from the immutable opening field."""
    _require_draw_start(tour, schedule)
    eid = event.event_id
    (entity,) = [
        e
        for e in packages.entities
        if e.source_package_id == CALENDAR and e.source_entity_id == eid
    ]
    fields = _following_fields(packages, eid)
    from beta_engine.domain.calendar.run_week_position import RunWeekPosition

    week = RunWeekPosition.model_validate_json(json.dumps(tour["week"]))
    play = entry_position(week.calendar, schedule["play"] - 1)
    binding = confirmed_binding(packages, entity, play)
    inputs, draw = _following_source(packages, eid, fields, binding, week, tour)
    return FaxReferencePlayerDraw(
        run_package_state_fingerprint=packages.fingerprint,
        calendar_projection_fingerprint=calendar.fingerprint,
        source_event=event,
        draw_input=inputs,
        draw=draw,
    )


def _require_clean_head(revision, head, existing):
    if revision.saved_head_revision_id != head or revision.working_draft.status != "clean":
        raise ValueError("Native opening requires the exact unplayed clean Saved head")
    if any(value is not None for value in existing):
        raise ValueError("Native opening requires the exact unplayed clean Saved head")


def _saved_pair(payload, scope):
    packages = load_saved_run_package_state(payload, **scope)
    lives = load_saved_lifecycle(payload, **scope)
    error = "Save the reviewed pair of opening Draws first"
    if not _opening_packages(packages):
        raise ValueError(error)
    if not lives or len(lives) != 1:
        raise ValueError(error)
    return packages, lives[0]


def stage_native_root(repository, scope, head):
    from beta_engine.application.calendar_tour_service import CalendarTourService
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import (
        put_checkpoint,
    )
    from beta_engine.infrastructure.db.calendar_tour import put_tour

    service = CalendarTourService(repository)
    with repository._session_factory.begin() as session:
        session.execute(text("BEGIN IMMEDIATE"))
        ctx, current, signed = service._context(session, **scope)
        _, revision, world, health, cp, saved, evidence = ctx
        _require_clean_head(revision, head, (cp, saved, current, signed, evidence))
        packages, life = _saved_pair(revision.saved_revision.payload, scope)
        cp, tour = initial_root(head, world, packages, life, health)
        put_checkpoint(session, cp)
        put_tour(session, tour)
        service._context(session, **scope)
        return {
            "manual_save_required": True,
            "tour_fingerprint": tour.fingerprint,
            "draft_version": revision.working_draft.draft_version,
        }


_ROOT_REQUIRED = "Save the native W1 population before adopting the opening pair"


def _require_saved_population(content, following):
    checkpoint = content.get("calendar_player_sporting_checkpoint", {}).get("state", {})
    root = checkpoint.get("competition_root", checkpoint)
    if root.get("schema_version") != "fax_sporting_root.v1":
        raise ValueError(_ROOT_REQUIRED)
    if not following and checkpoint.get("events"):
        raise ValueError(_ROOT_REQUIRED)


def _review_saved_root(payload, plan, following):
    content = payload["content"]
    if not plan:
        raise ValueError(_ROOT_REQUIRED)
    _require_saved_population(content, following)
    tour = content.get("calendar_tour_authority", {}).get("state", {})
    if not tour or tour["slot_cursor"] or tour["week"]["season_index"]:
        raise ValueError(_ROOT_REQUIRED)
    return tour


def _following_draw_ids(following, week):
    return [eid for eid, row in following["editions"].items() if row["draw"] == week]


def _due_draws(plan, following, tour):
    week = tour["week"]["week"]
    if following == ELEVEN_NOTICE and (week == 2 or not tour.get("receipts")):
        raise ValueError(f"Resolve and Save the complete W{week} Entry slot before Draws")
    ids = list(plan["edition_ids"]) if week == 1 else []
    if following:
        ids.extend(_following_draw_ids(following, week))
    return ids


def _adoption_source(repository, revision, season, eid):
    from beta_engine.application.saved_fax_knockout_feeders import (
        SavedFaxKnockoutFeederService,
    )

    frozen = SavedFaxKnockoutFeederService(repository).prepare(
        run_id=revision.run_id,
        branch_id=revision.branch_id,
        season=season,
        event_id=eid,
        expected_saved_revision_id=revision.revision_id,
    )
    return {
        "season": season,
        "event_id": eid,
        "source_plan_fingerprint": frozen.fingerprint,
        "schedule": opening_schedule(frozen.source).model_dump(mode="json"),
    }


def _pending_adoptions(plan, following, tour):
    adopted = {row["edition"]["edition_id"] for row in tour["editions"]}
    return [eid for eid in _due_draws(plan, following, tour) if eid not in adopted]


def adoption_inputs(repository, *, run_id, branch_id, expected_revision_id):
    """Derive exact source fingerprints for the regular adopt-saved-draw command."""
    rev = repository.get_branch_revision_state(branch_id=branch_id).saved_revision
    if (rev.run_id, rev.branch_id, rev.revision_id) != (
        run_id,
        branch_id,
        expected_revision_id,
    ):
        raise ValueError("Stale or foreign opening revision")
    payload = rev.payload
    packages = load_saved_run_package_state(payload, run_id=run_id, branch_id=branch_id)
    plan = opening_plan_for(packages, CALENDAR) if packages else None
    following = following_plan(packages) if plan else None
    tour = _review_saved_root(payload, plan, following)
    return [
        _adoption_source(repository, rev, plan["season"], eid)
        for eid in _pending_adoptions(plan, following, tour)
    ]


def pending_live_entry(state, payload):
    """Do not advance past the last supported simultaneous opening position."""
    reason = _live_entry_blocker(state, payload)
    return () if reason is None else (reason,)


def _first_qualification_complete(state):
    receipts = getattr(state, "receipts", ())
    if not receipts:
        return False
    first = receipts[0]
    entry = first.result.get("entry", {})
    return (
        first.request["command"]["action"] == "resolve-live-entry"
        and first.result.get("action") == "resolve-live-entry"
        and entry.get("schema_version") == "fax_live_qualification.v1"
        and entry.get("event_id") == FIRST_LIVE
    )


def _reviewed_following(calendar):
    for version in calendar["package_versions"]:
        if version["package_id"] == HISTORY and "following" in version["provenance"]:
            yield reviewed_plan(version["provenance"]["following"])


def _live_entry_blocker(state, payload) -> str | None:
    from beta_engine.domain.tournaments.opening_main import opening_publication, second_week_receipt

    if state.week.season_index == 0 and state.week.week == 2 and opening_publication(state):
        return "opening_entry_required:W2" if second_week_receipt(state) is None else None
    if state.week.season_index != 0 or state.week.week != 1:
        return None
    calendar = payload["content"]["run_package_state"]["state"]
    return _first_week_blocker(state, calendar)


def _first_week_blocker(state, calendar):
    from beta_engine.domain.tournaments.opening_main import opening_publication

    plans = _reviewed_following(calendar)
    plan = next((p for p in plans if p in (ELEVEN_NOTICE, EIGHT_MAIN)), None)
    if plan == ELEVEN_NOTICE and not opening_publication(state):
        return "opening_entry_required:W1"
    if plan == EIGHT_MAIN and not _first_qualification_complete(state):
        return "live_qualification_required:" + FIRST_LIVE
    return None


def _starts_this_week(entity, week):
    return (
        entity["source_package_id"] == CALENDAR
        and entity["entity_kind"] == "calendar.event.v1"
        and entity["payload"]["start_season_week"] == week
        and entity["payload"]["tour_level"] == "WORLD_TOUR"
    )


def missing_opening_editions(state, payload):
    """Do not silently skip a mandatory Edition missing from the Tour."""
    if state.week.season_index != 0:
        return []
    calendar = payload["content"]["run_package_state"]["state"]
    week = state.week.week
    due = {e["source_entity_id"] for e in calendar["entities"] if _starts_this_week(e, week)}
    for following in _reviewed_following(calendar):
        due.update(_following_draw_ids(following, week))
    adopted = {a.edition.edition_id for a in state.editions if a.canonical_binding is not None}
    return sorted(due - adopted)
