"""Advance validation may only spare admission the events a child already proved irrelevant."""
import multiprocessing
import time
from concurrent.futures import Future
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import (
    archive_facts,
    archive_workers,
    finals_ahead,
    history_lookup,
    runtime_l5,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.experiment_gen2.test_grouped_finals_match_history import (  # noqa: F401
    archive,
    select_model,
)


class Pool:
    """Runs each event at once in this thread, or leaves it waiting."""

    waits, made = False, []

    def __init__(self, **options):
        assert options["max_workers"] == 1
        self.stopped = False
        Pool.made.append(self)

    def submit(self, work, *args):
        future = Future()
        if not Pool.waits:
            future.set_running_or_notify_cancel()
            try:
                future.set_result(work(*args))
            except Exception as failure:
                future.set_exception(failure)
        return future

    def shutdown(self, wait):
        assert not wait
        self.stopped = True


@pytest.fixture
def career(archive, monkeypatch):  # noqa: F811
    """A season with two direct-entry Editions, D1 and D2, and one ordinary Edition."""
    rt, append = archive
    monkeypatch.setenv(finals_ahead.FLAG, "1")
    monkeypatch.setenv(archive_facts.FLAG, "1")
    monkeypatch.setattr(runtime_l5, "_event_model", select_model)
    monkeypatch.setattr(finals_ahead, "_room", lambda: True)
    monkeypatch.setattr(finals_ahead, "ProcessPoolExecutor", Pool)
    monkeypatch.setattr(Pool, "waits", False)
    monkeypatch.setattr(Pool, "made", [])
    rt.signed = SimpleNamespace(week=SimpleNamespace(season_index=1, ordinal=70))
    spec = SimpleNamespace(cutoff_week=SimpleNamespace(season_index=1, ordinal=116),
                           direct_entry_event_ids=("D1", "D2"))
    other = SimpleNamespace(cutoff_week=SimpleNamespace(season_index=2, ordinal=177),
                            direct_entry_event_ids=("NEXT",))
    rt.native_qmain = SimpleNamespace(all_finals=(spec, other))
    decoded, original = [], history_lookup._accepted

    def accepted(owner, text, model):
        matches = original(owner, text, model)
        if owner is rt:
            decoded.extend(match.match_id for match in matches)
        return matches

    monkeypatch.setattr(history_lookup, "_accepted", accepted)
    return rt, append, decoded


def _segment(append, edition, count=5):
    return append([(f"{edition}:m{n}", "branch") for n in range(count)])


def _ids(rt, *ids):
    return [match.match_id for match in history_lookup.grouped_matches(rt, ids, runtime_l5._event_model)]


def test_admission_decodes_only_the_finals_and_still_reads_every_row(career):
    rt, append, decoded = career
    for edition in ("D1", "D10", "X", "NEXT", "D2"):
        _segment(append, edition)
    finals_ahead.after_save(rt)
    ahead = rt.store.finals_ahead
    assert len(ahead._answers) == 10 and Pool.made[0].stopped  # D1 and D2, not D10
    finals_ahead.after_save(rt)
    assert len(Pool.made) == 1
    reads = rt.counters.blobs_read
    assert _ids(rt, "D2:m4", "D1:m4") == ["D2:m4", "D1:m4"]
    assert sorted(decoded) == ["D1:m4", "D2:m4"]
    assert rt.counters.blobs_read - reads >= 10
    assert not ahead._answers


def test_segments_closed_later_are_added_once(career):
    rt, append, decoded = career
    _segment(append, "D1")
    finals_ahead.after_save(rt)
    _segment(append, "D2")
    finals_ahead.after_save(rt)
    assert [len(Pool.made), len(rt.store.finals_ahead._answers)] == [2, 10]
    assert _ids(rt, "D1:m4", "D2:m4") == ["D1:m4", "D2:m4"] and len(decoded) == 2


@pytest.mark.parametrize("damage", ["UPDATE l5_blobs SET body=x'00' WHERE digest=?",
                                    "DELETE FROM l5_blobs WHERE digest=?"])
@pytest.mark.parametrize("before", [True, False])
def test_a_damaged_row_fails_admission_whenever_it_was_damaged(career, damage, before):
    rt, append, _ = career
    digests = _segment(append, "D1")
    if before:
        rt.store.db.execute(damage, (digests[2],))
    finals_ahead.after_save(rt)
    if not before:
        rt.store.db.execute(damage, (digests[2],))
    with pytest.raises(G2IntegrityError):
        _ids(rt, "D1:m4")


def test_an_invalid_or_foreign_event_gives_no_answer_and_fails_admission(career, monkeypatch):
    rt, append, _ = career
    append([("D1:m0", "branch"), ("D1:m1", "foreign"), ("D1:m2", "branch")])
    judged = []

    def match_ids(source, digest, original=archive_workers._match_ids):
        judged.append(original(source, digest))
        return judged[-1]

    monkeypatch.setattr(archive_workers, "_match_ids", match_ids)

    def model(doc):
        def decode(raw):
            event = select_model(doc).model_validate_json(raw)
            event.branch_id = event.accepted[0].branch_id
            return event
        return SimpleNamespace(model_validate_json=decode)

    monkeypatch.setattr(runtime_l5, "_event_model", model)
    finals_ahead.after_save(rt)
    assert judged == [("D1:m0",), None, ("D1:m2",)]
    with pytest.raises(G2IntegrityError, match="another Run or Branch"):
        _ids(rt, "D1:m2")


def test_work_that_is_not_ready_or_was_lost_is_done_by_admission(career, monkeypatch, caplog):
    rt, append, decoded = career
    monkeypatch.setattr(Pool, "waits", True)
    _segment(append, "D1")
    finals_ahead.after_save(rt)
    assert _ids(rt, "D1:m4") == ["D1:m4"] and len(decoded) == 5
    monkeypatch.setattr(Pool, "waits", False)
    monkeypatch.setattr(archive_workers, "_match_ids", lambda *_: 1 / 0)
    decoded.clear()
    _segment(append, "D2")
    finals_ahead.after_save(rt)
    assert _ids(rt, "D2:m4") == ["D2:m4"] and len(decoded) == 5
    assert "ZeroDivisionError" in caplog.text


def test_verify_validates_everything_and_rejects_another_answer(career, monkeypatch):
    rt, append, decoded = career
    monkeypatch.setenv(archive_facts.FLAG, "verify")
    _segment(append, "D1")
    finals_ahead.after_save(rt)
    assert _ids(rt, "D1:m4") == ["D1:m4"] and len(decoded) == 5
    monkeypatch.setattr(archive_workers, "_match_ids", lambda *_: ("wrong",))
    _segment(append, "D2")
    finals_ahead.after_save(rt)
    with pytest.raises(G2IntegrityError, match="another answer"):
        _ids(rt, "D2:m4")


@pytest.mark.parametrize("change", ["flag", "facts", "replay", "late", "other"])
def test_nothing_starts_without_its_conditions(career, monkeypatch, change):
    rt, append, _ = career
    _segment(append, "D1")
    if change in ("flag", "facts"):
        monkeypatch.delenv(finals_ahead.FLAG if change == "flag" else archive_facts.FLAG)
    elif change == "replay":
        rt._replay = True
    elif change == "late":
        rt.signed.week.ordinal = 117
    else:
        rt.native_qmain = SimpleNamespace()  # an Edition without a portfolio
    finals_ahead.after_save(rt)
    assert not Pool.made


def test_short_memory_postpones_the_work_and_a_problem_never_fails_a_save(career, monkeypatch, caplog):
    rt, append, _ = career
    _segment(append, "D1")
    monkeypatch.setattr(finals_ahead, "_room", lambda: False)
    finals_ahead.after_save(rt)
    assert not Pool.made
    monkeypatch.setattr(finals_ahead, "_room", lambda: True)
    finals_ahead.after_save(rt)
    assert len(rt.store.finals_ahead._answers) == 5
    _segment(append, "D2")
    monkeypatch.setattr(finals_ahead, "ProcessPoolExecutor", lambda **_: 1 / 0)
    finals_ahead.after_save(rt)
    assert "not started: ZeroDivisionError" in caplog.text


def test_real_children_give_no_answer_for_invalid_events_and_end(archive, career, monkeypatch):  # noqa: F811
    from concurrent.futures import ProcessPoolExecutor

    rt, append, decoded = career
    monkeypatch.setattr(finals_ahead, "ProcessPoolExecutor", ProcessPoolExecutor)
    _segment(append, "D1")
    finals_ahead.after_save(rt)
    ahead = rt.store.finals_ahead
    # The child uses the real strict model, for which these stand-ins are invalid.
    assert [future.result(60) for future in ahead._answers.values()] == [None] * 5
    child, = ahead._children
    child.join(30)
    assert not child.is_alive()
    assert _ids(rt, "D1:m4") == ["D1:m4"] and len(decoded) == 5


def test_closing_the_store_ends_a_working_child(career, monkeypatch):
    from concurrent.futures import ProcessPoolExecutor

    rt, append, _ = career
    monkeypatch.setattr(finals_ahead, "ProcessPoolExecutor", ProcessPoolExecutor)
    monkeypatch.setattr(archive_workers, "_match_ids", time.sleep)
    monkeypatch.setattr(archive_workers, "_Archive", lambda *_: 600)
    monkeypatch.setattr(ProcessPoolExecutor, "submit",
                        lambda self, work, source, _, original=ProcessPoolExecutor.submit: original(self, work, source))
    _segment(append, "D1")
    finals_ahead.after_save(rt)
    child, = rt.store.finals_ahead._children
    assert child.is_alive()
    started = time.monotonic()
    rt.store.close()
    assert not child.is_alive() and time.monotonic() - started < 30
    assert child not in multiprocessing.active_children()
