"""An explicitly imported bulletin and real in-Run decisions, standings and Draw."""
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.tournaments.opening_template_package import project_opening_timing
from beta_engine.domain.tournaments.ordinary_opening_notice import OpeningNoticeSource
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.ordinary_template_notices import _visible_ids
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, EVENT, SMALL, _play_template_career, _request, _selection, _source,
)

pytestmark = pytest.mark.pr_critical


def _opening(week=7):
    item = _selection(_source(CLOCK, SMALL, week=week))
    notice = OpeningNoticeSource(
        schema_version="synthetic_opening_notice.v1", record_id="synthetic-bulletin",
        provenance="Synthetic announcement fixture", source_fingerprint="7" * 64,
        event_id=EVENT, selection_fingerprint=item.notice_target,
        timing=project_opening_timing(
            template=item.components.timing_template, edition=item.binding.timing_ref,
            schedule_fingerprint=item.source.schedule.fingerprint,
            first_play=item.source.schedule.qualification[0].week,
        ),
    )
    return item.model_copy(update={"opening_notice": notice})


@pytest.mark.parametrize("week", [6, 7])
def test_opening_notice_only_unlocks_a_live_window(week):
    item = _opening(week)
    request = _request(item)
    doc = compile_native_template_package(request)
    pilot = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope)
    spec, = pilot.editions
    assert spec.announcement_week.ordinal == week - 8
    assert pilot.schedule_week == 0
    assert spec.dates()["ranking_publication_week"] == request.publication_for(item) == entry_position(CLOCK, week - 5)
    assert spec.opening_notice == item.opening_notice
    first = entry_position(CLOCK, 0)
    weeks = {EVENT: spec.announcement_week}
    repeated = SimpleNamespace(public_event={"announced_edition_ids": [EVENT]})
    with pytest.raises(ValueError, match="historical announcement"):
        _visible_ids(weeks, [repeated], {}, current=first, as_of=first, opening_ids={EVENT})
    with pytest.raises(ValueError, match="historical announcement"):
        _visible_ids(weeks, [], {}, current=first, as_of=first)


@pytest.mark.parametrize("change", ["profile", "event", "timing", "earlier"])
def test_opening_notice_rejects_foreign_or_unavailable_facts(change):
    item = _opening()
    notice = item.opening_notice
    if change == "profile":
        item = item.model_copy(update={"profile": item.profile.model_copy(update={"seed": 42})})
    elif change == "event":
        notice = notice.model_copy(update={"event_id": "synthetic-other"})
    elif change == "timing":
        notice = notice.model_copy(update={"timing": _opening(6).opening_notice.timing})
    else:
        item = _opening(5)
        notice = item.opening_notice
    with pytest.raises(ValueError, match="OPENING_(NOTICE_(SELECTION|TIMING)_MISMATCH|LIVE_MAIN_REQUIRED)"):
        compile_native_template_package(_request(item.model_copy(update={"opening_notice": notice})))


def _entry_after_notice(tour):
    assert tour.view()["entry_portfolio"]["edition_lists"] == [
        {"edition_id": EVENT, "applications": [], "draw_outcome": None},
    ]
    rows = []
    for week in range(1, 6):
        rows.extend(finish_due(tour, week))
        tour.step("transition", f"open-w{week+1}")
        saved = tour.save()
        assert EVENT not in saved["state"]["transitions"][-1]["public_event"].get("announced_edition_ids", [])
    schedule, *slots = rows
    notice, = schedule["opening_notices"]
    assert notice["announcement"]["effective"] == entry_position(CLOCK, -1).model_dump(mode="json")
    assert [row["week"] for row in slots] == [1, 1, 2, 2, 3, 3]
    assert all(EVENT not in row["rankings"] for row in slots[:2])
    assert len({row["rankings"][EVENT] for row in slots[2:]}) == 1


def test_native_opening_career(tmp_path):
    _play_template_career(tmp_path, _request(_opening()), entry=_entry_after_notice,
                          notice_cuts=[[0, [EVENT]], [2, [EVENT]], [7, [EVENT]]])
