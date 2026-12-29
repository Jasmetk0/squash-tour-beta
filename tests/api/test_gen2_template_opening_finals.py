"""Synthetic W52. A real opening commitment and a later reserved Finals share one schedule."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt
from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import CHRONOLOGICAL_ORDER
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_ordinary_template_finals import MIXED, _mixed, _play_finals, _qualify_finals, _spec
from tests.api.test_gen2_ordinary_template_full_fields import _published
from tests.api.test_gen2_ordinary_template_l5_bulletin import _opening as _bulletin
from tests.api.test_gen2_ordinary_template_package import EVENT, _create, _inspect, _play
from tests.api.test_gen2_ordinary_template_seed_execution import OPEN28, _assert_seed_binding
from tests.api.test_gen2_ordinary_template_w1_draw import _closed, _players, _step
from tests.api.test_gen2_ordinary_template_w1_play import _opening


def _request(prior_draw):
    base = _opening() if prior_draw else _closed(_players())
    return base.model_copy(update={"schema_version": MIXED, "finals": (_spec(EVENT, 0, 11),)})


def _pilot(request):
    document = compile_native_template_package(request)
    return _read_edition_document(document.entities, request.calendar, document.explicit_scope)


@pytest.mark.pr_critical
@pytest.mark.parametrize("prior_draw", [False, True])
def test_joint_schedule_is_owned_by_the_chronological_finals(prior_draw):
    request = _request(prior_draw)
    spec, = request.finals
    pilot = _pilot(request)
    assert pilot.chronological_closure
    assert [s.edition_id for s in pilot.schedule_sources()] == [EVENT, spec.edition_id]
    assert pilot.schedule_week == 0
    assert pilot.editions[0].opening_notice == request.editions[0].opening_notice
    old = spec.model_copy(update={"portfolio_order_policy": None})
    with pytest.raises(ValueError, match="chronological"):
        _pilot(request.model_copy(update={"finals": (old,)}))


def _two_season_schedule():
    selection = _mixed(second=True)
    pilot = _pilot(selection.model_copy(update={"editions": (_bulletin(), selection.editions[1])}))
    source, later = pilot.editions
    first, second = pilot.all_finals
    ids = [first.edition_id, later.edition_id, second.edition_id]
    key = portfolio.key(0, "schedule")
    intent = portfolio.PortfolioCommand(stage="schedule", ordinal=1)
    command = {"command_id": key, "action": "resolve-live-entry", "expected_saved_head": "root",
               "data": intent.model_dump(mode="json")}
    receipt = SimpleNamespace(command_id=key, request={"command": command, "explicit_confirmation": True})
    state = SimpleNamespace(week=entry_position(selection.calendar, 0), receipts=[receipt])
    rt = SimpleNamespace(
        run_id="run", branch_id="branch", state=state, signed=state,
        closed={"tour.editions": SimpleNamespace(base=0)},
        has_history_receipt=lambda _: False,
        iter_history_receipts=lambda ids: (r for r in state.receipts if r.command_id in ids),
    )
    receipt.result = {"entry": {
        "portfolio": pilot.fingerprint, "stage": "schedule", "week": 0, "ordinal": 1,
        "opening_notices": [source.bound_notice(rt).model_dump(mode="json")],
        "finals_reservation_fingerprints": {f.edition_id: f.fingerprint for f in pilot.all_finals},
        "portfolio_order_policy": CHRONOLOGICAL_ORDER, "scheduled_edition_ids": ids,
    }}
    active = tuple(SimpleNamespace(edition=SimpleNamespace(edition_id=eid)) for eid in ids)
    return rt, pilot, receipt, active


@pytest.mark.pr_critical
def test_joint_schedule_binds_both_finals_and_excludes_the_notice_from_planned_rows():
    rt, pilot, receipt, active = _two_season_schedule()
    assert portfolio.verify_opening_notices(rt, pilot, pilot.fingerprint) == {EVENT}
    entry = receipt.result["entry"]
    for changed in (
        {"scheduled_edition_ids": [EVENT, *entry["scheduled_edition_ids"]]},
        {"scheduled_edition_ids": list(reversed(entry["scheduled_edition_ids"]))},
        {"portfolio_order_policy": None},
        {"finals_reservation_fingerprints": {pilot.all_finals[0].edition_id: pilot.all_finals[0].fingerprint}},
        {"finals_reservation_fingerprint": pilot.all_finals[0].fingerprint},
        {"opening_notices": []},
    ):
        receipt.result["entry"] = {**entry, **changed}
        with pytest.raises(G2IntegrityError, match="Opening notice"):
            portfolio.verify_opening_notices(rt, pilot, pilot.fingerprint)
    receipt.result["entry"] = entry
    adopted = SimpleNamespace(edition=SimpleNamespace(edition_id=EVENT))
    assert portfolio._insert_opening(pilot, active, adopted) == (adopted, *active)
    foreign = deepcopy(adopted)
    foreign.edition.edition_id = "foreign"
    for broken in ((adopted, *active), active[::-1], (*active, foreign), (*active, active[-1])):
        with pytest.raises(G2IntegrityError):
            portfolio._insert_opening(pilot, broken, adopted)


@pytest.mark.pr_critical
def test_only_the_pending_opening_can_be_absent_and_only_through_its_draw_week():
    rt, pilot, _, active = _two_season_schedule()
    draw = pilot.editions[0].draw_week
    for ordinal in range(draw.ordinal + 1):
        rt.state.week = entry_position(draw.calendar, ordinal)
        assert portfolio.archived_authorities(rt, pilot, active) == active
    for broken in (active[1:], (active[0], active[2]), active[::-1]):
        with pytest.raises(G2IntegrityError):
            portfolio.archived_authorities(rt, pilot, broken)
    rt.has_history_receipt = lambda _: True
    with pytest.raises(G2IntegrityError, match="exact Saved history"):
        portfolio.archived_authorities(rt, pilot, active)
    rt.has_history_receipt = lambda _: False
    rt.state.week = entry_position(draw.calendar, draw.ordinal + 1)
    with pytest.raises(G2IntegrityError, match="exact Saved history"):
        portfolio.archived_authorities(rt, pilot, active)


def _draw_receipt(pilot, source):
    week = source.draw_week.ordinal
    key = portfolio.key(week, "draw", edition_id=source.edition_id)
    intent = portfolio.PortfolioCommand(stage="draw", ordinal=1, edition_id=source.edition_id)
    command = {"command_id": key, "action": "resolve-live-entry", "expected_saved_head": "root",
               "data": intent.model_dump(mode="json")}
    return CalendarTourReceipt(
        command_id=key, request={"command": command, "explicit_confirmation": True},
        result={"entry": {"portfolio": pilot.fingerprint, "stage": "draw", "week": week, "ordinal": 1,
                          "edition_id": source.edition_id, "outcome": "insufficient_applications"}},
    )


@pytest.mark.pr_critical
def test_absent_opening_requires_the_confirmed_cancellation_for_its_exact_slot():
    rt, pilot, schedule, active = _two_season_schedule()
    source = pilot.editions[0]
    draw = _draw_receipt(pilot, source)
    rt.state.week = source.draw_week
    rt.state.receipts.append(draw)
    assert portfolio.archived_authorities(rt, pilot, active) == active
    for changed in ({"edition_id": "foreign"}, {"stage": "adopt-draw"}, {"ordinal": True}, {"week": 0}):
        broken = deepcopy(draw)
        broken.result["entry"].update(changed)
        rt.state.receipts = [schedule, broken]
        with pytest.raises(G2IntegrityError, match="cancellation"):
            portfolio.archived_authorities(rt, pilot, active)
    for invalid in (False, 1):
        broken = deepcopy(draw)
        broken.request["explicit_confirmation"] = invalid
        rt.state.receipts = [schedule, broken]
        with pytest.raises(G2IntegrityError, match="cancellation"):
            portfolio.archived_authorities(rt, pilot, active)
    prior = _pilot(_request(True))
    from beta_engine.experiment_gen2.native_finals_admission import _is_verified_cancelled_draw_receipt

    original, = prior.editions
    denied = _draw_receipt(prior, original)
    assert not _is_verified_cancelled_draw_receipt(
        denied, draw_id=denied.command_id, source=original, portfolio_fingerprint=prior.fingerprint,
    )


def _draw(tour, request, prior_draw, schedule):
    item, = request.editions
    spec, = request.finals
    assert schedule["portfolio_order_policy"] == CHRONOLOGICAL_ORDER
    assert schedule["scheduled_edition_ids"] == [spec.edition_id]
    assert schedule["finals_reservation_fingerprint"] == spec.fingerprint
    view = tour.view()
    assert [row["edition_id"] for row in view["entry_portfolio"]["edition_lists"]] == [EVENT]
    assert [row["edition"]["edition_id"] for row in view["state"]["editions"]] == [spec.edition_id]
    due = view["pending_auto_entry"]
    assert due["stage"] == ("adopt-draw" if prior_draw else "draw")
    receipt = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
    if prior_draw:
        assert receipt["entry"]["original_draw_fingerprint"] == schedule["prestart_draws"][EVENT]
    drawn = tour.save()
    first, reserved = drawn["state"]["editions"]
    assert first["edition"]["edition_id"] == EVENT and reserved == view["state"]["editions"][0]
    binding = first["canonical_binding"]
    _assert_seed_binding(item, binding, receipt["draw"])
    inputs = binding["draw_input"]
    assert len(inputs["wild_card_player_ids"]) == 3 and len(inputs["qualification_wild_card_player_ids"]) == 2
    assert inputs["ranking_snapshot_fingerprint"] == schedule["final_commitment_fields"][EVENT]["ranking"]
    return binding, drawn


def _advance(tour, label):
    tour.step("transition", label)
    return tour.save()


def _play_opening(career, request, prior_draw):
    rounds = request.editions[0].source.schedule
    with career.serve() as tour:
        assert not tour.view()["state"]["editions"]
        schedule = _step(tour, "schedule")
        scheduled = tour.view()
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == scheduled["saved_head_revision_id"]
        binding, drawn = _draw(tour, request, prior_draw, schedule)
        if not prior_draw:
            _advance(tour, "start-q")
        q = _play(tour, rounds.qualification)
        assert [len(r) for r in q] == [8, 4]
        middle = _advance(tour, "start-main")
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == middle["saved_head_revision_id"]
        main = _play(tour, rounds.main)
        tour.step("confirm-result", "confirm-open", edition_id=EVENT)
        tour.save()
        published = _advance(tour, "publish-open")
        rallies = _published(published, OPEN28, q, main, binding)
        for week in range(published["state"]["week"]["week"] + 1, 12):
            published = _advance(tour, f"wait-w{week}")
    return schedule, scheduled, binding, drawn, published, rallies


@pytest.mark.smoke
@pytest.mark.parametrize("prior_draw", [False, True], ids=["w1-draw", "adopt-prior-draw"])
def test_w52_opening_feeds_finals_and_restores_before_the_draw(tmp_path, prior_draw):
    request = _request(prior_draw)
    spec, = request.finals
    career = _create(tmp_path, request, players=96)
    schedule, scheduled, binding, drawn, cut, rallies = _play_opening(career, request, prior_draw)
    with career.serve() as tour:
        approved = _qualify_finals(tour, spec, cut, eligible_results=40)
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == approved["saved_head_revision_id"]
        finals_matches, published = _play_finals(tour, spec)
    assert len(set(finals_matches) | {m["match_id"] for m in cut["edition_evidence"][EVENT]["matches"]}) == 54
    branch = "opening-before-draw"
    career.fork(branch=branch, revision="fork-before-restore")
    with career.serve(branch=branch) as tour:
        tour.restore(scheduled["saved_head_revision_id"])
    with career.serve(branch=branch) as tour:
        assert tour.view()["tour_fingerprint"] == scheduled["tour_fingerprint"]
        restored, after = _draw(tour, request, prior_draw, schedule)
        assert restored["draw_input"] == binding["draw_input"]
        assert after["state"]["editions"][0]["draw"] == drawn["state"]["editions"][0]["draw"]
    assert career.audit(branch=branch)["head"] == after["saved_head_revision_id"]
    audit = career.audit()
    assert audit["anchor"] == "not-used" and audit["head"] == published["saved_head_revision_id"]
    formats = tuple((mid, spec.group_best_of if i < 12 else spec.knockout_best_of)
                    for i, mid in enumerate(finals_matches))
    _inspect(career, career.source, request, published, binding, group_formats=formats,
             notice_cuts=[[0, [EVENT]], [1, [EVENT]], [2, [EVENT]]])
    print("Synthetic W52 opening", prior_draw, "ordinary rallies", rallies, "matches", 54, "audit", audit["steps"])
