"""Synthetic simultaneous events with no assigned players and no new RNG stream."""
import pytest

from beta_engine.domain.tournaments.entry_portfolio import PortfolioApplication, resolve_entry_portfolio
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_joint_entry import (
    JointEntryChoice, choose_joint_entries, joint_menus, validate_joint_groups,
)
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_live_entry_declines import (
    EVENTS, _choices, _cluster, _confirm, _create, _draw, _menu, _next, _plan,
    _play, _published, _replay_from_root, finish_due,
)


def _joint():
    request = _cluster({})
    group = JointEntryChoice(schema_version="synthetic_joint_entry.v1", group_id="live")
    items = tuple(item.model_copy(update={
        "profile": item.profile.model_copy(update={"joint_entry": group}),
    }) for item in request.editions)
    return request.model_copy(update={"editions": items})


def _specs():
    request = _joint()
    doc = compile_native_template_package(request)
    return _read_edition_document(doc.entities, request.calendar, doc.explicit_scope).editions


@pytest.mark.pr_critical
def test_joint_choice_reuses_the_existing_interest_sample():
    from beta_engine.core import DeterministicRng, SeedScope
    from beta_engine.domain.entries import EntryEngine
    from beta_engine.infrastructure.entry_config import load_entry_tuning_config
    from tests.domain.test_entries_engine import _event_and_template, _players

    players, countries = _players(33, per_country=1)
    player = players[0]
    event, template = _event_and_template("ev_2027_w01_qatar_platinum")
    engine = EntryEngine(DeterministicRng(701), load_entry_tuning_config())
    args = dict(player=player, player_country=countries[player.nationality], event=event, template=template)
    expected = engine.decide_entry(**args, event_rng=DeterministicRng(888))
    draws = []

    class CountingStream:
        def branch(self, *scope):
            assert scope == (SeedScope.MATCH, player.player_id)
            return self

        def random(self):
            value = DeterministicRng(888).branch(SeedScope.MATCH, player.player_id).random()
            draws.append(value)
            return value

    actual, sample = engine.sample_entry(**args, event_rng=CountingStream())
    assert actual == expected and draws == [sample]


@pytest.mark.pr_critical
def test_joint_policy_requires_an_exact_live_group():
    first, second, third = _specs()
    with pytest.raises(ValueError, match="JOINT_ENTRY_DISTINCT_SITES"):
        validate_joint_groups((first,))
    with pytest.raises(ValueError, match="JOINT_ENTRY_DISTINCT_SITES"):
        validate_joint_groups((first, second.model_copy(update={"site_id": first.site_id})))
    with pytest.raises(ValueError, match="JOINT_ENTRY_SHARED_TIMING"):
        validate_joint_groups((first, third.model_copy(update={"decision_slots_per_week": 1})))
    request = _joint()
    item, *others = request.editions
    profile = item.profile.model_copy(update={"main_close_declines": _plan(("p",))})
    with pytest.raises(ValueError, match="JOINT_ENTRY_CONFLICTING_CHOICES"):
        compile_native_template_package(request.model_copy(update={
            "editions": (item.model_copy(update={"profile": profile}), *others),
        }))


def _choose(frozen, preferences, values):
    active = tuple((s, frozen.openings[0].window) for s in _specs())
    samples = dict(zip((p.key for p in preferences), values, strict=True))
    menus = joint_menus(active, frozen.position)
    choices, summary = choose_joint_entries(frozen, menus, preferences, samples)
    reversed_menus = joint_menus(tuple(reversed(active)), frozen.position)
    other, reverse_summary = choose_joint_entries(frozen, reversed_menus, tuple(reversed(preferences)), samples)
    assert summary == reverse_summary
    resolved = resolve_entry_portfolio(frozen, choices)
    assert resolved == resolve_entry_portfolio(frozen, other)
    return {a.edition_id for a in resolved.applications if a.status != "withdrawn"}


@pytest.mark.pr_critical
def test_joint_preference_precedence_and_exact_ties():
    a, b, c = _choices()
    week = _specs()[0].dates()["main_close"]
    early = _menu(week, 1)
    cut = _menu(week, 2)
    samples = (0.4, 0.1, 0.3)
    assert _choose(early, (a, b, c), samples) == set(EVENTS)
    assert _choose(cut, (a, b, c), samples) == {b.edition_id}
    assert _choose(cut, (a, b, c), (0.3, 0.1, 0.1)) == {b.edition_id, c.edition_id}
    assert _choose(cut, (a.model_copy(update={"score": 2}), b, c), samples) == {a.edition_id}
    refused = b.model_copy(update={"interested": False, "score": 3})
    assert _choose(cut, (a, refused, c), samples) == {c.edition_id}


@pytest.mark.pr_critical
def test_joint_choice_keeps_locks_and_never_switches_a_retained_main_entry():
    dates = _specs()[0].dates()
    week = dates["main_close"]
    lock = PortfolioApplication(
        player_id="p", edition_id=EVENTS[0], origin="main", priority=1, application_id="locked",
        origin_position=(week.ordinal, 1), locked_through=(week.ordinal, 2),
    )
    cut = _menu(week, 2, applications=(lock,))
    values = (0.4, 0.1, 0.3)
    assert _choose(cut, _choices(), values) == {EVENTS[0]}
    q = _menu(dates["final_commitment"], 1, window="qualification", applications=(lock,))
    assert _choose(q, _choices(), values) == {EVENTS[0]}
    assert _choose(q.model_copy(update={"applications": ()}), _choices(), values) == {EVENTS[1]}


@pytest.mark.pr_critical
def test_unrelated_event_and_uninterested_player_are_not_allocated_by_group_order():
    a, b, outside = _choices()
    week = _specs()[0].dates()["main_close"]
    cut = _menu(week, 2)
    menus = {eid: ("live", "main") for eid in EVENTS[:2]}
    samples = {a.key: 0.7, b.key: 0.2}
    choices, reasons = choose_joint_entries(cut, menus, (a, b, outside), samples)
    assert reasons == {"live": {"sample": 1}}
    assert choices[-1] == outside
    assert [r.edition_id for r in choices if r.interested] == [b.edition_id, outside.edition_id]
    refused = tuple(c.model_copy(update={"interested": False}) for c in (a, b, outside))
    choices, reasons = choose_joint_entries(cut, menus, refused, samples)
    assert reasons == {"live": {"none": 1}}
    assert not resolve_entry_portfolio(cut, choices).applications


def _active(rows):
    return {eid: {r["player_id"] for r in rows if r["edition_id"] == eid and r["status"] != "withdrawn"}
            for eid in EVENTS}


def _joint_cutoff(tour):
    for week in range(1, 5):
        finish_due(tour, week)
        _next(tour, week+1)
    first, last = finish_due(tour, 5)
    assert "joint_entry_review" not in first
    review = last["joint_entry_review"]["live"]
    assert review.get("sample", 0) > 0 and not review.get("unresolved")
    print("Joint decision reasons", review, flush=True)
    return first, last


def _check_independent_choices(first, last):
    before = _active(first["portfolio_result"]["applications"])
    common = set.intersection(*before.values())
    after = _active(last["portfolio_result"]["applications"])
    assert len(common) >= 180 and not last["cutoff_attention"]
    assert sum(map(len, after.values())) == len(set.union(*after.values()))
    assert common <= set.union(*after.values())
    accepted = {eid: set(last["main_cutoff"][eid]["selected_main"]) for eid in EVENTS}
    assert all(len(accepted[eid]) == 28 and accepted[eid] <= after[eid] for eid in EVENTS)
    print("W5 common", len(common), "independent choices", list(map(len, after.values())), flush=True)
    return accepted


def _check_joint_draws(tour, cut, accepted):
    # A new eligible player may still join Q. Do not prescribe who can enter.
    allowed = {eid: {p["player_id"] for p in cut["players"]} for eid in EVENTS}
    proofs = _draw(tour, allowed)
    for eid, proof in zip(EVENTS, proofs, strict=True):
        raw = proof["draw_input"]
        assert set(raw["direct_main_player_ids"]) == accepted[eid]
        assert len(raw["main_seed_player_ids"]) == 8
    return proofs


@pytest.mark.smoke
def test_live_joint_decisions_without_rosters(tmp_path):
    request = _joint()
    assert "main_close_declines" not in request.model_dump_json()
    career = _create(tmp_path, request, players=320, entry_result="entry_portfolio_result.v2")
    members = career.opening["edition_package"]["editions"]
    assert [m["joint_entry"]["group_id"] for m in members] == ["live"]*3
    schedule = request.editions[0].source.schedule
    with career.serve() as tour:
        first, last = _joint_cutoff(tour)
        accepted = _check_independent_choices(first, last)
        cut = _next(tour, 6)
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == cut["tour_fingerprint"]
        proofs = _check_joint_draws(tour, cut, accepted)
        _next(tour, 9)
        finish_due(tour, 9)
        q = _play(tour, schedule.qualification)
        between = _next(tour, 10)
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == between["tour_fingerprint"]
        finish_due(tour, 10)
        main = _play(tour, schedule.main)
        for eid in reversed(EVENTS):
            _confirm(tour, eid)
        final = _next(tour, 11)
    rallies = _published(final, request, proofs, q, main, publication_ordinal=10)
    print("W11 three autonomous fields, 177 matches,", rallies, "rallies", flush=True)
    _replay_from_root(career, final)
