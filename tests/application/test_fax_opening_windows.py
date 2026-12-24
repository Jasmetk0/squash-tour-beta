"""Ordering and authority contracts for the first FAX entry windows."""

from types import SimpleNamespace

import pytest

from beta_engine.application import fax_native_opening as opening
from beta_engine.application import fax_opening_history as history
from beta_engine.domain.tournaments import opening_main

pytestmark = pytest.mark.pr_critical


def _payload(plan):
    version = {"package_id": history.HISTORY, "provenance": {"following": plan}}
    state = {"package_versions": [version]}
    return {"content": {"run_package_state": {"state": state}}}


@pytest.mark.parametrize("plan, reason", [
    (history.EIGHT_MAIN, "live_qualification_required:" + history.FIRST_LIVE),
    (history.ELEVEN_NOTICE, "opening_entry_required:W1"),
])
def test_first_week_requires_the_matching_authority(monkeypatch, plan, reason):
    week = SimpleNamespace(season_index=0, week=1)
    state = SimpleNamespace(week=week, receipts=())
    payload = _payload(plan)
    monkeypatch.setattr(opening_main, "opening_publication", lambda _: None)
    assert opening.pending_live_entry(state, payload) == (reason,)
    entry = {"schema_version": "fax_live_qualification.v1", "event_id": "unrelated"}
    command = {"action": "resolve-live-entry"}
    receipt = SimpleNamespace(request={"command": command}, result={**command, "entry": entry})
    state.receipts = (receipt,)
    assert opening.pending_live_entry(state, payload) == (reason,)
    entry["event_id"] = history.FIRST_LIVE
    if plan == history.ELEVEN_NOTICE:
        assert opening.pending_live_entry(state, payload) == (reason,)
        monkeypatch.setattr(opening_main, "opening_publication", lambda _: object())
    assert opening.pending_live_entry(state, payload) == ()
    week.season_index = 1
    assert opening.pending_live_entry(state, {}) == ()


def _dates(first):
    return {
        "main_open": SimpleNamespace(ordinal=first),
        "ranking_publication_week": SimpleNamespace(ordinal=first + 1),
        "qualification_open": SimpleNamespace(ordinal=first + 2),
    }


def test_overlapping_windows_publish_first_and_keep_separate_decisions(monkeypatch):
    calls = []

    def publish(life, pros, dates, previous):
        key = dates["main_open"].ordinal
        calls.append(("publish", key, previous))
        return f"source{key}", f"ranking{key}"

    def decide(events, at, target, already, publication):
        calls.append((events, at.ordinal, target, already, publication))
        return [SimpleNamespace(player_id=events)]

    monkeypatch.setattr(history, "initial_publication", publish)
    simulation = SimpleNamespace(life=None, pros={}, window=decide)
    groups = {-5: (_dates(-5), "A"), -4: (_dates(-4), "B")}
    sources, publications, decisions = history._resolve_windows(simulation, groups, None)
    assert calls == [
        ("A", -5, history.EntryTarget.MAIN, set(), None),
        ("publish", -5, None),
        ("B", -4, history.EntryTarget.MAIN, set(), None),
        ("publish", -4, "ranking-5"),
        ("A", -3, history.EntryTarget.QUALIFICATION, {"A"}, "ranking-5"),
        ("B", -2, history.EntryTarget.QUALIFICATION, {"B"}, "ranking-4"),
    ]
    assert sources == ["source-5", "source-4"]
    assert publications == {-5: "ranking-5", -4: "ranking-4"}
    assert [r.player_id for r in decisions[-5]] == ["A", "A"]
    assert [r.player_id for r in decisions[-4]] == ["B", "B"]


def test_prestart_never_submits_a_live_qualification():
    groups = {-2: (_dates(-2), "A")}
    assert list(history._prestart_windows(groups, history.ELEVEN_NOTICE)) == [-2, -1]
    with pytest.raises(ValueError, match="live operation"):
        list(history._prestart_windows(groups, None))


@pytest.mark.parametrize("changed", [
    {"category": "SILVER"}, {"season": "other"}, {"start_season_week": 3},
    {"end_season_week": 3}, {"calendar_year": 2001}, {"year_week": 37},
    {"wild_cards": 1}, {"qualifier_spots": 2}, {"ranking_status": "unranked"},
    {"qualification_draw_size": 24}, {"main_draw_size": 32},
])
def test_following_edition_rejects_each_changed_field(changed):
    plan = {"season": "2000/01", "calendar_year": 2000, "play_year_week": 37}
    row = {"play": 2, "category": "GOLD"}
    fields = dict(
        category="GOLD", season="2000/01", start_season_week=2, end_season_week=2,
        calendar_year=2000, year_week=38, wild_cards=2, qualifier_spots=4,
        ranking_status="ranked", main_draw_size=24, qualification_draw_size=16,
    )
    history._validate_following_event(SimpleNamespace(**fields), plan, row)
    with pytest.raises(ValueError, match="Changed following"):
        history._validate_following_event(SimpleNamespace(**(fields | changed)), plan, row)


def test_opening_requires_one_saved_world_and_matching_turn_pro_branch():
    world = SimpleNamespace(
        lifecycle_policy=SimpleNamespace(policy_id="fax-opening-native.v1"),
        initial_turn_pro=SimpleNamespace(history_branch_id="branch"),
        fingerprint="original",
    )
    packages = SimpleNamespace(package_versions=range(4))
    life = SimpleNamespace(branch_id="branch", source_initial_world_fingerprint="original", week=1)
    health = SimpleNamespace(source_initial_world_fingerprint="original", week=1)
    opening._require_opening_sources(world, packages, life, health)
    for obj, field, changed in [
        (packages, "package_versions", range(3)),
        (world.lifecycle_policy, "policy_id", "other"),
        (world, "initial_turn_pro", None),
        (life, "branch_id", "other"),
        (life, "source_initial_world_fingerprint", "other"),
        (health, "source_initial_world_fingerprint", "other"),
        (health, "week", 2),
    ]:
        original = getattr(obj, field)
        setattr(obj, field, changed)
        with pytest.raises(ValueError, match="fresh Saved health"):
            opening._require_opening_sources(world, packages, life, health)
        setattr(obj, field, original)
