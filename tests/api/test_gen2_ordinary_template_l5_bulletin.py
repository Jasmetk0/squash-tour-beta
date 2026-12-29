"""An explicitly imported bulletin and real in-Run decisions, standings and Draw."""
from functools import partial
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.tournaments.opening_template_package import project_opening_timing
from beta_engine.domain.tournaments.ordinary_opening_notice import OpeningNoticeSource, checked_opening_source
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.ordinary_template_notices import _NoticeCut, _visible_ids
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, EVENT, SMALL, _play_template_career, _request, _selection, _source,
)
from tests.domain.test_ordinary_edition_template import timing_template

pytestmark = pytest.mark.pr_critical


def _opening(week=7):
    return _with_notice(_selection(_source(CLOCK, SMALL, week=week)))


def _with_notice(item, *, record_id="synthetic-bulletin", archived_main=()):
    timing = project_opening_timing(
        template=item.components.timing_template, edition=item.binding.timing_ref,
        schedule_fingerprint=item.source.schedule.fingerprint,
        first_play=item.source.schedule.qualification[0].week,
    )
    version = "v2" if timing.schema_version == "opening_main_timing.v2" else "v1"
    if archived_main:
        version = "v3"
    notice = OpeningNoticeSource(
        schema_version=f"synthetic_opening_notice.{version}", record_id=record_id,
        provenance="Synthetic announcement fixture", source_fingerprint="7" * 64,
        event_id=item.source.edition_id, selection_fingerprint=item.notice_target,
        timing=timing, archived_main=archived_main,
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
        _visible_ids(weeks, [repeated], {}, _NoticeCut(first, first, {EVENT}))
    with pytest.raises(ValueError, match="historical announcement"):
        _visible_ids(weeks, [], {}, _NoticeCut(first, first))


def test_draw_source_requires_the_exact_announcement_week():
    doc = compile_native_template_package(_request(_opening()))
    pilot = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope)
    spec, = pilot.editions
    event = spec.source_event()
    schedule = spec.schedule()
    assert checked_opening_source(event, schedule) == spec.opening_notice
    overrides = event.event_level_overrides
    week = overrides["native_announcement_week"]
    changed = {**week, "year_week": float(week["year_week"])}
    assert changed == week and type(week["year_week"]) is int
    altered = event.model_copy(update={
        "event_level_overrides": {**overrides, "native_announcement_week": changed},
    })
    with pytest.raises(ValueError, match="Opening notice differs from the native schedule"):
        checked_opening_source(altered, schedule)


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


def _entry_after_notice(tour, *, play, main_lead=5, durations=(2, 1)):
    main_duration, qualification_duration = durations
    assert tour.view()["entry_portfolio"]["edition_lists"] == [
        {"edition_id": EVENT, "applications": [], "draw_outcome": None},
    ]
    rows = []
    for week in range(1, play - 1):
        rows.extend(finish_due(tour, week))
        tour.step("transition", f"open-w{week+1}")
        saved = tour.save()
        assert EVENT not in saved["state"]["transitions"][-1]["public_event"].get("announced_edition_ids", [])
    schedule, *slots = rows
    notice, = schedule["opening_notices"]
    assert notice["announcement"]["effective"] == entry_position(CLOCK, play - 8).model_dump(mode="json")
    first = play - main_lead - 1
    count = 2 * (main_duration + qualification_duration)
    assert [row["week"] for row in slots] == [first + n // 2 for n in range(count)]
    cutoff = 2 * (main_duration - 1)
    assert all(EVENT not in row["rankings"] for row in slots[:cutoff])
    assert len({row["rankings"][EVENT] for row in slots[cutoff:]}) == 1


@pytest.mark.parametrize("play", [6, 7])
def test_native_opening_career(tmp_path, play):
    _play_template_career(tmp_path, _request(_opening(play)), entry=partial(_entry_after_notice, play=play),
                          notice_cuts=[[0, [EVENT]], [play - 5, [EVENT]], [play, [EVENT]]])


@pytest.mark.parametrize("change", ["owner", "source", "record", "year-type", "missing", "confirmation"])
def test_opening_saved_record_cannot_be_substituted(change):
    from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    doc = compile_native_template_package(_request(_opening()))
    pilot = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope)
    command_id = portfolio.key(0, "schedule")
    command = {
        "command_id": command_id, "action": "resolve-live-entry", "expected_saved_head": "root",
        "data": portfolio.PortfolioCommand(stage="schedule", ordinal=1).model_dump(mode="json"),
    }
    receipt = SimpleNamespace(command_id=command_id, request={"command": command, "explicit_confirmation": True})
    signed = SimpleNamespace(week=entry_position(CLOCK, 1), receipts=[receipt])
    rt = SimpleNamespace(run_id="run", branch_id="branch", signed=signed, history_receipt=lambda _: None)
    spec, = pilot.editions
    proof = spec.bound_notice(rt).model_dump(mode="json")
    receipt.result = {"entry": {
        "portfolio": pilot.fingerprint, "stage": "schedule", "week": 0, "ordinal": 1, "opening_notices": [proof],
    }}
    portfolio.verify_opening_notices(rt, pilot, pilot.fingerprint)
    if change == "owner":
        rt.branch_id = "other"
    elif change == "source":
        proof["announcement"]["source_fingerprint"] = "0" * 64
    elif change == "record":
        proof["announcement"]["record_id"] = "other"
    elif change == "year-type":
        effective = proof["announcement"]["effective"]
        effective["calendar_year"] = float(effective["calendar_year"])
    elif change == "confirmation":
        receipt.request["explicit_confirmation"] = False
    else:
        signed.receipts.clear()
    with pytest.raises(G2IntegrityError):
        portfolio.verify_opening_notices(rt, pilot, pilot.fingerprint)


@pytest.mark.parametrize("change", ["missing", "foreign", "altered"])
def test_opening_document_requires_consistent_template_and_payload(change):
    from beta_engine.experiment_gen2.ordinary_template_package import check_opening_document

    doc = compile_native_template_package(_request(_opening()))
    check_opening_document(doc)
    if change == "missing":
        doc = doc.model_copy(update={"provenance": {}})
    elif change == "foreign":
        other = compile_native_template_package(_request(_opening(6)))
        doc = doc.model_copy(update={"provenance": other.provenance})
    else:
        doc.entities[0].payload["opening_notice"]["record_id"] = "replacement"
    with pytest.raises(ValueError, match="OPENING_PACKAGE_SELECTION_REQUIRED|NATIVE_TEMPLATE_PACKAGE_MISMATCH"):
        check_opening_document(doc)


def test_mixed_opening_visibility_across_a_w1_fork(tmp_path):
    from tests.api.test_gen2_ordinary_template_package import _create, _inspect, _second

    future = _second(week=9)
    later = future.source.edition_id
    request = _request(_opening(6), future)
    career = _create(tmp_path, request)
    first = [[0, [EVENT]]]
    both = [*first, [1, [EVENT, later]]]

    def public(view):
        return [row["edition_id"] for row in view["entry_portfolio"]["edition_lists"]]

    with career.serve() as tour:
        root = tour.view()
        assert public(root) == [EVENT]
    _inspect(career, career.source, request, root, edition_ids=(), notice_cuts=first)
    with career.serve() as tour:
        schedule, start, end = finish_due(tour, 1)
        assert schedule["stage"] == "schedule"
        assert start["rankings"] == end["rankings"] == {}
        before = tour.view()
        assert public(before) == [EVENT]
        assert before["entry_portfolio"]["edition_lists"][0]["applications"]
    _inspect(career, career.source, request, before, edition_ids=(), notice_cuts=first)

    branch = "opening-entry-fork"
    career.fork(branch=branch, revision="opening-entry-root")
    results = []
    for pointer in (career.source, branch):
        with career.serve(branch=pointer) as tour:
            assert tour.view()["entry_portfolio"] == before["entry_portfolio"]
            tour.step("transition", "announce-later")
            assert public(tour.view()) == [EVENT]
            announced = tour.save()
            assert public(announced) == [EVENT, later]
            event = announced["state"]["transitions"][-1]["public_event"]
            assert event["announced_edition_ids"] == [later]
            decisions = finish_due(tour, 2)
            assert len(decisions) == 2 and all(set(row["rankings"]) == {EVENT} for row in decisions)
            after = tour.view()
            results.append((after["entry_portfolio"], [row["rankings"] for row in decisions]))
        _inspect(career, pointer, request, after, edition_ids=(), notice_cuts=both)
        assert career.audit(branch=pointer)["head"] == after["saved_head_revision_id"]
    assert results[0] == results[1]
    print("W52 opening + future edition, W1 fork, W2 announcement and live decisions agree")


def _variable_opening(main=3):
    timing = timing_template(
        revision=2, announcement_before_play_weeks=7, first_operation_before_play_weeks=6,
        main_open_before_play_weeks=6, main_duration_weeks=main,
        qualification_duration_weeks=2, final_commitment_before_play_weeks=5 - main,
    )
    return _with_notice(_selection(_source(CLOCK, SMALL, week=7), timing_template=timing))


def test_opening_cannot_relabel_duration_or_invent_a_completed_week():
    notice = _variable_opening().opening_notice
    with pytest.raises(ValueError, match="OPENING_NOTICE_TIMING_VERSION_MISMATCH"):
        OpeningNoticeSource.model_validate_json(
            notice.model_copy(update={"schema_version": "synthetic_opening_notice.v1"}).model_dump_json()
        )
    with pytest.raises(ValueError, match="ENTRY_LIVE_COMPLETED_WEEK_REQUIRED"):
        compile_native_template_package(_request(_variable_opening(main=1)))


def test_native_three_main_two_qualification_weeks(tmp_path):
    item = _variable_opening()
    request = _request(item)
    assert request.publication_for(item) == entry_position(CLOCK, 2)
    _play_template_career(
        tmp_path, request,
        entry=partial(_entry_after_notice, play=7, main_lead=6, durations=(3, 2)),
        notice_cuts=[[0, [EVENT]], [2, [EVENT]], [7, [EVENT]]],
    )
