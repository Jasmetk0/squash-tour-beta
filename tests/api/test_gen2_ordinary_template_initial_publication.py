"""An explicit W1 publication is an actual Saved snapshot, never a Week 0 fallback."""
import json
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import _snapshot
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_carry import _group, _root_applicants
from tests.api.test_gen2_ordinary_template_l5_bulletin import _with_notice
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, EVENT, SMALL, _play_template_career, _request, _selection, _source, timing_template,
)

pytestmark = pytest.mark.pr_critical


def _initial(offset=4):
    explicit = {} if offset is None else {
        "ranking_reference_rule": "single-explicit-publication.v1",
        "main_ranking_publication_before_play_weeks": offset,
    }
    template = timing_template(
        revision=4, announcement_before_play_weeks=7, first_operation_before_play_weeks=5,
        main_open_before_play_weeks=5, final_commitment_before_play_weeks=3, **explicit,
    )
    item = _selection(_source(CLOCK, SMALL, week=5), timing_template=template)
    return _with_notice(item, archived_main=(_group(-1, count=6),))


def _spec(item):
    doc = compile_native_template_package(_request(item))
    spec, = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope).editions
    return spec


def test_initial_publication_is_explicit_and_unavailable_before_w1():
    spec = _spec(_initial())
    w1 = entry_position(CLOCK, 0)
    assert spec.opening_notice.timing.schema_version == "opening_main_timing.v3"
    assert spec.entry_timing.ranking_publication_override == w1
    assert spec.dates()["ranking_source"] == "explicit_publication_override"
    assert spec.dates()["default_ranking_completed_week"] is None
    assert spec.dates()["main_close"] == spec.dates()["ranking_publication_week"] == w1
    notice = spec.bound_notice(SimpleNamespace(run_id="test-run", branch_id="test-branch"))
    assert notice.public_at(entry_position(CLOCK, -1), play=spec.first_play)["ranking"] is None
    with pytest.raises(ValueError, match="requires its exact Official ranking"):
        _snapshot(None, spec, verified_rankings={})
    later = SimpleNamespace(week=SimpleNamespace(season_index=0, week=2))
    with pytest.raises(ValueError, match="requires its exact Official ranking"):
        _snapshot(None, spec, verified_rankings={0: later})
    with pytest.raises(ValueError, match="ENTRY_LIVE_COMPLETED_WEEK_REQUIRED"):
        _spec(_initial(None))


@pytest.mark.parametrize("offset", [3, 5])
def test_initial_publication_refuses_later_or_pre_run_reference(offset):
    with pytest.raises(ValueError, match="OPENING_STANDARD_LIVE_REFERENCE_REQUIRED"):
        _initial(offset)


def test_wrong_timing_version_cannot_authorize_initial_publication():
    item = _initial()
    source = item.opening_notice
    old = source.timing.model_copy(update={"schema_version": "opening_main_timing.v2"})
    with pytest.raises(ValueError, match="OPENING_NOTICE_TIMING_MISMATCH"):
        _spec(item.model_copy(update={"opening_notice": source.model_copy(update={"timing": old})}))


def test_v3_cannot_relabel_an_ordinary_later_cut():
    timing = _initial().opening_notice.timing.model_copy(update={"main_duration_weeks": 3})
    with pytest.raises(ValueError, match="OPENING_INITIAL_PUBLICATION_SCOPE"):
        timing.resolve(entry_position(CLOCK, 4))


def _play_opening_slots(tour):
    schedule, *slots = finish_due(tour, 1)
    assert schedule["archived_main_fingerprint"]
    assert len(slots) == 2
    for week in (2, 3, 4):
        tour.step("transition", f"open-w{week}")
        tour.save()
        if week < 4:
            slots.extend(finish_due(tour, week))
    return slots


def _check_original_applicants(slots, original):
    rows = slots[-1]["portfolio_result"]["applications"]
    earlier = [a for a in rows if a["player_id"] in original]
    assert len(earlier) == 6 and all(a["origin_position"] == [-1, 1] for a in earlier)
    assert all(a["status"] == "confirmed" for a in earlier)


def _opening_decisions(tour):
    original = _root_applicants(tour)
    raw, = tour.view()["state"]["rankings"]
    snapshot = CalendarOfficialRankingSnapshot.model_validate_json(json.dumps(raw))
    assert (snapshot.week.season_index, snapshot.week.week) == (0, 1)
    slots = _play_opening_slots(tour)
    assert [s["week"] for s in slots] == [0, 0, 1, 1]
    assert all(s["rankings"] == {EVENT: snapshot.fingerprint} for s in slots)
    _check_original_applicants(slots, original)
    print("W52 six pre-Run applications, W1 Official fingerprint retained through all four slots", flush=True)


def test_w1_snapshot_through_native_play_and_recovery(tmp_path):
    item = _initial()
    assert _request(item).publication_for(item) == entry_position(CLOCK, 0)
    _play_template_career(
        tmp_path, _request(item), entry=_opening_decisions,
        notice_cuts=[[0, [EVENT]], [3, [EVENT]], [6, [EVENT]]],
    )
