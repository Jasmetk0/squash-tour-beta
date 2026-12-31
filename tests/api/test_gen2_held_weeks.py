"""A stored career of closing rule v1 whose finished weeks are not decoded into the open window."""
import json
import os
import shutil
import sqlite3
from contextlib import closing

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.calendar_global_slots import split_editions
from beta_engine.experiment_gen2 import closing_rule, edition_inspection, held_weeks, runtime_l2
from beta_engine.experiment_gen2.closed_seasons import closed_edition
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from tests.api.test_gen2_closing_v2 import A, B, _content, _opened, _package, _to_end, _to_split
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario


@pytest.fixture(autouse=True)
def engine(monkeypatch):
    for name in ("G2_L5", "G2_INCR", "G2_K27", held_weeks.FLAG):
        monkeypatch.setenv(name, "1")
    monkeypatch.setenv("SQUASH_GEN2_HISTORY_ON_DEMAND", "0")  # these tests compare the evidence in the Admin view
    monkeypatch.setattr(runtime_l2, "INCR", True)  # read on import, which another test may have done


@pytest.fixture(scope="module")
def played(tmp_path_factory):
    """Played with held weeks up to the point where A is closed and B, which shared W9 with it, is open."""
    folder = tmp_path_factory.mktemp("held")
    scenario = NativeScenario(population=48)
    source = folder / "source.json"
    source.write_text(_package(RunCalendar.from_metadata(scenario.calendar)).model_dump_json(), encoding="utf-8")
    args = ("create", folder / "career.sqlite", "--edition-package", source, "--name", scenario.name,
            "--world", "official_fax_world", "--players", "48", "--seed", "802",
            "--year", "2030", "--weeks", "52", "--offset", "1", "--seasons", "2")
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(held_weeks.FLAG, "1")
        patch.setenv("SQUASH_GEN2_HISTORY_ON_DEMAND", "0")
        preview = run_cli(*args)
        career = NativeCareer(folder / "career.sqlite", run_cli(*args, "--confirm", preview["preview_fingerprint"]))
        split = _to_split(career)
    shutil.copy(career.database, folder / "at-split.sqlite")  # the career itself is played on by one test
    return career, split


@pytest.fixture
def at_split(played):
    career = played[0]
    return NativeCareer(career.database.with_name("at-split.sqlite"), career.opening)


def _parts(career):
    """What a Save of the opened career would store, and the fingerprints that seed the next step."""
    with _opened(career) as rt:
        rows = [] if rt.held is None else list(rt.held.rows)
        return rt._save_parts(), rt.cp_hash.fingerprint(rt.cp), held_weeks.played(rt), rows, len(rt.cp.events)


def test_a_career_with_held_weeks_is_stored_as_without_them(at_split, monkeypatch):
    career = at_split
    held = _parts(career)
    monkeypatch.setenv(held_weeks.FLAG, "0")
    plain = _parts(career)
    assert held[:2] == plain[:2]
    assert held[4] + len(held[3]) == plain[4] and held[3] and not plain[3]
    assert held[2] == plain[2] + sum(row.played for row in held[3]) > plain[2]
    with _opened(career) as rt:  # the strict models give the same rows as the texts
        assert [held_weeks.row_of(event) for event in rt.cp.events[:len(held[3])]] == held[3]
        assert split_editions(rt.cp.events) == set()
    # A full Replay closes every week again with rule v1 and compares every Saved root.
    assert career.audit()["head"]


def _evidence(rt):
    rows = edition_inspection._project_tail(
        rt, edition_inspection._directory(rt, "tour.editions"), edition_inspection._directory(rt, "cp.events"))
    assert json.loads(rows[A][0]) == closed_edition(rt, A)
    return {eid: [row[0], [result.model_dump(mode="json") for result in row[1]]] for eid, row in rows.items()}


def test_a_closed_edition_is_read_across_held_and_open_events(at_split, monkeypatch):
    career = at_split
    with _opened(career) as rt:
        assert split_editions(rt.cp.events) == {A}
        found = _evidence(rt)
        key = next(key for row in rt.held.rows for key in row.keys if key.startswith("match:"))
        hits = rt.counters.index_hits
        assert key in rt._segment_element("cp.events", key)["keys"] and rt.counters.index_hits == hits + 1
        assert rt.closed_has(key) and not held_weeks.stored_events(rt).contains(rt.sink, key)
        match = rt.match_detail(key.removeprefix("match:")).model_dump(mode="json")
    monkeypatch.setenv(held_weeks.FLAG, "0")
    with _opened(career) as rt:
        assert rt.held is None and rt._segment_element("cp.events", key) is None
        assert rt.match_detail(key.removeprefix("match:")).model_dump(mode="json") == match
    assert found.keys() == {A}


@pytest.mark.pr_critical
def test_restore_fork_and_replay_do_not_depend_on_held_weeks(played, monkeypatch):
    career, split = played
    revision = split["saved_head_revision_id"]
    career.fork(branch="from-split", revision="fork-of-split")
    end = _to_end(career)
    assert end["edition_evidence"].keys() == {A, B}
    monkeypatch.setenv(held_weeks.FLAG, "0")  # another program may go on without them
    child = _to_end(career, branch="from-split")
    monkeypatch.setenv(held_weeks.FLAG, "1")
    with career.serve() as tour:
        tour.restore(revision)
        assert tour.view()["edition_evidence"][A] == split["edition_evidence"][A]
    again = _to_end(career)
    for other in (child, again):
        assert _content(other["edition_evidence"]) == _content(end["edition_evidence"])
    assert career.audit()["head"] == again["saved_head_revision_id"]


def _reopen(career, path):
    with closing(L5Store(path, run_id=career.run)) as store, closing(
            L5Runtime.open(store, career.run, career.source, may_hold_weeks=True)) as rt:
        return rt.held.rows if rt.held else [], rt.cp_hash.fingerprint(rt.cp)


def test_a_damaged_held_week_does_not_open(at_split, tmp_path):
    career = at_split
    with _opened(career) as rt:
        digests = list(rt.held.digests)
        count = len(digests)
    path = tmp_path / "damaged.sqlite"
    for position, change in ((1, "other"), (count - 1, "missing")):
        shutil.copy(career.database, path)
        with closing(sqlite3.connect(path)) as db, db:
            if change == "other":
                db.execute("UPDATE l5_blobs SET body=(SELECT body FROM l5_blobs WHERE digest=?) WHERE digest=?",
                           (digests[0], digests[position]))
            else:
                db.execute("DELETE FROM l5_blobs WHERE digest=?", (digests[position],))
        with pytest.raises((G2IntegrityError, KeyError)):
            _reopen(career, path)


def _change(row, **values):
    return row._replace(**values) if row is not None else None


@pytest.mark.parametrize("text, change", [
    ("_row_of_slot_text", {"owner": ("another-run", "another-branch")}),
    ("_row_of_week_text", {"owner": ("another-branch",)}),
    ("_row_of_slot_text", {"begins": 0}),
])
def test_a_week_that_an_ordinary_load_would_question_is_not_held(at_split, monkeypatch, text, change):
    expected = _reopen(at_split, at_split.database)
    original = getattr(held_weeks, text)
    monkeypatch.setattr(held_weeks, text, lambda raw: _change(original(raw), **change))
    assert expected[0] and _reopen(at_split, at_split.database) == ([], expected[1])


def test_another_weekly_rng_is_not_held(at_split):
    with _opened(at_split) as rt:
        rows, rng = rt.held.rows, rt.cp.events[0].advance.weekly_rng
        assert held_weeks._agrees(rt, rows, rng)
        index = next(index for index, row in enumerate(rows) if row.starts is not None)
        assert not held_weeks._agrees(rt, [*rows[:index], _change(rows[index], rng="other"), *rows[index + 1:]], rng)


def test_a_decoded_edition_from_before_the_stored_window_is_refused(at_split):
    with _opened(at_split) as rt:
        closing_rule.check_window(rt, rt.cp.events)
        rt.held.rows[0] = _change(rt.held.rows[0], starts=10)
        with pytest.raises(G2IntegrityError, match="inside an Edition$"):
            closing_rule.check_window(rt, rt.cp.events)


def _closed_now(career, *, late=False):
    """What a Save stores when B is closed now, with the rows of the index."""
    with _opened(career) as rt:
        if late:
            os.environ[held_weeks.FLAG] = "1"
        rt.state = rt.state.model_copy(update={"editions": ()})
        rt.tour_fingerprint = rt.tour_fingerprint_of(rt.state)
        rt._close_events(rt.state.week.ordinal, {})
        assert (rt.held is None) == (os.environ[held_weeks.FLAG] == "0")
        components, summary, steps, index = rt._save_parts()
        return components, summary, steps, index, rt.sink.pending.keys()


def test_a_closing_stores_the_same_with_and_without_held_weeks(at_split, monkeypatch):
    held = _closed_now(at_split)
    monkeypatch.setenv(held_weeks.FLAG, "0")
    plain = _closed_now(at_split)
    assert plain[3] and held == plain
    assert _closed_now(at_split, late=True) == plain


def test_a_verification_decodes_every_week(at_split):
    with closing(L5Store(at_split.database, run_id=at_split.run)) as store, closing(
            L5Runtime.open(store, at_split.run, at_split.source)) as rt:  # as an import opens it
        assert rt.held is None and split_editions(rt.cp.events) == set()
    with _opened(at_split) as rt:
        assert rt.held.rows


def test_a_runtime_that_was_not_loaded_holds_nothing(at_split):
    with _opened(at_split) as rt:
        assert held_weeks.wanted(rt)
        fresh = L5Runtime(rt.store, rt.run_id, rt.branch_id)
        fresh.may_hold_weeks = True  # prepares the first revision of a migrated career
        assert not held_weeks.wanted(fresh)


def test_texts_that_do_not_tell_their_keys_are_decoded(at_split, monkeypatch):
    career = at_split
    expected = _reopen(career, career.database)
    for name in ("_row_of_slot_text", "_row_of_week_text"):
        monkeypatch.setattr(held_weeks, name, lambda raw: None)
    assert _reopen(career, career.database) == expected and expected[0]
    # No event begins the first needed week: everything stays in the window.
    monkeypatch.setattr(held_weeks, "first_needed", lambda state, week: 10 ** 6)
    assert _reopen(career, career.database) == ([], expected[1])
