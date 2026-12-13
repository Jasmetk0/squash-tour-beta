"""Adversarial coverage of regular FAX authority boundaries and benchmark IDs."""

from dataclasses import replace
from types import SimpleNamespace
from uuid import UUID

import pytest

from beta_engine.application.fax_reference_entry_schedule import operations_due, plan_regular_entries
from beta_engine.application.native_entry_validation import validate_native_decisions
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.fax_regular_sources import batch_from, no_application_slot, reviewed_week
from tests.application.test_pre_alpha_fax_acceptance_calendar_source import _source


@pytest.fixture(scope="module")
def season(tmp_path_factory):
    clock = RunCalendar.fax_default()
    events = _source(tmp_path_factory.mktemp("calendar")).build_calendar().events
    return clock, plan_regular_entries(events, clock)


def test_same_live_schedule_until_final_notice(season):
    clock, plans = season
    for ordinal in range(2, 52):
        week = entry_position(clock, ordinal)
        assert reviewed_week(plans, week) == operations_due(plans, week)


@pytest.mark.parametrize(("name", "last"), [
    ("announcement", 52), ("main_open", 53), ("main_close", 54), ("qualification", 55),
    ("draw", 59), ("play", 60),
])
def test_final_regular_obligation_and_no_extrapolation(season, name, last):
    clock, plans = season
    due = reviewed_week(plans, entry_position(clock, last - 1))
    assert due[name][-1] == "FAX-ACCEPT-WT-079"
    for number in range(last + 1, 61):
        assert reviewed_week(plans, entry_position(clock, number - 1))[name] == ()
    with pytest.raises(ValueError, match="separate FAX authority"):
        reviewed_week(plans, entry_position(clock, 60))


def test_require_complete_schedule_and_detect_an_interior_gap(season):
    clock, plans = season
    with pytest.raises(ValueError, match="complete regular"):
        reviewed_week(plans[:-1], entry_position(clock, 51))
    week = entry_position(clock, 20)
    altered = tuple(replace(p, draw=entry_position(clock, 19)) if p.draw == week else p for p in plans)
    with pytest.raises(ValueError, match="draw gap"):
        reviewed_week(altered, week)


def empty_receipt(clock, plans, week):
    due = reviewed_week(plans, week)
    life = SimpleNamespace(week=week, run_id="run", branch_id="branch", players=(), fingerprint="a" * 64,
                           policy=SimpleNamespace(model_dump=lambda **_: {}))
    resolved, batch = validate_native_decisions(
        life, (), slot_ordinal=1, batch_fp=canonical_hash([]), context=canonical_hash(due),
        policy_id="native_entry_concurrent.v1",
    )
    assert batch is None
    return SimpleNamespace(result={"entry": {
        "validation": resolved.model_dump(mode="json"), "submission_batch_fingerprint": None,
        "main_opened": [], "main_closed": [], "fields": {}, "announcements": [], "draws": list(due["draw"]),
    }})


@pytest.mark.parametrize("number", range(56, 61))
def test_late_bulletin_does_not_create_applications_or_a_batch(season, number):
    clock, plans = season
    week = entry_position(clock, number - 1)
    receipt = empty_receipt(clock, plans, week)
    no_application_slot(receipt, week, "run", "branch", plans)
    with pytest.raises(ValueError):
        batch_from(receipt, week, "run", "branch")
    with pytest.raises(ValueError):
        no_application_slot(receipt, week, "run", "wrong-branch", plans)
    for field, forged in (("draws", ["FAX-ACCEPT-WT-080"]), ("submission_batch_fingerprint", "f" * 64),
                          ("main_closed", [{}]), ("main_opened", ["fake"]), ("fields", {"fake": {}})):
        changed = SimpleNamespace(result={"entry": {**receipt.result["entry"], field: forged}})
        with pytest.raises(ValueError):
            no_application_slot(changed, week, "run", "branch", plans)


def test_live_qualification_cannot_use_an_empty_bulletin(season):
    clock, plans = season
    week = entry_position(clock, 54)
    with pytest.raises(ValueError, match="live FAX application"):
        no_application_slot(empty_receipt(clock, plans, week), week, "run", "branch", plans)


def test_fixed_trial_inputs_are_distinct_and_bounded():
    from tools.gen2_fax_fixed_trial import fixed_opening
    from tools.gen2_fax_regular import fixed_ids

    source = fixed_opening()
    for number in range(3, 61):
        values = list(fixed_ids(number))
        assert values and values == list(fixed_ids(number))
        source.extend(values)
    assert len(set(source)) == len(source)
    assert all(UUID(rid.removeprefix("gen2-saved-")).version in (4, 5) for rid in source)
    with pytest.raises(AssertionError):
        list(fixed_ids(61))


@pytest.mark.parametrize(("seconds", "late"), [(10, False), (120, False), (121, True)])
def test_private_admin_measurement_retains_the_original_deadline(monkeypatch, tmp_path, seconds, late):
    import json
    from inspect import signature
    from tools import gen2_fax_boundary as boundary

    assert signature(boundary.request).parameters["timeout"].default == 120
    ticks = iter((0, seconds))
    monkeypatch.setattr(boundary, "ROOT", tmp_path)
    monkeypatch.setattr(boundary, "time", SimpleNamespace(perf_counter=lambda: next(ticks)))

    def response(url, expected, *, timeout):
        assert url == "http://127.0.0.1/calendar-tour" and expected == 200 and timeout == 1800
        return {"saved": True}

    monkeypatch.setattr(boundary, "request", response)
    assert boundary.measured_get("http://127.0.0.1", 5, "cold") == {"saved": True}
    result = json.loads((tmp_path / "admin-get-05-cold.json").read_text())
    assert result == {"through": 5, "request": "cold", "seconds": seconds, "over_120": late}
