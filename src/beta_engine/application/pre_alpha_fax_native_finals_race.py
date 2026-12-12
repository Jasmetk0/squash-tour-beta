"""Read the provisional FAX Race from the authenticated native Tour, without freezing a field."""

import json

from sqlalchemy import text

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_KEY, FaxReferenceFinalsPlan
from beta_engine.domain.finals import (
    WorldTourFinalsRaceInput,
    WorldTourFinalsRacePlayer,
    WorldTourFinalsRaceResult,
    calculate_world_tour_finals_race,
    select_world_tour_finals_participants,
)
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import professional_ranking_players
from beta_engine.domain.tournaments.point_award_authority import TournamentPlayerPointAwardAuthority
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state


def _one(values, label):
    values = tuple(values)
    if len(values) != 1:
        raise ValueError(f"Expected one Saved {label}")
    return values[0]


def _eligible_awards(tour, calendar, plan, week):
    # The reviewed copy requires every scheduled Edition. Missing evidence for
    # an already due eligible Edition must never silently reduce the Race.
    due = {
        e.event_id: e for e in calendar.calendar.events
        if e.season == plan.season and e.event_id != plan.finals_event_id
        and e.tour_level == "WORLD_TOUR" and e.ranking_status == "ranked"
        and e.category in plan.eligible_categories and e.end_season_week < week
    }
    played = {}
    for receipt in tour.receipts:
        for eid, result in receipt.result.get("completed_editions", {}).items():
            if eid in due:
                if eid in played:
                    raise ValueError("Duplicate FAX Race completion")
                played[eid] = result

    # Read the full signed awards, including points outside Official Best N.
    # A qualifier's award already includes the additive Qualification component.
    results = []
    for eid, event in sorted(due.items()):
        authority = _one((a for a in tour.editions if a.edition.edition_id == eid), f"Edition {eid}")
        binding = authority.canonical_binding
        result = played.get(eid)
        if (
            not authority.result_confirmed or not authority.tournament_fingerprint
            or not result or result.get("fingerprint") != authority.tournament_fingerprint
            or binding is None or binding.source_event != event
            or not authority.edition.ranked or authority.edition.week.season_index != 0
            or authority.edition.week.week != event.end_season_week
        ):
            raise ValueError(f"Missing or inconsistent confirmed FAX Race evidence for {eid}")
        draw = binding.draw_input
        entrants = {*draw.direct_main_player_ids, *draw.wild_card_player_ids, *draw.qualification_player_ids}
        awards = tuple(
            TournamentPlayerPointAwardAuthority.model_validate_json(json.dumps(a))
            for a in result.get("prepared_awards", ())
        )
        if not entrants or len(awards) != len(entrants) or {a.player_id for a in awards} != entrants:
            raise ValueError(f"FAX Race awards differ from the Saved Draw for {eid}")
        for award in awards:
            if award.race_points_awarded != award.ranking_points_awarded:
                raise ValueError("FAX Race points differ from the actual ranking award")
            results.append(WorldTourFinalsRaceResult(
                run_id=tour.run_id, branch_id=tour.branch_id, edition_id=eid, event_id=eid,
                player_id=award.player_id, completed_week=RankingWeek(season_index=0, week=event.end_season_week),
                race_points=award.race_points_awarded, source_award_fingerprint=award.award_fingerprint,
            ))
    return tuple(results)


def project_native_fax_race(*, tour, calendar, plan, lifecycles, week):
    """Pure projection of an already authenticated Saved copy at a published week."""
    scope = tour.run_id, tour.branch_id
    if (calendar.run_id, calendar.branch_id) != scope or calendar.season != plan.season:
        raise ValueError("Foreign FAX Race Calendar")
    plan.validate_calendar(calendar.calendar.events)
    if type(week) is not int or not 1 <= week <= plan.cutoff_week:
        raise ValueError("Requested week lies outside the FAX Race window")
    if tour.week.season_index == 0 and week > tour.week.week:
        raise ValueError("FAX Race cannot use a future Official publication")
    official = _one(
        (r for r in tour.rankings if (r.week.season_index, r.week.week) == (0, week)),
        "Official publication",
    )
    if (official.run_id, official.branch_id) != scope:
        raise ValueError("Foreign FAX Race publication")
    if week == 1:
        opening = getattr(tour, "opening_finals_race", None)
        if (
            opening is None or (opening.run_id, opening.branch_id) != scope
            or (opening.cutoff_week.season_index, opening.cutoff_week.week) != (0, 1)
            or opening.best_n != plan.race_best_n
            or opening.cutoff_official_ranking_fingerprint != official.fingerprint
            or opening.eligible_result_count or any(r.race_points or r.counted_results for r in opening.rows)
            or {r.player_id for r in opening.rows} != {r.player_id for r in official.rows}
        ):
            raise ValueError("Missing or inconsistent empty opening Race")
        return opening

    transition = _one(
        (t for t in tour.transitions if (t.target_week.season_index, t.target_week.week) == (0, week)),
        "Race Week Transition",
    )
    if transition.ranking_fingerprint != official.fingerprint:
        raise ValueError("Official publication differs from its Saved Week Transition")
    life = _one((s for s in lifecycles if s.week == transition.target_week), "Race lifecycle")
    if (life.run_id, life.branch_id) != scope or not life.policy.requires_turn_pro:
        raise ValueError("Expected the Saved native FAX professional roster")
    # Use the same publication boundary as the Tour, including the rule that
    # a Turn Pro during the week cannot enter its already opened ranking.
    players = tuple(
        WorldTourFinalsRacePlayer(player_id=p.player_id, tie_break_token=p.tie_break_token)
        for p in professional_ranking_players(life, before=transition.target_week)
    )
    if not {r.player_id for r in official.rows} <= {p.player_id for p in players}:
        raise ValueError("Official ranking references a player outside the Saved transition roster")
    results = _eligible_awards(tour, calendar, plan, week)
    return calculate_world_tour_finals_race(WorldTourFinalsRaceInput(
        run_id=tour.run_id, branch_id=tour.branch_id,
        target_season_index=0, cutoff_week=RankingWeek(season_index=0, week=week),
        cutoff_official_ranking_fingerprint=official.fingerprint,
        eligibility_fingerprint=canonical_hash({
            "calendar": calendar.content_fingerprint, "plan": plan.model_dump(mode="json"),
        }),
        policy_id="fax-native-interim-race.v1", best_n=plan.race_best_n,
        players=players, eligible_results=results,
    ))


def _confirmed_winner(tour, event_id, cutoff):
    authority = _one(
        (a for a in tour.editions if a.edition.edition_id == event_id), "direct-entry Edition",
    )
    result = _one(
        (row for receipt in tour.receipts
         for eid, row in receipt.result.get("completed_editions", {}).items() if eid == event_id),
        "direct-entry result",
    )
    if (
        not authority.result_confirmed or not authority.tournament_fingerprint
        or result.get("fingerprint") != authority.tournament_fingerprint
        or authority.edition.week.season_index != 0 or authority.edition.week.week >= cutoff
        or not result.get("winner_player_id")
    ):
        raise ValueError("Missing or late confirmed direct-entry champion")
    return event_id, result["winner_player_id"]


def _check_native_field(tour, projected, frozen, config, selection):
    # Interim and frozen policy IDs are distinct. Compare the sporting evidence,
    # including the ordered Best N results, award hashes and tie-break tokens.
    if (
        projected.cutoff_week != frozen.cutoff_week
        or projected.cutoff_official_ranking_fingerprint != frozen.cutoff_official_ranking_fingerprint
        or projected.best_n != frozen.best_n
        or projected.eligible_result_count != frozen.eligible_result_count
        or projected.rows != frozen.rows
    ):
        raise ValueError("Frozen Race differs from confirmed native awards at cutoff")
    winners = tuple(
        _confirmed_winner(tour, event_id, projected.cutoff_week.week)
        for event_id in config.direct_entry_event_ids
    )
    expected = select_world_tour_finals_participants(
        configuration=config, race_snapshot=frozen, direct_entry_winners=winners,
    )
    if selection != expected:
        raise ValueError("Saved Finals selection differs from native direct winners and Race")


def require_native_finals_cutoff(payload, *, calendar, event, frozen, config, selection):
    """Match the field to the same authenticated source revision before freezing feeders."""
    from beta_engine.infrastructure.db.calendar_tour import decode_authenticated_tour

    scope = dict(run_id=calendar.run_id, branch_id=calendar.branch_id)
    tour = decode_authenticated_tour(payload, **scope)
    if tour is None or tour.opening_finals_race is None:
        raise ValueError("Missing native Finals source Tour")
    plan = FaxReferenceFinalsPlan.model_validate(event.event_level_overrides[FINALS_KEY])
    projected = project_native_fax_race(
        tour=tour, calendar=calendar, plan=plan, week=plan.cutoff_week,
        lifecycles=load_saved_lifecycle(payload, **scope) or (),
    )
    _check_native_field(tour, projected, frozen, config, selection)


def saved_fax_standings(repository, *, run_id, branch_id, target_season_index, expected_revision_id, week):
    """Use only the signed Tour and its own Saved packages and lifecycle history."""
    if target_season_index != 0:
        raise ValueError("The reviewed FAX Finals copy is for season one")
    scope = dict(run_id=run_id, branch_id=branch_id)
    with repository._session_factory() as session:
        session.execute(text("BEGIN"))
        ctx, _working, tour = CalendarTourService(repository)._context(session, run_id, branch_id)
        revision = ctx[1].saved_revision
        if revision.revision_id != expected_revision_id:
            raise ValueError("Saved FAX Race head changed")
        if tour is None or (tour.run_id, tour.branch_id) != (run_id, branch_id):
            raise ValueError("No matching Saved native Tour")
        packages = load_saved_run_package_state(revision.payload, **scope)
        if not packages:
            raise ValueError("Missing Saved FAX packages")
        package_id = CalendarPackageRunAdapter.package_id_for_season("2000/2001")
        version = _one((v for v in packages.package_versions if v.package_id == package_id), "FAX Calendar")
        if not version.provenance.get(FINALS_KEY):
            raise ValueError("The Saved FAX Calendar has no reviewed Finals plan")
        plan = FaxReferenceFinalsPlan.model_validate(version.provenance[FINALS_KEY])
        opening = getattr(tour, "opening_finals_race", None)
        if opening is None or opening.best_n != plan.race_best_n:
            raise ValueError("The Saved native opening Race must use the reviewed Best N")
        calendar = CalendarPackageRunAdapter.project_calendar(packages, package_id=package_id)
        snapshot = project_native_fax_race(
            tour=tour, calendar=calendar, plan=plan, week=week,
            lifecycles=load_saved_lifecycle(revision.payload, **scope) or (),
        )
        return {
            "schema_version": "fax_native_race_standings.v1",
            **scope, "saved_revision_id": revision.revision_id,
            "as_of_week": snapshot.cutoff_week.model_dump(mode="json"),
            "planned_cutoff_week": plan.cutoff_week,
            "finals_event_id": plan.finals_event_id, "best_n": snapshot.best_n,
            "official_fingerprint": snapshot.cutoff_official_ranking_fingerprint,
            "race_fingerprint": snapshot.fingerprint, "eligible_result_count": snapshot.eligible_result_count,
            "rows": [r.model_dump(mode="json", exclude={"tie_break_token"}) for r in snapshot.rows],
        }
