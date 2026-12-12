"""Input contracts for the opt-in Finals variant of the copied FAX Calendar."""

from types import SimpleNamespace

import pytest

from beta_engine.application.pre_alpha_fax_acceptance_profile import _finals_issue
from beta_engine.application.pre_alpha_fax_reference_finals import FaxReferenceFinalsPlan
from beta_engine.application.pre_alpha_fax_reference_opening import guard_current_week_bootstrap
from beta_engine.domain.rankings.official import RankingWeek
from tests.application.test_pre_alpha_fax_acceptance_calendar_source import _source
from tests.support.fax_reference import fax_finals_plan

pytestmark = pytest.mark.pr_critical


def _plan(**updates):
    return FaxReferenceFinalsPlan.model_validate({**fax_finals_plan(), **updates})


@pytest.mark.parametrize("change", [
    {"capacity": 6}, {"capacity": True}, {"cutoff_week": 61}, {"race_best_n": 0},
    {"eligible_categories": ["GOLD", "GOLD"]},
    {"direct_entry_event_ids": ["FAX-ACCEPT-WT-003"] * 2},
    {"direct_entry_event_ids": [f"FAX-ACCEPT-WT-{n:03d}" for n in range(1, 9)]},
    {"ranking_points_table": {"champion": 10}},
    {"ranking_points_table": {**fax_finals_plan()["ranking_points_table"], "champion": False}},
    {"ranking_points_table": {**fax_finals_plan()["ranking_points_table"], "qualification_winner": 0}},
])
def test_fax_finals_rejects_bad_geometry_cutoff_or_direct_places(change):
    with pytest.raises(ValueError):
        _plan(**change)


@pytest.mark.parametrize("change", [
    {"eligible_categories": ["FINALS"]},
    {"eligible_categories": ["ELITE"]},
    {"direct_entry_event_ids": ["FAX-ACCEPT-WT-079"]},  # W60 cannot publish at W60
    {"direct_entry_event_ids": ["FAX-ACCEPT-WT-080"]},  # replaced Edition
    {"direct_entry_event_ids": ["FAX-ACCEPT-WT-FINALS"]},
])
def test_fax_finals_qualifiers_require_publishable_calendar_sources(tmp_path, change):
    with pytest.raises(ValueError, match="cutoff"):
        _source(tmp_path).build_calendar(finals_plan=_plan(**change))


def test_fax_finals_variant_preserves_original_and_guards_the_w61_helpers(tmp_path):
    source = _source(tmp_path)
    original = source.build_calendar()
    plan = _plan()
    variant = source.build_calendar(finals_plan=plan)
    assert source.build_calendar() == original
    assert original.events[-1].event_id == "FAX-ACCEPT-WT-080"
    assert variant.events[-1].event_id == plan.finals_event_id
    assert original.metadata.build_fingerprint != variant.metadata.build_fingerprint
    assert len(variant.events) == len(original.events) == 80
    for new, old in zip(variant.events[:-1], original.events[:-1], strict=True):
        assert new.model_dump(exclude={"calendar_fingerprint"}) == old.model_dump(exclude={"calendar_fingerprint"})

    state = SimpleNamespace(package_versions=())
    week = RankingWeek(season_index=0, week=61)
    guard_current_week_bootstrap(state, "test", SimpleNamespace(calendar=original), week)
    with pytest.raises(ValueError, match="FAX_FINALS_RACE_REQUIRED"):
        guard_current_week_bootstrap(state, "test", SimpleNamespace(calendar=variant), week)


@pytest.mark.parametrize("damage", ["missing", "stale", "late"])
def test_fax_finals_rejects_changed_announcement_on_reviewed_calendar(tmp_path, damage):
    plan = _plan()
    calendar = _source(tmp_path).build_calendar(finals_plan=plan)
    overrides = calendar.events[-1].event_level_overrides
    if damage == "missing":
        del overrides["native_announcement_week"]
    else:
        overrides["native_announcement_week"]["week"] = 59 if damage == "stale" else 61
    with pytest.raises(ValueError, match="reviewed plan"):
        plan.validate_calendar(calendar.events)


def test_fax_finals_capacity_and_awards_are_test_inputs_not_defaults(tmp_path):
    table = {"champion": 600, "finalist": 300, "semifinal": 120}
    plan = _plan(capacity=4, ranking_points_table=table, direct_entry_event_ids=[], race_best_n=3)
    calendar = _source(tmp_path).build_calendar(finals_plan=plan)
    final = calendar.events[-1]
    assert final.main_draw_size == 4 and final.ranking_points_table == table
    assert final.seeds_count == 1 and final.point_distribution.winner == 600
    assert final.points_table_complete and final.qualifier_spots == 0
    version = SimpleNamespace(package_id="cal", provenance={"fax_reference_finals": plan.model_dump()})
    state = SimpleNamespace(package_versions=(version,))
    assert _finals_issue(state, "cal", calendar.events).code == "FAX_FINALS_PLANNED"
    missing = SimpleNamespace(package_versions=())
    assert _finals_issue(missing, "cal", calendar.events).code == "FAX_FINALS_PLAN_INVALID"
    final.qualification_draw_size = 8
    assert _finals_issue(state, "cal", calendar.events).code == "FAX_FINALS_PLAN_INVALID"
