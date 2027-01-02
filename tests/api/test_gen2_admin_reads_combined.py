"""Paged Entry lists, older seasons on demand and Finals validated ahead on one real career.

The three features came from separate changes. Together they must leave the stored
career untouched and still show the Admin the same history as the ordinary reads.
"""

import json
import os

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.experiment_gen2 import (
    edition_inspection,
    finals_ahead,
    inspection_workers,
    runtime_l2,
)
from tests.api.test_gen2_closed_seasons import _history, _same_history
from tests.experiment_gen2.test_native_finals_reservation import two_finals_document
from tests.support.gen2_http import call, run_cli
from tests.support.gen2_native import NativeCareer
from tools import bench_fax_v03_full_season as bench

pytestmark = pytest.mark.smoke
V2 = "entry_portfolio_result.v2"
SWITCHES = {f"SQUASH_GEN2_{name}": "1" for name in (
    "HISTORY_ON_DEMAND", "FINALS_AHEAD", "ARCHIVE_FACTS", "FINALS_DIRECT_EVENTS", "COMPLETED_RESULT_REUSE",
    "CPP_WEEK_COMPOSITION", "ENTRY_EVIDENCE_REUSE", "PREPARED_APPLICATION_REUSE", "SHARED_FIELD_SETS",
    "TERMINAL_DIGEST_REUSE", "WEEK_TEXT_REUSE", "COMPACT_HISTORY", "NATIVE_MATCH_RNG", "STEP_GC_PAUSE")}


@pytest.fixture
def switches(monkeypatch):
    """Select all switches or none. The benchmark profile must not reach other tests."""
    before = dict(os.environ)
    monkeypatch.setattr(runtime_l2, "INCR", True)
    monkeypatch.setattr(runtime_l2, "SHARE", True)

    def select(enabled):
        # An explicit "0" also holds under a profile, which fills in only what is missing.
        os.environ.update(SWITCHES if enabled else dict.fromkeys(SWITCHES, "0"))

    yield select
    os.environ.clear()
    os.environ.update(before)


def _with_later_finals(clock):
    """Weeks between the direct-entry Edition and its Finals, as in a real season."""
    raw = two_finals_document(clock).model_dump(mode="json")
    finals, = (row for row in raw["entities"] if row["source_entity_id"] == "synthetic-finals-second")
    week = RunWeekPosition(calendar=clock, season_index=1, week=18).model_dump(mode="json")
    finals["payload"].update(cutoff_week=week, week=week)
    return CanonicalPackageDocument.model_validate(raw)


def _play(folder, name):
    database = folder / f"{name}.sqlite"
    report = bench.run_benchmark(players=72, seed=802, db_path=database, verbose=False, planned_seasons=2,
                                 target_ordinal=71, entry_result_format=V2, verify_reopen_restore=False)
    owner = json.loads(database.with_suffix(".meta.json").read_text())
    return report["sporting_counts"], NativeCareer(database, {**owner, "revision_id": None})


def _entry_pages(tour, view, **query):
    rows, before = [], None
    while True:
        selected = {"expected_revision_id": view["saved_head_revision_id"], "limit": 2, **query}
        if before is not None:
            selected["before_edition_id"] = before
        page = call("GET", f"{tour.url}/entry-lists?" + "&".join(f"{k}={v}" for k, v in selected.items()), 200)
        rows += page["editions"]
        before = page["next_before_edition_id"]
        if before is None:
            assert len(rows) == page["total_count"]
            return rows


def _one_list(tour, view, edition):
    page = call("GET", f"{tour.url}/entry-lists/{edition}?limit=200&expected_revision_id="
                + view["saved_head_revision_id"], 200)
    assert page["next_offset"] is None
    return page["applications"]


def _reads_agree(tour, full):
    """Both lazily read histories describe the same tournaments, whichever is asked first."""
    view = tour.view()
    entries = {row["edition_id"]: row for row in _entry_pages(tour, view)}
    _same_history(tour, view, full)
    listed = {row["edition_id"] for row in view["entry_portfolio"]["edition_lists"]}
    assert len(entries) == view["entry_portfolio"].get("past_editions", 0) and not listed & entries.keys()
    seen = 0
    for season in view["deferred_history"]["seasons"]:
        ordinary = {row["edition_id"] for row in season["editions"]} & entries.keys()
        paged = {row["edition_id"] for row in _entry_pages(tour, view, season_index=season["season_index"])}
        assert ordinary and ordinary == paged
        for edition in sorted(ordinary):
            matches = _history(tour, edition_id=edition)["edition_evidence"][edition]["matches"]
            applied = {row["player_id"] for row in _one_list(tour, view, edition)}
            played = {match["winner_player_id"] for match in matches}
            assert matches and played and played <= applied
            seen += 1
    assert tour.view() == view
    return view, seen


def _history_rows(rt):
    """One Admin history read with helpers and one without. Both are the same history."""
    events = edition_inspection._directory(rt, "cp.events")
    ids = edition_inspection._identities(rt, edition_inspection._directory(rt, "tour.editions"))
    helped = inspection_workers.parallel_rows(rt, ids, events)
    projection = edition_inspection._Projection(rt, ids)
    assert edition_inspection._scan(projection, events)
    rows = projection.finish()
    assert rows and (helped or {}).items() <= rows.items()


def _observe_finals_ahead(monkeypatch):
    """Every start meets a history read first, and admission comes only after the child has ended.

    This small career would otherwise reach its Finals before the child is ready.
    """
    started, learned = [], []
    ahead = finals_ahead.FinalsAhead

    def start(self, rt, owner, original=ahead._start):
        original(self, rt, owner)
        first = self._child
        assert first.is_alive()
        _history_rows(rt)
        assert self._child is None and not first.is_alive() and self._waiting
        original(self, rt, owner)
        started.extend((first, self._child))

    def learn(self, rt, facts, select_model, digests, original=ahead.learn):
        if self._child is not None:
            self._child.join(120)
            self._receive()
            learned.extend(self._answers[digest][1] for digest in digests if digest in self._answers)
        original(self, rt, facts, select_model, digests)

    monkeypatch.setattr(ahead, "_start", start)
    monkeypatch.setattr(ahead, "learn", learn)
    monkeypatch.setattr(finals_ahead, "_room", lambda: True)  # small career, any machine
    return started, learned


def test_the_combination_keeps_the_career_and_shows_the_same_history(tmp_path, monkeypatch, switches):
    clock = RunCalendar(52, 1, 2030, 2)
    document = _with_later_finals(clock)
    monkeypatch.setattr(bench.RunCalendar, "fax_default", lambda **kw: clock)
    monkeypatch.setattr(bench, "load_fax_v03_design", lambda: {})
    monkeypatch.setattr(bench, "build_fax_v03_multi_season_portfolio_document", lambda *a, **kw: document)
    started, learned = _observe_finals_ahead(monkeypatch)

    switches(False)
    plain_counts, plain = _play(tmp_path, "plain")
    assert not started
    switches(True)
    counts, career = _play(tmp_path, "combined")
    assert len(started) == 2 and not any(child.is_alive() for child in started)
    assert any(learned) and None not in learned  # some events hold no match
    assert counts == plain_counts

    switches(False)
    with plain.serve() as tour:
        full = tour.view()
        revisions = tour.lineage()
    with career.serve() as tour:
        assert tour.view() == full and tour.lineage() == revisions
    assert "deferred_history" not in full

    switches(True)
    with career.serve() as tour:
        view, seen = _reads_agree(tour, full)
        assert seen >= 2
        tour.step("transition", "combined-next-week")
        draft = tour.view()
        assert not draft["saved"] and draft["deferred_history"]["seasons"] == view["deferred_history"]["seasons"]
        assert draft["entry_portfolio"] == view["entry_portfolio"]
        later = tour.save()
        head = later["saved_head_revision_id"]
        tour.restore(view["saved_head_revision_id"])
        restored, _ = _reads_agree(tour, {**full, **{
            key: value for key, value in tour.view().items()
            if key not in {"edition_evidence", "contributions", "deferred_history", "state"}}})
        assert restored["deferred_history"] == view["deferred_history"]
        tour.restore(head)

    career.fork(branch="child", revision="child-r1")
    switches(False)
    with career.serve(branch="child") as child:
        full_child = child.view()
    switches(True)
    with career.serve(branch="child") as child:
        _, seen = _reads_agree(child, full_child)
        assert seen >= 2
        child.step("transition", "child-next-week")
        child.save()
    # Neither format nor switches may hide anything from the independent complete Replay.
    switches(False)
    for branch in (None, "child"):
        report = run_cli("audit", career.database, *career.owner(branch))
        assert report["anchor"] == "not-used"
