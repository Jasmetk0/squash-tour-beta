"""Decisions kept for the Entry overview, and the dates every overview asks of all planned Editions."""

import gc
import json
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.edition_entry_timing import resolve_entry_timing
from beta_engine.domain.tournaments.entry_portfolio import entry_list_fingerprint
from beta_engine.experiment_gen2 import history_lookup, native_entry_portfolio as portfolio
from beta_engine.experiment_gen2 import native_portfolio_editions as editions, shown_decisions
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.native_portfolio_editions import PortfolioEdition
from tests.support.gen2_native import NativeScenario

pytestmark = pytest.mark.pr_critical


class _App(SimpleNamespace):
    def model_dump(self, mode):
        return vars(self)


def _app(player, status="entered"):
    return _App(edition_id="edition", player_id=player, origin="main", status=status, priority=1)


def _row(command, *apps):
    return SimpleNamespace(command_id=command, result={"entry": {
        "week": 3, "ordinal": 1, "portfolio_result": {"closed": []}, "apps": apps}})


class _Runtime:
    shown_applications = None

    def __init__(self, window=(), archive=()):
        self.signed = SimpleNamespace(receipts=tuple(window))
        self.archive = {row.command_id: row for row in archive}

    def digest_of(self, row):
        return "digest:" + ",".join(app.player_id for app in row.result["entry"]["apps"])

    def history_receipt_row(self, command):
        row = self.archive.get(command)
        return (None, None) if row is None else (self.digest_of(row), row)


@pytest.fixture
def decoded(monkeypatch):
    decoded = []
    monkeypatch.setattr(shown_decisions.entry_evidence, "read_result", lambda rt, entry: decoded.append(
        entry["apps"][0].player_id) or SimpleNamespace(applications=entry["apps"]))
    monkeypatch.setattr(history_lookup, "reread_receipt", lambda rt, command, digest: (
        command in rt.archive and rt.digest_of(rt.archive[command]) == digest))
    return decoded


def _entry_of(signed):
    if signed is None:
        raise G2IntegrityError("missing")
    return signed.result["entry"]


def _overview(rt, *commands, fingerprint="package"):
    saved = shown_decisions.SavedDecisions(rt, _entry_of, fingerprint)
    shown = [saved(command) for command in commands]
    saved.keep()
    return shown


def test_a_decision_is_decoded_once_also_after_it_moves_to_the_archive(decoded):
    row = _row("one", _app("a"), _app("b", "withdrawn"))
    rt = _Runtime(window=[row])
    (first,) = _overview(rt, "one")
    assert first.lists == {"edition": [("a", "main", "entered"), ("b", "main", "withdrawn")]}
    # The identity is of the complete list, not of the shown columns.
    assert first.row("edition").fingerprint == entry_list_fingerprint(row.result["entry"]["apps"])
    assert first.row("edition").applications == 2 and first.row("other") is None
    rt.archive, rt.signed.receipts = {"one": row}, ()
    assert _overview(rt, "one") == [first] and decoded == ["a"]


@pytest.mark.parametrize("archived", (False, True))
def test_another_content_package_or_missing_row_is_never_answered_from_a_kept_one(decoded, archived):
    def runtime(*rows):
        return _Runtime(**{"archive" if archived else "window": rows})

    rt = runtime(_row("one", _app("a")))
    _overview(rt, "one")
    changed = runtime(_row("one", _app("c")))
    changed.shown_applications = rt.shown_applications
    assert _overview(changed, "one")[0].lists["edition"][0].player_id == "c"
    _overview(rt, "one", fingerprint="other")
    assert decoded == ["a", "c", "a"]
    missing = runtime()
    missing.shown_applications = rt.shown_applications
    with pytest.raises(G2IntegrityError):
        _overview(missing, "one", fingerprint="other")


def test_a_decision_asked_only_for_its_closed_rows_is_not_decoded_until_its_lists_are_needed(decoded):
    rt = _Runtime(window=[_row("one", _app("a"))])
    for _ in range(2):
        saved = shown_decisions.SavedDecisions(rt, _entry_of, "package")
        assert saved("one", lists=False).lists is None and decoded == []
        saved.keep()
    assert saved("one").lists and saved("one", lists=False).lists and decoded == ["a"]


def test_an_overview_keeps_only_the_decisions_it_used(decoded):
    rt = _Runtime(window=[_row("one", _app("a")), _row("two", _app("b"))])
    _overview(rt, "one", "two")
    _overview(rt, "two")
    assert set(rt.shown_applications) == {"two"} and decoded == ["a", "b"]


def test_dates_are_resolved_once_for_an_edition_that_never_changes(monkeypatch):
    calendar = RunCalendar.from_metadata(NativeScenario(population=72).calendar)
    spec = PortfolioEdition.model_validate_json(json.dumps(
        portfolio.reviewed_package(calendar).entities[0].payload))
    asked = []
    monkeypatch.setattr(editions, "resolve_entry_timing", lambda *args: asked.append(1) or resolve_entry_timing(*args))
    expected = resolve_entry_timing(spec.entry_timing, spec.first_play)
    editions._DATES.pop(id(spec))  # its own validation has already asked
    first = spec.dates()
    first.clear()  # each caller has its own mapping
    assert spec.dates() == expected and len(asked) == 1

    # A copy with another timing is another Edition for this purpose.
    timing = spec.entry_timing.model_copy(update={"qualification_duration_weeks": 1, "main_duration_weeks": 1})
    copy = spec.model_copy(update={"entry_timing": timing})
    assert copy.dates() == resolve_entry_timing(timing, spec.first_play) and len(asked) == 2
    assert spec.dates() == expected and len(asked) == 2
    name = id(copy)
    assert name in editions._DATES
    del copy
    gc.collect()
    assert name not in editions._DATES
