"""A stored career of closing rule v1 whose finished weeks are not decoded into the open window."""
import gc
import json
import os
import shutil
import sqlite3
import subprocess
import weakref
from contextlib import closing

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players import sport_rng_v3
from beta_engine.domain.tournaments.calendar_global_slots import split_editions
from beta_engine.experiment_gen2 import (
    closing_rule,
    edition_inspection,
    held_readers,
    held_weeks,
    history_lookup,
    runtime_l2,
)
from beta_engine.experiment_gen2.closed_seasons import closed_edition
from beta_engine.experiment_gen2.l5hash import utf8
from beta_engine.experiment_gen2.l5store import L5Store, digest_text
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text
from beta_engine.experiment_gen2.match_rng import current_stream
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from tests.api.test_gen2_closing_v2 import A, B, _content, _opened, _package, _slots, _to_end, _to_split
from tests.support.gen2_http import run_cli
from tests.support.gen2_legacy_rng import step
from tests.support.gen2_native import NativeCareer, NativeScenario


@pytest.fixture(autouse=True)
def engine(monkeypatch):
    for name in ("G2_L5", "G2_INCR", "G2_K27", held_weeks.FLAG):
        monkeypatch.setenv(name, "1")
    monkeypatch.setenv("SQUASH_GEN2_HISTORY_ON_DEMAND", "0")  # these tests compare the evidence in the Admin view
    monkeypatch.setattr(runtime_l2, "INCR", True)  # read on import, which another test may have done
    monkeypatch.setattr(held_weeks, "_verified", {})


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
    monkeypatch.setattr(held_weeks, "first_needed", lambda editions, week: 10 ** 6)
    assert _reopen(career, career.database) == ([], expected[1])


def _other_winner(text):
    slot = json.loads(text)
    result = slot["accepted"][0]["result"]
    result["winner_player_id"], result["loser_player_id"] = result["loser_player_id"], result["winner_player_id"]
    return u_text(slot)


FORGERIES = {"impossible": _other_winner, "not canonical": lambda text: text[:-1] + " }"}


def _forge(career, path, change):
    """A copy whose head holds another text of its second event, under digests and fingerprints that all fit."""
    shutil.copy(career.database, path)
    forged = NativeCareer(path, career.opening)
    with closing(L5Store(path, run_id=forged.run)) as store, closing(
            L5Runtime.open(store, forged.run, forged.source)) as rt:
        event = rt.cp.events[1]
        text = change(store.get_blob(rt.windows["cp.events"].digests[1]))
        rt._digests[id(event)] = (event, rt.sink.put_blob(text), None)
        rt.cp_hash.chain = []
        rt.cp_fp = rt.cp_hash.fingerprint(
            rt.cp, encode=lambda item: utf8(text if item is event else rt._event_text(item)))
        rt.state = rt.state.model_copy(update={"checkpoint_fingerprint": rt.cp_fp})
        rt.tour_fingerprint = rt.tour_fingerprint_of(rt.state)
        components, summary, _, _ = rt._save_parts()
        header = {**rt.header, "components": components, "summary": summary, "tour_fingerprint": rt.tour_fingerprint,
                  "checkpoint_fingerprint": rt.cp_fp,
                  "change_summary": {**rt.header["change_summary"], "tour_fingerprint": rt.tour_fingerprint}}
        raw = u_text(header)
        with store.db:
            rt.sink.flush()
            store.db.execute("UPDATE l5_revisions SET root=?, header=? WHERE revision_id=?",
                             (digest_text(raw), raw.encode(), rt.head_id))
            store.db.execute("UPDATE l5_branches SET head_root=? WHERE head_revision_id=?",
                             (digest_text(raw), rt.head_id))
        return forged, rt.head_id


@pytest.mark.parametrize("kind", FORGERIES)
def test_a_forged_held_week_is_not_copied_nor_closed(at_split, tmp_path, kind):
    """Only whoever computes every digest anew can store one. A load without the switch refuses it at once."""
    forged, revision = _forge(at_split, tmp_path / "forged.sqlite", FORGERIES[kind])
    with pytest.raises((G2IntegrityError, ValueError)), closing(
            L5Store(forged.database, run_id=forged.run)) as store:
        L5Runtime.open(store, forged.run, forged.source).close()
    with _opened(forged) as rt:
        assert rt.held.rows
        with pytest.raises(G2IntegrityError, match="held week"):
            rt.fork("copy", "copy-of-forged")
        with pytest.raises(G2IntegrityError, match="held week"):
            rt._verify_ancestor((rt.head_id, rt.head_root), semantic=True)  # as a Restore of it does
        with pytest.raises(G2IntegrityError, match="held week"):
            rt.held.close(rt, len(rt.held.rows))
        assert rt.store.db.execute("SELECT COUNT(*) FROM l5_branches").fetchone() == (1,) and rt.head_id == revision
    with pytest.raises(subprocess.CalledProcessError):
        forged.audit()


@pytest.mark.parametrize("kind", FORGERIES)
def test_a_step_that_would_close_a_forged_week_leaves_no_draft(at_split, tmp_path, monkeypatch, kind):
    forged, _ = _forge(at_split, tmp_path / "forged.sqlite", FORGERIES[kind])
    monkeypatch.setenv("SQUASH_GEN2_HISTORY_ON_DEMAND", "1")  # the page itself reads no match of that week
    with forged.serve() as tour:
        with pytest.raises(AssertionError, match="held week"):
            _slots(tour, 10, 1, 2)
            tour.step("confirm-result", "confirm-b", edition_id=B)
            tour.save()
            tour.step("transition", "open-w11")
        assert tour.view()["saved"]
    with closing(forged.sqlite()) as db:
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
    with _opened(forged) as rt:
        sound = rt.ancestors()[-1][0]
    with forged.serve() as tour:
        tour.restore(sound)


def test_a_step_checks_exactly_the_weeks_it_closes_and_keeps_none(at_split, tmp_path, monkeypatch):
    """Before the journal, so the closing itself finds nothing left to decode."""
    path, seen, original = tmp_path / "played.sqlite", [], held_readers.canonical_row
    shutil.copy(at_split.database, path)
    career = NativeCareer(path, at_split.opening)

    def checked(raw, writer):
        event = []
        decode = history_lookup.decode_checkpoint_event
        with monkeypatch.context() as patch:
            patch.setattr(history_lookup, "decode_checkpoint_event", lambda *a: event.append(decode(*a)) or event[0])
            row = original(raw, writer)
        seen.append((len(rt.pending), weakref.ref(event[0])))
        return row

    with career.serve() as tour:
        _slots(tour, 10, 1, 2)
    monkeypatch.setattr(held_readers, "canonical_row", checked)
    with _opened(career) as rt:
        held = len(rt.held.rows)
        step(rt, "confirm-result", "confirm-b", edition_id=B)
        assert not seen
        rt.save("confirmed")
        step(rt, "transition", "open-w11")
        closed = held - len(rt.held.rows) if rt.held.rows else held
        assert [pending for pending, _ in seen] == [0] * closed and closed
        gc.collect()
        assert all(event() is None for _, event in seen)
        rt.save("closed")
    assert career.audit()["head"] == "closed"


def test_held_weeks_are_decoded_with_the_arithmetic_of_their_career(at_split, monkeypatch):
    stream, used, original = sport_rng_v3.selected_stream("sport-rng.v3", 802, None), [], held_readers.canonical_row
    monkeypatch.setattr(held_readers, "canonical_row", lambda *args: used.append(current_stream()) or original(*args))
    with _opened(at_split) as rt:
        monkeypatch.setattr(sport_rng_v3, "world_stream", lambda world: stream)
        held_weeks.verify(rt)
    assert stream is not None and used and all(item is stream for item in used)


def test_held_weeks_are_decoded_once_and_those_played_here_never(at_split, tmp_path, monkeypatch):
    decoded, original = [], held_readers.canonical_row
    monkeypatch.setattr(held_readers, "canonical_row", lambda *args: decoded.append(1) or original(*args))
    shutil.copy(at_split.database, tmp_path / "forked.sqlite")
    with _opened(NativeCareer(tmp_path / "forked.sqlite", at_split.opening)) as rt:
        held_weeks.verify(rt)
        assert len(decoded) == len(rt.held.rows) == len(held_weeks._verified)
        rt.fork("first", "fork-first")
        rt.fork("second", "fork-second")
        assert len(decoded) == len(rt.held.rows)
    before = len(decoded)
    monkeypatch.setattr(held_weeks, "_verified", {})
    monkeypatch.setenv(held_weeks.FLAG, "0")
    _closed_now(at_split, late=True)  # its weeks were decoded by the ordinary load
    assert held_weeks._verified and len(decoded) == before


@pytest.mark.parametrize("kind", [None, *FORGERIES])
def test_children_decode_held_weeks_like_this_process(at_split, tmp_path, monkeypatch, kind):
    monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_READERS", "load")
    monkeypatch.setattr(held_readers, "MIN_EVENTS", 1)
    monkeypatch.setattr(held_readers, "reader_limit", lambda **_: 2)
    answers, original = [], held_readers._HeldReaders.answer

    def answer(self, digest, check):
        future = self.futures.get(digest)
        if future is not None:
            answers.append(future.result(timeout=60))  # the child shall answer, however late it starts
        return original(self, digest, check)

    monkeypatch.setattr(held_readers._HeldReaders, "answer", answer)
    career = at_split if kind is None else _forge(at_split, tmp_path / "forged.sqlite", FORGERIES[kind])[0]
    with _opened(career) as rt:
        if kind is None:
            held_weeks.verify(rt)
            assert [held_weeks.Row(*row) for row, _, _ in answers] == rt.held.rows
        else:
            with pytest.raises(G2IntegrityError, match="held week"):
                held_weeks.verify(rt)
            assert answers[-1] is None
