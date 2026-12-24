"""Admission refuses missing/duplicate facts and future or foreign season sources."""
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.experiment_gen2 import native_finals_admission as admission
from beta_engine.experiment_gen2.archive_facts import FLAG

pytestmark = pytest.mark.pr_critical


@pytest.fixture(autouse=True)
def complete_reads(monkeypatch):
    """The runtime doubles here model the complete pass; test_archive_facts.py covers the memo."""
    monkeypatch.delenv(FLAG, raising=False)


@pytest.mark.parametrize("scale", [52, 61])
def test_eligible_sources_are_calendar_scoped_and_exclude_same_week(scale):
    clock = RunCalendar(scale, 1, 2030, 3)

    def at(season, week):
        return RunWeekPosition(calendar=clock, season_index=season, week=week)

    def source(eid, season, week, category="A"):
        return SimpleNamespace(
            edition_id=eid, week=at(season, week),
            source_event=lambda: SimpleNamespace(category=category),
        )

    pilot = SimpleNamespace(
        finals=SimpleNamespace(cutoff_week=at(1, 10), eligible_categories=("A",)),
        editions=(
            source("last-season", 0, scale), source("future-season", 2, 1),
            source("same-week", 1, 10), source("later-week", 1, 11),
            source("ineligible-category", 1, 8, "B"),
            source("z-eligible", 1, 9), source("a-eligible", 1, 2),
        ),
    )
    assert tuple(e.edition_id for e in admission.eligible_sources(pilot)) == ("a-eligible", "z-eligible")


def test_terminal_receipt_coverage_and_duplicates(monkeypatch):
    # The scanner receives only already-authenticated records from _records.
    def rec(eid, info):
        return SimpleNamespace(result={"completed_editions": {eid: info}})

    records = [rec("a", {"fingerprint": "a"}), rec("b", {"fingerprint": "b"}), rec("future", {})]
    monkeypatch.setattr(admission, "_records", lambda *args: iter(records))
    rt = SimpleNamespace(signed=SimpleNamespace(receipts=()))
    assert set(admission._terminal_receipts(rt, {"a", "b"})) == {"a", "b"}
    with pytest.raises(ValueError, match="Missing Finals source completions"):
        admission._terminal_receipts(rt, {"a", "missing"})
    records.append(rec("a", {"fingerprint": "other"}))
    with pytest.raises(ValueError, match="Duplicate Finals source completion"):
        admission._terminal_receipts(rt, {"a", "b"})


def test_cutoff_rejects_working_draft_before_reading_any_history():
    clock = RunCalendar(52, 1, 2030, 2)
    week = RunWeekPosition(calendar=clock, season_index=1, week=10)
    spec = SimpleNamespace(cutoff_week=week)
    state = SimpleNamespace(week=week, slot_cursor=0)
    rt = SimpleNamespace(state=state, signed=state, pending=["draft-command"])
    with pytest.raises(ValueError, match="clean Saved cutoff"):
        admission._cutoff(rt, spec)


def test_saved_admission_requires_actual_step_not_merely_ancestor():
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    command_id = "native-portfolio:finals-admission:9:1"
    expected_data = {"stage": "finals-admission"}
    request = {"command": {"expected_saved_head": "source", "action": "resolve-live-entry",
                           "command_id": command_id, "edition_id": None, "data": expected_data},
               "explicit_confirmation": True}
    row = SimpleNamespace(request=request, result={"entry": {
        "portfolio": "portfolio", "week": 9, "stage": "finals-admission", "ordinal": 1,
    }})
    pilot = SimpleNamespace(fingerprint="portfolio", finals=SimpleNamespace(
        cutoff_week=SimpleNamespace(ordinal=9),
    ))
    rt = SimpleNamespace(store=SimpleNamespace(get_json=lambda _: {"foreign": True}))
    ancestry = (("source", "root", {}), ("head", "new", {"parent_revision_id": "source", "steps": ["other"]}))
    with pytest.raises(G2IntegrityError, match="authenticated Saved step"):
        admission.verify_saved(rt, pilot, ancestry, row, command_id, expected_data)
