"""Identity stability and signed calendar ownership, independent of opening format."""

from collections import Counter
from copy import deepcopy
from types import SimpleNamespace

import pytest

from beta_engine.core.numerics_v3 import VERSION as MATH
from beta_engine.core.sport_arithmetic import selected
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.sport_rng_v3 import VERSION, world_stream
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
from beta_engine.domain.saved_run_prospect_source import _effective_birth_ordinal
from beta_engine.experiment_gen2 import native_cohorts, native_creation
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def _prepare(name="Intake", *, seed=802, seasons=2, numerics=MATH):
    return native_creation._prepare(
        name, RunCalendar(4, 3, 2030, seasons),
        native_creation.RunCalendarInitialPoolPreviewRequest(
            world_package_id="official_fax_world", target_pool_size=24, seed=seed,
        ),
        None, weekly_rng=VERSION, cohort_target=10, numerics=numerics,
    )


def _packages(opening):
    world = opening.world
    return load_saved_run_package_state(opening.payload, run_id=world.run_id, branch_id=world.branch_id)


def _identities(opening):
    return {
        r["prospect_id"]: (r["country_code"], _effective_birth_ordinal(r, opening.clock),
                           r["profile_seed"], r["development_seed"], r["potential_seed"], r["traits"])
        for r in opening.source.records
    }


@pytest.mark.parametrize("numerics", [None, MATH])
def test_repeat_and_rename_preserve_players_but_rename_changes_owner(numerics):
    original, spec = _prepare(numerics=numerics)
    repeated, repeat_spec = _prepare(numerics=numerics)
    assert spec == repeat_spec and original == repeated
    renamed, _ = _prepare("Renamed", numerics=numerics)
    assert original.world.run_id != renamed.world.run_id
    assert original.source.fingerprint != renamed.source.fingerprint
    assert original.source.records == renamed.source.records
    assert [p.player_id for p in original.cp.players] == [p.player_id for p in renamed.cp.players]
    extended, _ = _prepare(seasons=3, numerics=numerics)
    prior = _identities(original)
    assert prior == {pid: values for pid, values in _identities(extended).items() if values[1] < 8}
    different, _ = _prepare(seed=803, numerics=numerics)
    assert prior.keys().isdisjoint(_identities(different))


@pytest.fixture(scope="module")
def prepared():
    return _prepare()


def test_catalogue_refuses_duplicate_and_initial_pool_collision(prepared):
    opening, _ = prepared
    row = opening.source.records[0]
    with pytest.raises(ValueError, match="identity collision"):
        native_cohorts._catalog(opening.world, [row, row])
    with pytest.raises(ValueError, match="identity collision"):
        native_cohorts._catalog(opening.world, [{**row, "prospect_id": opening.world.players[0].player_id}])


@pytest.mark.parametrize("change", ["drop", "swap", "birthday", "country", "traits", "foreign_source"])
def test_updated_catalogue_proof_does_not_authorize_another_plan(prepared, change):
    opening, origin = prepared
    world = opening.world
    rows = deepcopy(opening.source.records)
    first, later = rows[0], rows[-1]
    if change == "drop":
        rows = rows[1:]
    elif change == "swap":
        before = Counter(r["prospect_id"] for r in rows)
        first["prospect_id"], later["prospect_id"] = later["prospect_id"], first["prospect_id"]
        assert Counter(r["prospect_id"] for r in rows) == before
    elif change == "birthday":
        first["birth_year"] += 1
    elif change == "country":
        first["country_code"] = "ZZZ"
    elif change == "traits":
        first["traits"] = {}
    source = native_cohorts._catalog(world, rows)
    if change == "foreign_source":
        source = _prepare("Other")[0].source
    updated = {**origin, "future_cohort": native_cohorts.proof(source)}
    rt = SimpleNamespace(world=world, clock=opening.clock, source=source,
                         head_id=opening.head_id, lifecycle=opening.lifecycle, cp=opening.cp,
                         health=opening.health)
    with selected(world_stream(world)), pytest.raises(G2IntegrityError):
        native_cohorts.verify(rt, _packages(opening), updated, 10)


def test_sporting_package_changes_neither_the_pool_nor_the_intake_draw():
    import json

    from beta_engine.domain.run_packages import CanonicalPackageDocument
    from beta_engine.experiment_gen2.native_auto_entry import reviewed_package
    from tests.support.gen2_native import RankedMain

    clock = RunCalendar(52, 1, 2030, 2)
    generation = native_creation.RunCalendarInitialPoolPreviewRequest(
        world_package_id="official_fax_world", target_pool_size=72, seed=3136,
    )
    ranked = CanonicalPackageDocument.model_validate_json(json.dumps(RankedMain().document(clock.to_metadata())))
    worlds = []
    for package in (None, ranked, reviewed_package(clock)):
        opening, _ = native_creation._prepare(
            "Package independence", clock, generation, package, weekly_rng=VERSION, cohort_target=44, numerics=MATH,
        )
        worlds.append(opening)
    assert len({opening.world.run_id for opening in worlds}) == 3
    assert len({opening.source.fingerprint for opening in worlds}) == 3
    for opening in worlds[1:]:
        assert opening.source.records == worlds[0].source.records
        assert opening.cp.players == worlds[0].cp.players
        assert [p.player_id for p in opening.world.players] == [p.player_id for p in worlds[0].world.players]
