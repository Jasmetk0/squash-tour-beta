"""Resolve only the authenticated, pristine legacy Saved population's W1.

Native Tour and published ranking clocks remain the higher authorities in the
caller. This bridge exists for already supported v1 Saved Product Runs with an
adopted population but no published transition yet; it is not an L5 adapter.
"""

from beta_engine.application.initial_world import InitialWorldState
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.lifecycle import PlayerLifecycleWeekState
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.infrastructure.db.initial_world_state import load_saved_initial_world
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from beta_engine.infrastructure.db.player_sporting_state import load_saved_sporting_bundle


def saved_initial_population_clock(
    payload: dict, *, run_id: str, branch_id: str
) -> tuple[int, int] | None:
    """Derive a public date from one already authenticated immutable payload.

    No live BranchState, draft, simulation namespace or arbitrary default week.
    Empty/missing, later, mixed and unsupported calendar sources are unavailable.
    Component corruption remains an error via the ordinary Saved loaders.
    """
    content = payload.get("content", {})
    world_component = content.get("initial_world")
    if world_component is None:
        return None
    # The explicit v2 calendar population is not represented by the legacy
    # weekly sporting component; never apply the W61 bridge to it.
    if isinstance(world_component, dict):
        state = world_component.get("state")
        if isinstance(state, dict) and state.get("schema_version") == "initial_world_state.v2":
            return None
    run = payload.get("run", {})
    calendar = (
        RunCalendar.from_metadata(run["run_calendar"])
        if "run_calendar" in run else RunCalendar.from_metadata()
    )
    if (calendar.weeks_per_year, calendar.season_start_year_week, calendar.start_year) != (61, 37, 2000):
        return None

    world = load_saved_initial_world(payload, run_id=run_id, branch_id=branch_id)
    if not isinstance(world, InitialWorldState):
        return None
    lifecycle = load_saved_lifecycle(payload, run_id=run_id, branch_id=branch_id)
    bundle = load_saved_sporting_bundle(payload, run_id=run_id, branch_id=branch_id)
    if not lifecycle or bundle is None:
        return None
    sporting, completed_contexts = bundle
    if len(lifecycle) != 1 or len(sporting) != 1 or completed_contexts:
        return None

    life, sport = lifecycle[0], sporting[0]
    opening = RankingWeek(season_index=0, week=1)
    if (
        not isinstance(life, PlayerLifecycleWeekState)
        or life.week != opening or sport.week != opening
        or life.predecessor_fingerprint is not None
        or sport.predecessor_fingerprint is not None
        or sport.completed_context_fingerprint != "bootstrap:not-a-completed-week"
    ):
        return None
    world_fingerprint = world.fingerprint
    if (
        life.source_initial_world_fingerprint != world_fingerprint
        or sport.source_initial_world_fingerprint != world_fingerprint
        or any(player.status != "active" for player in life.players)
    ):
        return None
    identities = tuple(player.player_id for player in world.players)
    if (
        not identities
        or tuple(player.player_id for player in life.players) != identities
        or tuple(player.player_id for player in sport.players) != identities
    ):
        return None
    # The explicit v1 world season is "2000/2001"; its calendar above must
    # agree. This value now describes Saved initial data, not a played match
    # or a published ranking that has not actually happened.
    return calendar.start_year, opening.week
