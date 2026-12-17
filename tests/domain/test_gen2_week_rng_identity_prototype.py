"""Non-adoption proof for a versioned development RNG namespace."""

from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.calendar_native_sporting_intake import (
    project_native_sporting_birth_advance,
)
from beta_engine.domain.players.calendar_sporting_week import (
    CalendarAnnualDevelopmentPolicy,
)
from beta_engine.domain.players.sporting import _roll
from tests.domain.test_calendar_native_sporting_intake import setup_native
from tests.support.gen2_week_rng_identity import (
    EXPERIMENT,
    LEGACY,
    project_native_week_shadow,
    sporting_week_namespace,
)


def _week(*, width=52, offset=1, year=2030, horizon=3, season=0, week=3):
    return RunWeekPosition(
        calendar=RunCalendar(width, offset, year, horizon),
        season_index=season, week=week,
    )


def test_stable_clock_namespace_and_seed_golden_vectors():
    namespace = sporting_week_namespace(_week(), scope="official-tour")
    assert namespace == "79e42e432feac7d7d285b2e845a8671fbd29769695a7bfd47e65a92ee4fe4bff"
    assert sporting_week_namespace(_week(horizon=19), scope="official-tour") == namespace
    assert [
        _roll(CalendarAnnualDevelopmentPolicy().policy_id, namespace,
              seed, "existing", "Positioning", modulus=520_000)
        for seed in (231, 232)
    ] == [132267, 140126]


@pytest.mark.parametrize("clock,scope", [
    (_week(week=4), "official-tour"),
    (_week(season=1), "official-tour"),
    (_week(width=61), "official-tour"),
    (_week(offset=51), "official-tour"),
    (_week(year=2031), "official-tour"),
    (_week(), "exhibition"),
])
def test_distinct_clock_or_operation_domains_have_distinct_streams(clock, scope):
    assert sporting_week_namespace(clock, scope=scope) != sporting_week_namespace(
        _week(), scope="official-tour",
    )


@pytest.mark.parametrize("scope", ["", "Official", "sporting-identity.v2", True, None, 1])
def test_namespace_rejects_unknown_scope(scope):
    with pytest.raises(ValueError, match="Unknown weekly development scope"):
        sporting_week_namespace(_week(), scope=scope)


@pytest.mark.parametrize("change", [{"week": True}, {"week": "3"}, {"week": 0}])
def test_namespace_rejects_invalid_coordinates_even_when_model_validation_was_bypassed(change):
    with pytest.raises(ValueError, match="coordinates|season_week"):
        sporting_week_namespace(_week().model_copy(update=change), scope="official-tour")


@pytest.fixture
def signed_example():
    _, lifecycle, checkpoint, event, _ = setup_native()
    base = {
        "checkpoint": checkpoint, "predecessor": lifecycle, "birth_event": event,
        "seed": 231, "policy": CalendarAnnualDevelopmentPolicy(),
        "played_counts": (("existing", 0),),
    }
    return lifecycle, base


def test_separate_provenance_still_changes_signed_digest_but_not_sporting_draw(signed_example):
    lifecycle, base = signed_example
    a = project_native_sporting_birth_advance(**base)
    checkpoint = SimpleNamespace(**(vars(base["checkpoint"]) | {"fingerprint": "a" * 64}))
    b = project_native_sporting_birth_advance(**(base | {"checkpoint": checkpoint}))
    original_bytes = (a.model_dump_json(), b.model_dump_json())

    assert a.fingerprint != b.fingerprint
    assert a.source_checkpoint_fingerprint != b.source_checkpoint_fingerprint
    assert project_native_week_shadow(a, lifecycle, rng_policy=LEGACY) == (
        a.developed_players, a.recovered_players,
    )
    assert project_native_week_shadow(b, lifecycle, rng_policy=LEGACY) == (
        b.developed_players, b.recovered_players,
    )
    result = project_native_week_shadow(a, lifecycle, rng_policy=EXPERIMENT)
    assert project_native_week_shadow(b, lifecycle, rng_policy=EXPERIMENT) == result
    assert (a.model_dump_json(), b.model_dump_json()) == original_bytes
    assert len(result[1]) == 1 and len(a.target_players) == 2  # Admission stays separate.


def test_completed_week_played_counts_are_still_effective_inputs(signed_example):
    lifecycle, base = signed_example
    absent = project_native_sporting_birth_advance(**base)
    played = project_native_sporting_birth_advance(**(base | {"played_counts": (("existing", 1),)}))
    d_absent, r_absent = project_native_week_shadow(absent, lifecycle, rng_policy=EXPERIMENT)
    d_played, r_played = project_native_week_shadow(played, lifecycle, rng_policy=EXPERIMENT)
    assert d_absent == d_played
    assert r_played[0].match_sharpness - r_absent[0].match_sharpness == (
        absent.policy.weekly_state_policy.inactive_sharpness_decay
    )
    assert r_absent[0].attributes == r_played[0].attributes
    assert absent.fingerprint != played.fingerprint


@pytest.mark.parametrize("policy", ["", "week-sporting-coordinate.v2", 1, True, None])
def test_explicit_version_dispatch_has_no_implicit_fallback(signed_example, policy):
    lifecycle, base = signed_example
    event = project_native_sporting_birth_advance(**base)
    with pytest.raises(ValueError, match="Unknown development RNG policy"):
        project_native_week_shadow(event, lifecycle, rng_policy=policy)


@pytest.mark.parametrize("updates", [
    {"seed": True},
    {"seed": "231"},
    {"source_checkpoint_fingerprint": ""},
    {"source_checkpoint_fingerprint": "A" * 64},
    {"played_counts": (("existing", True),)},
    {"played_counts": (("existing", -1),)},
    {"played_counts": (("foreign", 1), ("existing", 0))},
    {"played_counts": (("existing", 0), ("existing", 0))},
    {"completed_players": ()},
    {"played_counts": [("existing", 0)]},
    {"played_counts": (["existing", 0],)},
    {"policy": {}},
])
def test_improper_signed_inputs_are_not_silently_normalized(signed_example, updates):
    lifecycle, base = signed_example
    event = project_native_sporting_birth_advance(**base).model_copy(update=updates)
    with pytest.raises(ValueError, match="Expected"):
        project_native_week_shadow(event, lifecycle, rng_policy=EXPERIMENT)


def test_same_sporting_namespace_is_not_authority_to_use_foreign_lifecycle(signed_example):
    lifecycle, base = signed_example
    event = project_native_sporting_birth_advance(**base)
    sibling = lifecycle.model_copy(update={"branch_id": "unrelated"})
    assert sibling.week == lifecycle.week
    with pytest.raises(ValueError, match="exact owned"):
        project_native_week_shadow(event, sibling, rng_policy=EXPERIMENT)
