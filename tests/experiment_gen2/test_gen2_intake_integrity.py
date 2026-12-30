"""Opening births must stay bound to the reviewed pool, signed catalog and original profile."""

import json
from copy import deepcopy
from types import SimpleNamespace

import pytest

from beta_engine.core.numerics_v3 import VERSION as MATH
from beta_engine.core.sport_arithmetic import selected
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.calendar_native_birth_replay import (
    verify_calendar_native_birth_history,
)
from beta_engine.domain.players.calendar_opening_intake import (
    CalendarOpeningIntakeState,
    admit_opening,
)
from beta_engine.domain.players.calendar_prospect_birth import (
    build_calendar_prospect_birth_event,
)
from beta_engine.domain.players.saved_week_state import _parse_lifecycle_json
from beta_engine.domain.players.sport_rng_v3 import VERSION, world_stream
from beta_engine.experiment_gen2 import native_cohorts, native_creation
from beta_engine.experiment_gen2.ledger import G2IntegrityError


@pytest.fixture(scope="module")
def prepared():
    generation = native_creation.RunCalendarInitialPoolPreviewRequest(
        world_package_id="official_fax_world", target_pool_size=24, seed=802,
    )
    return native_creation._prepare("Check", RunCalendar(4, 3, 2030, 2), generation, None,
                                    weekly_rng=VERSION, cohort_target=10, numerics=MATH)


def test_opening_is_parentless_and_does_not_weaken_consecutive_week_guard(prepared):
    opening, origin = prepared
    assert origin["command"]["opening_intake"] == "opening_intake.v1"
    life = opening.lifecycle[0]
    assert isinstance(life, CalendarOpeningIntakeState)
    assert _parse_lifecycle_json(life.model_dump_json()) == life
    assert life.predecessor_fingerprint is None
    pool = native_creation.derive_calendar_bootstrap_lifecycle(opening.world)
    assert life.initial_pool() == pool and life.birth_event.predecessor_fingerprint == pool.fingerprint
    assert len(life.birth_event.births) == 2 and len(pool.players) == 24
    with selected(world_stream(opening.world)):
        with pytest.raises(ValueError, match="next consecutive"):
            build_calendar_prospect_birth_event(predecessor=pool, target=pool.week, source=opening.source,
                                                world_package_id=opening.world.world_package_id)
        with pytest.raises(ValueError, match="original"):
            admit_opening(life, opening.source, opening.world.world_package_id)


@pytest.mark.parametrize("change", ["drop", "repeat", "age", "country", "scope", "fingerprint", "pool", "date"])
def test_opening_decoder_rejects_malformed_arrival(prepared, change):
    opening, _ = prepared
    raw = json.loads(opening.lifecycle[0].model_dump_json())
    event = raw["birth_event"]
    birth = event["births"][0]
    arrival = next(p for p in raw["players"] if p["player_id"] == birth["player_id"])
    if change == "drop":
        raw["players"].remove(arrival)
    elif change == "repeat":
        event["births"].append(birth)
    elif change == "age":
        arrival["age"] += 1
    elif change == "country":
        birth["country_code"] = "!"
    elif change == "scope":
        event["branch_id"] = "foreign"
    elif change == "fingerprint":
        arrival["source_generation_fingerprint"] = "0" * 64
    elif change == "pool":
        raw["players"].pop(0)
    elif change == "date":
        birth["birth_year_week"] += 1
    with pytest.raises(ValueError):
        _parse_lifecycle_json(json.dumps(raw))


def test_replay_rejects_missing_event_or_substituted_source(prepared):
    opening, _ = prepared
    life = opening.lifecycle[0]
    world = opening.world
    rows = deepcopy(opening.source.records)
    due = next(r for r in rows if r["prospect_id"] == life.birth_event.births[0].player_id)
    due["country_code"] = "ZZZ"
    altered = native_cohorts._catalog(world, rows)
    with selected(world_stream(world)):
        for state, source in ((life.initial_pool(), opening.source), (life, altered)):
            with pytest.raises(ValueError):
                verify_calendar_native_birth_history(
                    states=(state,), source=source, world_package_id=world.world_package_id,
                )


def test_review_cannot_authorize_another_bootstrap_or_omit_health(prepared):
    opening, origin = prepared
    root = opening.cp.competition_root
    setup = native_creation.NativeSetup.model_validate(origin["command"])
    life = opening.lifecycle[0]
    rt = SimpleNamespace(
        world=opening.world, lifecycle={0: life}, health=opening.health, source=opening.source,
        _saved_life=(life,), _saved_health=(opening.health,),
    )
    modified = root.bootstrap_policy.model_copy(update={"default_form": 99})
    assert modified != root.bootstrap_policy
    with selected(world_stream(opening.world)):
        native_creation._check_opening_intake(rt, root, setup)
        changed = root.model_copy(update={
            "bootstrap_policy": modified,
            "players": native_creation._opening_roster(rt.world, life, modified),
        })
        with pytest.raises(G2IntegrityError):
            native_creation._check_opening_intake(rt, changed, setup)
        with pytest.raises(G2IntegrityError):
            native_creation._check_opening_intake(rt, root, setup.model_copy(update={"opening_intake": None}))
        rt.health = rt.health.model_copy(update={"players": rt.health.players[:-1]})
        with pytest.raises(G2IntegrityError):
            native_creation._check_opening_intake(rt, root, setup)


def test_marker_is_versioned_and_requires_an_explicit_cohort(prepared):
    _, origin = prepared
    command = origin["command"]
    for change in ({"cohort_target": None}, {"opening_intake": "unsupported"}, {"weekly_rng": "logical-week.v2"}):
        with pytest.raises(ValueError):
            native_creation.NativeSetup.model_validate({**command, **change})
    old = {k: v for k, v in command.items() if k != "opening_intake"}
    assert native_creation.NativeSetup.model_validate(old).model_dump(mode="json") == old
