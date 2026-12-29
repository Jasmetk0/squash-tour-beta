"""Independent synthetic lists for simultaneous W1 qualification and W2 Main."""
from functools import lru_cache

import pytest

from beta_engine.domain.tournaments.ordinary_opening_notice import OpeningNoticeSource, SyntheticEntrySlot
from beta_engine.domain.tournaments.prestart_entry import Standing
from beta_engine.experiment_gen2.native_creation import _prepare
from beta_engine.experiment_gen2.native_entry_portfolio import CONCRETE_AVAILABILITY
from beta_engine.experiment_gen2.ordinary_template_package import (
    compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_ordinary_template_best_n import _assert_best_fifteen_by_edition
from tests.api.test_gen2_ordinary_template_full_fields import _check_awards
from tests.api.test_gen2_ordinary_template_opening_parallel_draws import _recover
from tests.api.test_gen2_ordinary_template_package import CLOCK, _create, _play
from tests.api.test_gen2_ordinary_template_prior_publication import _generation
from tests.api.test_gen2_ordinary_template_seed_execution import _assert_seed_binding
from tests.api.test_gen2_ordinary_template_w1_draw import _closed, _step

SHAPE = (32, 28, 0, 4, 8, 8, 8, 32, 8)
EVENTS = ("synthetic-east", "synthetic-north", "synthetic-west")
POPULATION = 512


@lru_cache(maxsize=1)
def _entrants():
    fixture, _ = _prepare("Synthetic native W52", CLOCK, _generation(POPULATION), None)
    # Pick mature generated identities for a stable fixture. Eligibility is
    # established again from dated professional evidence in the actual Run.
    players = sorted(p.player_id for p in fixture.world.players if p.age_weeks_at_season_start >= 25*52)
    assert len(players) >= 180
    return tuple(players[:180])


def _named(groups, players):
    start = 0
    slots = []
    for group in groups:
        end = start + group.count
        slots.append(group.model_copy(update={"player_ids": tuple(sorted(players[start:end]))}))
        start = end
    assert start == len(players)
    return tuple(slots)


def _member(event, players, table):
    base = _closed(players[:8], version=7, effective=-2, play=1, shape=SHAPE, event=event,
                   with_wc=False, format_revision=4, decisions=("retain",)*44)
    item, = base.editions
    item = item.model_copy(update={"profile": item.profile.model_copy(update={"site_id": event})})
    old = item.opening_notice
    first, last = old.archived_qualification
    groups = first, last.model_copy(update={"count": 20})
    notice = old.model_copy(update={
        "schema_version": "synthetic_opening_notice.v8",
        "selection_fingerprint": item.notice_target,
        "prior": old.prior.model_copy(update={"rows": table}),
        "archived_main": _named(old.archived_main, players[:28]),
        "archived_qualification": _named(groups, players[28:]),
        "commitment": old.commitment.model_copy(update={"decisions": ("retain",)*60}),
    })
    return base.model_copy(update={"editions": (item.model_copy(update={"opening_notice": notice}),)})


def _slate(*, conflict=False):
    # All three events read the same earlier table. Distribute by synthetic
    # identity, independently of the rankings and the order of the draws.
    players = _entrants()
    table = tuple(Standing(player_id=pid, rank=i, points=181-i)
                  for i, pid in enumerate(reversed(players), 1))
    fields = [players[n::3] for n in range(3)]
    if conflict:
        fields[2] = (*fields[2][:-1], fields[0][-1])
    packages = [_member(event, field, table) for event, field in zip(EVENTS, fields, strict=True)]
    return packages[0].model_copy(update={
        "editions": tuple(p.editions[0] for p in packages), "availability_policy": CONCRETE_AVAILABILITY,
    })


@pytest.mark.pr_critical
@pytest.mark.parametrize("ids, reason", [
    (("a",), "COUNT"), (("a", " "), "COUNT"), (("b", "a"), "ORDER"), (("a", "a"), "ORDER"),
])
def test_named_slot_requires_complete_canonical_ids(ids, reason):
    with pytest.raises(ValueError, match="OPENING_SLOT_ROSTER_"+reason):
        SyntheticEntrySlot(week_ordinal=-1, slot=1, count=2, player_ids=ids)


@pytest.mark.pr_critical
def test_existing_notice_cannot_opt_in_silently():
    old, = _closed(version=7, effective=-2, play=1).editions
    notice = old.opening_notice
    original = notice.model_dump(mode="json")
    assert all("player_ids" not in row for row in original["archived_main"])
    with pytest.raises(ValueError, match="OPENING_SLOT_ROSTER_VERSION"):
        OpeningNoticeSource.model_validate_json(notice.model_copy(update={
            "schema_version": "synthetic_opening_notice.v8",
        }).model_dump_json())
    slots = notice.archived_main
    changed = slots[0].model_copy(update={"player_ids": ("a", "b", "c")})
    with pytest.raises(ValueError, match="OPENING_SLOT_ROSTER_VERSION"):
        OpeningNoticeSource.model_validate_json(notice.model_copy(update={
            "archived_main": (changed, *slots[1:]),
        }).model_dump_json())


def _replace_first_q(item, player):
    notice = item.opening_notice
    first, last = notice.archived_qualification
    ids = tuple(sorted((player, *first.player_ids[1:])))
    updated = first.model_copy(update={"player_ids": ids})
    return notice.model_copy(update={"archived_qualification": (updated, last)})


@pytest.mark.smoke
def test_duplicate_and_foreign_applicants_fail_before_creation():
    request = _slate()
    early, *later = request.editions
    duplicate = _replace_first_q(early, early.opening_notice.archived_main[0].player_ids[0])
    with pytest.raises(ValueError, match="OPENING_SLOT_ROSTER_DUPLICATE"):
        OpeningNoticeSource.model_validate_json(duplicate.model_dump_json())
    unknown = _replace_first_q(early, "synthetic-foreign-applicant")
    changed = early.model_copy(update={"opening_notice": unknown})
    forged = request.model_copy(update={"editions": (changed, *later)})
    with pytest.raises(ValueError, match="OPENING_SLOT_ROSTER_INELIGIBLE"):
        _prepare("Synthetic native W52", CLOCK, _generation(POPULATION), compile_native_template_package(forged))


@pytest.mark.smoke
def test_named_slates_still_refuse_an_actual_shared_player():
    request = _slate()
    confirmed = compile_native_template_package(request)
    conflict = _slate(conflict=True)
    other = compile_native_template_package(conflict)
    assert confirmed.source_fingerprint != other.source_fingerprint
    with pytest.raises(ValueError, match="NATIVE_TEMPLATE_PACKAGE_MISMATCH"):
        verify_native_template_package(conflict, confirmed)
    with pytest.raises(ValueError, match="Unresolved player commitments"):
        _prepare("Synthetic native W52", CLOCK, _generation(POPULATION), other)


def _extra_application(request, shared, decision):
    target, *other = request.editions
    notice = target.opening_notice
    first, last = notice.archived_qualification
    ids = tuple(sorted((*last.player_ids, shared)))
    updated = last.model_copy(update={"count": len(ids), "player_ids": ids})
    prefix = notice.commitment.decisions[:-last.count]
    choices = tuple(decision if pid == shared else "retain" for pid in ids)
    changed = notice.model_copy(update={
        "archived_qualification": (first, updated),
        "commitment": notice.commitment.model_copy(update={"decisions": prefix + choices}),
    })
    return request.model_copy(update={"editions": (target.model_copy(update={"opening_notice": changed}), *other)})


@pytest.mark.smoke
def test_same_applicant_withdraws_only_the_conflicting_qualification():
    original = _slate()
    shared = _entrants()[-1]  # highest-ranked Q player in the third field
    retained = compile_native_template_package(_extra_application(original, shared, "retain"))
    released = compile_native_template_package(_extra_application(original, shared, "withdraw"))
    assert retained.source_fingerprint != released.source_fingerprint
    with pytest.raises(ValueError, match="Unresolved player commitments"):
        _prepare("Synthetic native W52", CLOCK, _generation(POPULATION), retained)
    _, facts = _prepare("Synthetic native W52", CLOCK, _generation(POPULATION), released)
    assert "prestart_commitment_review" not in facts
    for index, event in enumerate(EVENTS):
        field = facts["prestart_draws"][event]["draw_input"]
        qualifiers = field["qualification_player_ids"]
        assert len(qualifiers) == 32
        assert set(qualifiers) == set(_entrants()[index::3][28:])
        assert (shared in qualifiers) == (index == 2)


def _adopt(tour, request, sources):
    schedule = _step(tour, "schedule")
    assert set(schedule["prestart_draws"]) == set(EVENTS)
    for event in EVENTS:
        adopted = _step(tour, "adopt-draw")
        assert adopted["edition_id"] == event and not adopted["commitment_review"]
        assert adopted["original_draw_fingerprint"] == schedule["prestart_draws"][event]
    proofs = {e["edition"]["edition_id"]: e["canonical_binding"] for e in tour.view()["state"]["editions"]}
    for index, item in enumerate(request.editions):
        event = item.source.edition_id
        proof = proofs[event]
        raw = proof["draw_input"]
        assert raw == sources[event]["draw_input"]
        _assert_seed_binding(item, proof, sources[event]["draw"])
        players = _entrants()[index::3]
        assert set(raw["direct_main_player_ids"]) == set(players[:28])
        assert set(raw["qualification_player_ids"]) == set(players[28:])
        assert raw["main_seed_player_ids"] == list(reversed(players[20:28]))
    return tuple(proofs[event] for event in EVENTS)


def _check_edition_awards(final, proofs, q, main):
    rallies = 0
    for event, proof in zip(EVENTS, proofs, strict=True):
        evidence = final["edition_evidence"][event]
        matches = evidence["matches"]
        ids = {m["match_id"] for m in matches}
        assert len(ids) == len(matches) == 59
        rounds = [ids.intersection(group) for group in q + main]
        assert [len(r) for r in rounds] == [16, 8, 4, 16, 8, 4, 2, 1]
        _check_awards(proof, rounds[:3], rounds[3:], matches, evidence["results"])
        rallies += sum(m["rally_count"] for m in matches)
    return rallies


def _published(final, request, proofs, q, main, *, publication_ordinal=2):
    all_ids = {mid for group in q + main for mid in group}
    assert len(all_ids) == 177
    rallies = _check_edition_awards(final, proofs, q, main)
    dated = [(publication_ordinal, e) for e in request.editions]
    _, counted = _assert_best_fifteen_by_edition(final, dated, all_ids, CLOCK, publication_ordinal)
    assert counted == set(EVENTS)
    return rallies


@pytest.mark.smoke
def test_three_simultaneous_fields_survive_reopen_publication_and_replay(tmp_path):
    request = _slate()
    career = _create(tmp_path, request, players=POPULATION)
    assert "prestart_commitment_review" not in career.opening
    plan = request.editions[0].source.schedule
    with career.serve() as tour:
        proofs = _adopt(tour, request, career.opening["prestart_draws"])
        q = _play(tour, plan.qualification)
        assert [len(group) for group in q] == [48, 24, 12]
        tour.step("transition", "enter-main")
        between = tour.save()
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == between["tour_fingerprint"]
        main = _play(tour, plan.main)
        assert [len(group) for group in main] == [48, 24, 12, 6, 3]
        for eid in reversed(EVENTS):
            tour.step("confirm-result", f"confirm-{eid}", edition_id=eid)
            tour.save()
        tour.step("transition", "publish-all")
        final = tour.save()
    rallies = _published(final, request, proofs, q, main)
    _recover(career, request, proofs, between, final, notice_cuts=[[i, list(EVENTS)] for i in range(3)])
    print(f"Three joint draws, 177 matches, {rallies} rallies, W3 ranking, two root audits")


def _opening_pages(view):
    lists = view["entry_portfolio"]["edition_lists"]
    return {row["edition_id"]: row["applications"] for row in lists if row["edition_id"] in EVENTS}


def _verify_live_slots(tour, before, later):
    for _ in range(2):
        result = _step(tour, "decide")["portfolio_result"]
        assert not result["closed"]
        apps = result["applications"]
        for event in EVENTS:
            assert sum(a["edition_id"] == event and a["status"] == "confirmed" for a in apps) == 60
        assert any(a["edition_id"] == later for a in apps)
        assert _opening_pages(tour.view()) == before


@pytest.mark.smoke
def test_three_archived_draws_close_independently_of_live_applications(tmp_path):
    from tests.api.test_gen2_native_entry_portfolio import finish_due
    from tests.api.test_gen2_ordinary_template_l5_bulletin import _with_notice
    from tests.api.test_gen2_ordinary_template_package import _selection, _source
    from tests.api.test_gen2_ordinary_template_w1_play import _cold_pages

    early = _slate()
    first = early.editions[0]
    later = "synthetic-z"
    source = _source(CLOCK, SHAPE, event=later, week=6)
    item = _with_notice(_selection(source, SHAPE, format_template=first.components.format_template))
    request = early.model_copy(update={"editions": (*early.editions, item)})
    career = _create(tmp_path, request, players=POPULATION, entry_result="entry_portfolio_result.v2")
    with career.serve() as tour:
        before = _opening_pages(tour.view())
        assert set(before) == set(EVENTS)
        proofs = _adopt(tour, early, career.opening["prestart_draws"])
        _verify_live_slots(tour, before, later)
        q = _play(tour, first.source.schedule.qualification)
        assert [len(r) for r in q] == [48, 24, 12]
        tour.step("transition", "enter-w2")
        tour.save()
        cut, second = finish_due(tour, 2)
        closed = cut["portfolio_result"]["closed"]
        assert len(closed) == len(EVENTS)
        assert {r["edition_id"]: r["applications"] for r in closed} == dict.fromkeys(EVENTS, 60)
        assert not second["portfolio_result"]["closed"]
        apps = second["portfolio_result"]["applications"]
        assert {a["edition_id"] for a in apps} == {later}
        final = tour.view()
    with career.serve() as tour:
        view = tour.view()
        assert view["tour_fingerprint"] == final["tour_fingerprint"]
        assert _opening_pages(view) == before
        saved = {r["edition"]["edition_id"]: r["canonical_binding"] for r in view["state"]["editions"]}
        assert saved == dict(zip(EVENTS, proofs, strict=True))
    assert career.audit()["head"] == view["saved_head_revision_id"]
    _cold_pages(career, request, view, live=(later,))
    print(f"W2 closed three lists of 60 after 84 matches, {len(apps)} live applications preserved")
