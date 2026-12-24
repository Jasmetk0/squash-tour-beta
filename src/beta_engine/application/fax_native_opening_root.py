"""Build the signed-source FAX opening projection without a persistence adapter.

This calculation does not authenticate a Saved Revision, supply the pre-Run
draws, or write a parentless genesis. Its caller owns those authorities.
"""

from beta_engine.application.fax_opening_draw import build_draws, require_document
from beta_engine.application.fax_opening_history import following_plan, opening_events
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.finals.race import (
    WorldTourFinalsRaceInput,
    WorldTourFinalsRacePlayer,
    calculate_world_tour_finals_race,
)
from beta_engine.domain.players.calendar_lifecycle import (
    CalendarInitialProfessionalIdentity,
)
from beta_engine.domain.players.fax_sporting_root import FaxSportingRoot
from beta_engine.domain.players.sporting import PlayerSportingBootstrapPolicy
from beta_engine.domain.players.sporting_bootstrap import derive_bootstrap_record
from beta_engine.domain.rankings.calendar_official import (
    CalendarOfficialRankingSnapshot,
    CalendarRankingRow,
    CalendarRankingWeek,
)
from beta_engine.domain.rankings.official import RankingWeek, ranking_order_key
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarTourPolicy,
    CalendarTourState,
)
from beta_engine.domain.tournaments.prestart_entry import confirmed_binding


def opening_ranking(life, publication):
    # Carry YW31 ranks forward with no intervening results. Later professionals
    # enter the zero-point list with their Saved stable tokens.
    policy = publication.policy
    previous = {r.player_id: r.rank for r in publication.rows}
    pros = [
        p for p in life.players if isinstance(p, CalendarInitialProfessionalIdentity)
    ]
    ordered = sorted(
        pros, key=lambda p: ranking_order_key(p, (), previous, policy.best_n)
    )
    week = CalendarRankingWeek(season_index=0, week=1)
    w1 = CalendarOfficialRankingSnapshot(
        run_id=life.run_id,
        branch_id=life.branch_id,
        run_calendar=life.week.calendar.to_metadata(),
        week=week,
        policy=policy,
        input_fingerprint=canonical_hash(
            {"publication": publication.fingerprint, "life": life.fingerprint}
        ),
        rows=tuple(
            CalendarRankingRow(
                rank=i, player_id=p.player_id, points=0, counted_results=()
            )
            for i, p in enumerate(ordered, 1)
        ),
    )
    return w1


def _initial_race(life, opening):
    """Season starts empty. No assumption about future event eligibility."""
    return calculate_world_tour_finals_race(
        WorldTourFinalsRaceInput(
            run_id=life.run_id,
            branch_id=life.branch_id,
            target_season_index=0,
            cutoff_week=RankingWeek(season_index=0, week=1),
            cutoff_official_ranking_fingerprint=opening.fingerprint,
            eligibility_fingerprint=canonical_hash(
                {"opening": opening.fingerprint, "results": []}
            ),
            policy_id="fax-opening-empty-race.v1",
            best_n=opening.policy.best_n,
            players=tuple(
                WorldTourFinalsRacePlayer(
                    player_id=p.player_id, tie_break_token=p.tie_break_token
                )
                for p in life.players
                if isinstance(p, CalendarInitialProfessionalIdentity)
            ),
            eligible_results=(),
        )
    )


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


ROOT_MISMATCH = "Native FAX root differs from its Saved W1 sources"


def verify_reviewed_opening_projection(state, cp, world, packages, life, health, payload):
    """Check derived W1 state and signed Entry→Draw lineage after Saved authentication."""
    if (cp, state) != initial_root(cp.source_saved_head, world, packages, life, health):
        raise ValueError(ROOT_MISMATCH)
    require_document(packages, build_draws(payload, packages, world, life))
