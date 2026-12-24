"""An explicitly synthetic historical Main and live W1+ compete in one L5 field."""
import pytest

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.tournaments.ordinary_opening_notice import SyntheticMainSlot
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_l5_bulletin import _with_notice
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, EVENT, SMALL, _check_lineages, _create, _play, _published_results, _request, _selection, _source,
)
from tests.domain.test_ordinary_edition_template import timing_template

pytestmark = pytest.mark.pr_critical


def _group(week, slot=1, count=3):
    return SyntheticMainSlot(week_ordinal=week, slot=slot, count=count)


def _item(*groups):
    timing = timing_template(
        revision=3, announcement_before_play_weeks=9, first_operation_before_play_weeks=8,
        main_open_before_play_weeks=8, main_duration_weeks=5, qualification_duration_weeks=2,
        final_commitment_before_play_weeks=2,
    )
    return _with_notice(_selection(_source(CLOCK, SMALL, week=7), timing_template=timing),
                        archived_main=groups)


@pytest.mark.parametrize("groups,error", [
    ((), "OPENING_LIVE_MAIN_REQUIRED"),
    ((_group(-3),), "OPENING_HISTORICAL_SLOT_ORDER"),
    ((_group(-1), _group(-2)), "OPENING_HISTORICAL_SLOT_ORDER"),
    ((_group(-2), _group(-2)), "OPENING_HISTORICAL_SLOT_ORDER"),
    ((_group(-1, 3),), "OPENING_ARCHIVED_MAIN_SCOPE"),
])
def test_bad_original_slots_fail_before_creation(groups, error):
    with pytest.raises(ValueError, match=error):
        compile_native_template_package(_request(_item(*groups)))


def _root_applicants(tour):
    listing, = tour.view()["entry_portfolio"]["edition_lists"]
    rows = listing["applications"]
    assert listing["edition_id"] == EVENT and len(rows) == 6
    assert all(set(r) == {"player_id", "origin", "status"} and r["origin"] == "main" for r in rows)
    return {r["player_id"] for r in rows}


def _through_draw(tour, original):
    slots = []
    for week in range(1, 6):
        rows = finish_due(tour, week)
        if week == 1:
            schedule = rows.pop(0)
            assert len(schedule["archived_main_fingerprint"]) == 64
        assert len(rows) == 2
        slots.extend(rows)
        tour.step("transition", f"open-w{week+1}")
        tour.save()
    assert all(EVENT not in row["rankings"] for row in slots[:4])
    assert len({row["rankings"][EVENT] for row in slots[4:]}) == 1
    decisions = [d for row in slots for d in row["resolution"]["slot"]["decisions"]]
    assert decisions and not original.intersection(d["player_id"] for d in decisions)
    confirmed = [a for a in slots[-1]["portfolio_result"]["applications"] if a["status"] == "confirmed"]
    assert len({a["player_id"] for a in confirmed}) == len(confirmed)
    early = [a for a in confirmed if a["player_id"] in original]
    assert sorted(tuple(a["origin_position"]) for a in early) == [(-2, 1)] * 3 + [(-1, 2)] * 3
    assert len(confirmed) > len(early)
    due = tour.view()["pending_auto_entry"]
    assert due["stage"] == "draw"
    result = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
    field = result["approved_field"]
    main = field["direct_main_player_ids"]
    qualification = field["qualification_player_ids"]
    assert len(main) == 4 and len(qualification) == 8
    selected = set(main + qualification)
    assert len(selected) == 12 and selected & original and selected - original
    draw = result["draw"]
    assert len(draw["main"]["bye_slot_indexes"]) == len(draw["qualification_sections"]) == 2
    print(f"W52 confirmed={len(confirmed)} archived={len(early)} archived_in_draw={len(selected & original)}",
          flush=True)
    return tour.save(), (field, draw["main"], draw["qualification_sections"])


def test_native_mixed_origins_fork_play_and_restart(tmp_path):
    item = _item(_group(-2), _group(-1, 2))
    request = _request(item)
    assert request.publication_for(item) == entry_position(CLOCK, 2)
    career = _create(tmp_path, request)
    with career.serve() as tour:
        original = _root_applicants(tour)
    branch = "carry-w1"
    career.fork(branch=branch, revision="carry-root")
    with career.serve(branch=branch) as tour:
        assert _root_applicants(tour) == original
        alternate, expected = _through_draw(tour, original)
    assert career.audit(branch=branch)["head"] == alternate["saved_head_revision_id"]
    with career.serve() as tour:
        draw, actual = _through_draw(tour, original)
        assert actual == expected
        tour.step("transition", "open-q")
        tour.save()
        _play(tour, item.source.schedule.qualification)
        tour.step("transition", "open-main")
        middle = tour.save()
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == middle["saved_head_revision_id"]
        rounds = _play(tour, item.source.schedule.main)
        tour.step("confirm-result", "confirm-open", edition_id=EVENT)
        tour.save()
        tour.step("transition", "publish-open")
        published = tour.save()
    rallies = _published_results(published, rounds)
    _check_lineages(career, draw, published, request, notice_cuts=[[0, [EVENT]], [2, [EVENT]], [7, [EVENT]]])
    print(f"W52 mixed origins matches=11 rallies={rallies} replay=3 restore=2 fork=2 saved_log_checks=22")
