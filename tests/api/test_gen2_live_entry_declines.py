"""Simultaneous live decisions on synthetic lists, before any acceptance."""
from itertools import combinations

import pytest
from pydantic import ValidationError

from beta_engine.domain.tournaments.entry_portfolio import (
    EntryOpening, EntryPreference, FrozenEntryPortfolio, PortfolioApplication, resolve_entry_portfolio,
)
from beta_engine.experiment_gen2.native_creation import _prepare, _read_edition_document
from beta_engine.experiment_gen2.native_entry_declines import MainCloseDeclines, apply_declines
from beta_engine.experiment_gen2.native_entry_portfolio import CONCRETE_AVAILABILITY
from beta_engine.experiment_gen2.ordinary_template_package import (
    compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_ordinary_template_best_n import _replay_from_root
from tests.api.test_gen2_ordinary_template_concurrent_opening import EVENTS, SHAPE, _published
from tests.api.test_gen2_ordinary_template_package import SMALL, _request, _selection
from tests.api.test_gen2_ordinary_template_prior_publication import _generation
from tests.api.test_gen2_rolling_w52_publications import (
    CLOCK, SHORT, _confirm, _create, _editions, _live, _next, _pair, _play, _source, finish_due,
)

PLAYERS = 256


def _plan(ids):
    return MainCloseDeclines(schema_version="synthetic_main_close_declines.v1", player_ids=ids)


def _cluster(named):
    base = _pair(SHORT, 8)[0].editions[1]
    items = []
    for eid in EVENTS:
        item = _live(_source(CLOCK, SHAPE, event=eid, week=9), base)
        profile = item.profile.model_copy(update={"site_id": eid, "main_close_declines": named.get(eid)})
        items.append(item.model_copy(update={"profile": profile}))
    return _request(*items).model_copy(update={"availability_policy": CONCRETE_AVAILABILITY})


@pytest.mark.pr_critical
@pytest.mark.parametrize("ids", [(), ("a", "a"), ("b", "a"), (" ",), ("a ",)])
def test_declines_require_canonical_identity(ids):
    with pytest.raises(ValidationError):
        _plan(ids)


@pytest.mark.pr_critical
def test_declines_are_bound_at_preview():
    old = _cluster({})
    document = compile_native_template_package(old)
    assert "main_close_declines" not in document.model_dump_json()
    changed = _cluster({EVENTS[0]: _plan(("unknown",))})
    new = compile_native_template_package(changed)
    assert new.source_fingerprint != document.source_fingerprint
    with pytest.raises(ValueError):
        verify_native_template_package(old, new)
    with pytest.raises(ValueError, match="MAIN_DECLINES_UNKNOWN_PLAYER"):
        _prepare("Synthetic native W52", CLOCK, _generation(PLAYERS), new)


def _choices():
    return tuple(EntryPreference(player_id="p", edition_id=eid, interested=True, score=1,
                                 evidence="f"*64) for eid in EVENTS)


def _menu(week, slot, *, window="main", applications=()):
    openings = tuple(EntryOpening(edition_id=eid, window=window, source_fingerprint="e"*64) for eid in EVENTS)
    return FrozenEntryPortfolio(
        run_id="run", branch_id="branch", week=week, slot=slot, eligible=tuple(c.key for c in _choices()),
        openings=openings, applications=applications,
    )


@pytest.mark.pr_critical
def test_last_slot_is_simultaneous_and_protects_locks():
    doc = compile_native_template_package(_cluster(dict.fromkeys(EVENTS, _plan(("p",)))))
    pilot = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope)
    active = tuple((item, "main") for item in pilot.editions)
    week = pilot.editions[0].dates()["main_close"]
    early = _menu(week, 1)
    assert apply_declines(active, early, _choices()) == _choices()
    prior = tuple(PortfolioApplication(
        player_id="p", edition_id=eid, origin="main", priority=i, origin_position=early.position,
        application_id=eid, locked_through=(week.ordinal, 2) if i == 1 else None,
        status="confirmed" if i == 3 else "provisional",
    ) for i, eid in enumerate(EVENTS, 1))
    cut = _menu(week, 2, applications=prior)
    choices = apply_declines(active, cut, _choices())
    assert all(not c.interested for c in choices)
    result = resolve_entry_portfolio(cut, choices)
    reverse = apply_declines(tuple(reversed(active)), cut, tuple(reversed(_choices())))
    assert resolve_entry_portfolio(cut, reverse) == result
    assert [a.status for a in result.applications] == ["provisional", "withdrawn", "confirmed"]
    later = pilot.editions[0].dates()["final_commitment"]
    next_slot = _menu(later, 1, window="qualification", applications=result.applications)
    assert [c.interested for c in apply_declines(active, next_slot, _choices())] == [True, False, True]


@pytest.mark.pr_critical
def test_declines_are_local_and_do_not_force_acceptance():
    doc = compile_native_template_package(_cluster({EVENTS[0]: _plan(("p",))}))
    pilot = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope)
    active = tuple((item, "main") for item in pilot.editions)
    week = pilot.editions[0].dates()["main_close"]
    cut = _menu(week, 2)
    a, b, c = _choices()
    choices = (a, b.model_copy(update={"interested": False}), c)
    changed = apply_declines(active, cut, choices)
    assert changed[1:] == choices[1:]
    assert changed[0].key == a.key and changed[0].evidence != a.evidence
    assert [app.key for app in resolve_entry_portfolio(cut, changed).applications] == [c.key]
    sealed = cut.model_copy(update={"openings": tuple(
        o.model_copy(update={"field_frozen": True}) for o in cut.openings
    )})
    assert not resolve_entry_portfolio(sealed, changed).applications
    other = a.model_copy(update={"player_id": "another"})
    assert apply_declines(active, cut, (other,)) == (other,)


@pytest.mark.pr_critical
def test_declines_require_reviewed_live_availability():
    item = _selection(_source(CLOCK, SMALL))
    profile = item.profile.model_copy(update={"main_close_declines": _plan(("p",))})
    request = _request(item.model_copy(update={"profile": profile}))
    with pytest.raises(ValueError, match="MAIN_DECLINES_REQUIRE_LIVE_ORDINARY_FIELD"):
        compile_native_template_package(request)


@pytest.mark.pr_critical
@pytest.mark.parametrize("strip", [False, True])
def test_plain_field_refuses_mismatched_selection_before_creation(strip):
    item = _selection(_source(CLOCK, SMALL))
    profile = item.profile.model_copy(update={"main_close_declines": _plan(("p",))})
    request = _request(item).model_copy(update={"availability_policy": CONCRETE_AVAILABILITY})
    plain = compile_native_template_package(request)
    named = compile_native_template_package(request.model_copy(update={
        "editions": (item.model_copy(update={"profile": profile}),),
    }))
    entities, original = (plain, named) if strip else (named, plain)
    changed = original.model_copy(update={"entities": entities.entities})
    with pytest.raises(ValueError, match="NATIVE_TEMPLATE_PACKAGE_MISMATCH"):
        _prepare("Synthetic native W52", CLOCK, _generation(), changed)


def _request_with_choices():
    fixture, _ = _prepare("Synthetic native W52", CLOCK, _generation(PLAYERS), None)
    players = sorted(p.player_id for p in fixture.world.players)
    # Test inputs only. No ranking or eligibility information selects a venue.
    retained = {eid: set(players[n::3]) for n, eid in enumerate(EVENTS)}
    plans = {eid: _plan(tuple(sorted(set(players) - keep))) for eid, keep in retained.items()}
    return _cluster(plans), retained


def _cut(tour, retained):
    for week in range(1, 5):
        finish_due(tour, week)
        _next(tour, week+1)
    first, last = finish_due(tour, 5)
    before = first["portfolio_result"]["applications"]
    common = set.intersection(*({a["player_id"] for a in before if a["edition_id"] == eid
                                 and a["status"] == "provisional"} for eid in EVENTS))
    assert len(common) >= 180
    assert not last["cutoff_attention"]
    withdrawn = [a for a in last["portfolio_result"]["applications"] if a["status"] == "withdrawn"]
    assert len(withdrawn) >= len(common)*2
    for eid in EVENTS:
        selected = last["main_cutoff"][eid]["selected_main"]
        assert len(selected) == 28 and set(selected) <= retained[eid]
    print("W5 common", len(common), "withdrawn", len(withdrawn), flush=True)
    return _next(tour, 6)


def _draw(tour, retained):
    final = finish_due(tour, 6)[-1]
    assert not final["cutoff_attention"]
    fields = final["final_commitment_fields"]
    for eid in EVENTS:
        field = fields[eid]
        ids = set(field["selected_main"] + field["selected_qualification"])
        assert len(ids) == 60 and ids <= retained[eid]
    _next(tour, 7)
    finish_due(tour, 7)
    _next(tour, 8)
    finish_due(tour, 8)
    editions = _editions(tour.view())
    proofs = [editions[eid]["canonical_binding"] for eid in EVENTS]
    seats = []
    for eid, proof in zip(EVENTS, proofs, strict=True):
        draw = proof["draw_input"]
        direct, qualifying = set(draw["direct_main_player_ids"]), set(draw["qualification_player_ids"])
        assert direct == set(fields[eid]["selected_main"])
        assert qualifying == set(fields[eid]["selected_qualification"])
        seats.append(direct | qualifying)
    assert all(a.isdisjoint(b) for a, b in combinations(seats, 2))
    print("W8 three disjoint draws", [len(ids) for ids in seats], flush=True)
    return proofs


@pytest.mark.smoke
def test_three_live_fields_through_ranking_and_root_replay(tmp_path):
    request, retained = _request_with_choices()
    career = _create(tmp_path, request, players=PLAYERS, entry_result="entry_portfolio_result.v2")
    members = career.opening["edition_package"]["editions"]
    assert {m["edition_id"]: m["main_close_declines"]["count"] for m in members} == {
        eid: PLAYERS - len(kept) for eid, kept in retained.items()
    }
    schedule = request.editions[0].source.schedule
    with career.serve() as tour:
        cut = _cut(tour, retained)
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == cut["tour_fingerprint"]
        proofs = _draw(tour, retained)
        _next(tour, 9)
        finish_due(tour, 9)
        q = _play(tour, schedule.qualification)
        assert [len(group) for group in q] == [48, 24, 12]
        between = _next(tour, 10)
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == between["tour_fingerprint"]
        finish_due(tour, 10)
        main = _play(tour, schedule.main)
        assert [len(group) for group in main] == [48, 24, 12, 6, 3]
        for eid in reversed(EVENTS):
            _confirm(tour, eid)
        final = _next(tour, 11)
    rallies = _published(final, request, proofs, q, main, publication_ordinal=10)
    print("W11 three live fields, 177 matches,", rallies, "rallies", flush=True)
    _replay_from_root(career, final)
