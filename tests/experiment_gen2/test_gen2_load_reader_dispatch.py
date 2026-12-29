"""Force fast and in-flight completions without wall-time assumptions or subprocesses."""

from concurrent.futures import Future
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import load_readers


def _reader(monkeypatch, submit, waiting, hinted):
    pool = SimpleNamespace(submit=submit, shutdown=lambda **_: None)
    monkeypatch.setattr(load_readers, "ProcessPoolExecutor", lambda **_: pool)
    monkeypatch.setattr(load_readers, "end_readers", lambda _: None)
    return load_readers._LoadReaders(object(), waiting, hinted, 1)


def _answer(*names):
    return names, b"digest"


def test_finished_before_callback_skips_only_the_satisfied_segment(monkeypatch):
    submitted = []

    def submit(function, digest):
        submitted.append(digest)
        future = Future()
        future.set_result(_answer(digest))
        return future

    reader = _reader(
        monkeypatch,
        submit,
        {"A1": "A", "B1": "B", "A2": "A", "A3": "A", "B2": "B", "B3": "B"},
        {"A": {"A1"}, "B": {"B1", "B2"}},
    )
    try:
        assert submitted == ["A1", "B1", "B2"]
        for digest in submitted:
            assert reader.answer(digest, None) == _answer(digest)
        # A stale index may still make the caller need a skipped digest.
        assert reader.answer("A3", None) is None
    finally:
        reader.stop()


@pytest.mark.parametrize("already_running", [True, False])
def test_last_hint_completed_during_submission(monkeypatch, already_running):
    tasks = {}

    def submit(function, digest):
        future = tasks[digest] = Future()
        if digest == "second":
            if already_running:
                assert future.set_running_or_notify_cancel()
            tasks["first"].set_result(_answer("final"))
        return future

    reader = _reader(
        monkeypatch,
        submit,
        dict.fromkeys(["first", "second", "third"], "s"),
        {"s": {"final"}},
    )
    try:
        assert list(tasks) == ["first", "second"]
        assert tasks["second"].cancelled() is not already_running
        if already_running:
            tasks["second"].set_result(_answer("other"))
        assert reader.answer("first", None) == _answer("final")
        assert reader.answer("second", None) == (
            _answer("other") if already_running else None
        )
        assert reader.answer("third", None) is None
    finally:
        reader.stop()


def test_a_failed_or_empty_answer_does_not_end_the_search(monkeypatch):
    submitted = []

    def submit(function, digest):
        submitted.append(digest)
        future = Future()
        if digest == "lost":
            future.set_exception(ValueError())
        elif digest == "unknown":
            future.set_result(None)
        else:
            future.set_result(_answer(digest))
        return future

    reader = _reader(
        monkeypatch,
        submit,
        dict.fromkeys(["lost", "unknown", "final", "unused"], "s"),
        {"s": {"final"}},
    )
    try:
        assert submitted == ["lost", "unknown", "final"]
        assert reader.answer("lost", None) is None
        # The failure shuts down the pool. Revalidate locally even the later success.
        assert reader.answer("final", None) is None
    finally:
        reader.stop()


def test_cancel_callbacks_do_not_deadlock_or_cross_segments(monkeypatch):
    tasks = {}

    def submit(function, digest):
        future = tasks[digest] = Future()
        return future

    reader = _reader(
        monkeypatch,
        submit,
        {"one": "s", "two": "s", "other": "t"},
        {"s": {"won"}, "t": {"won"}},
    )
    try:
        tasks["one"].set_result(_answer("won"))
        assert tasks["two"].cancelled()
        assert not tasks["other"].done()
        tasks["other"].set_result(_answer("won"))
        assert reader.answer("other", None) == _answer("won")
    finally:
        reader.stop()


def test_cancel_after_publish_before_callback_registration(monkeypatch):
    first = Future()

    class CompletingFuture(Future):
        def add_done_callback(self, callback):
            first.set_result(_answer("final"))
            super().add_done_callback(callback)

    second = CompletingFuture()
    queued = {"first": first, "second": second}
    reader = _reader(
        monkeypatch,
        lambda function, digest: queued[digest],
        dict.fromkeys(queued, "s"),
        {"s": {"final"}},
    )
    try:
        assert second.cancelled()
        assert reader.answer("first", None) == _answer("final")
        assert reader.answer("second", None) is None
    finally:
        reader.stop()
