"""Large texts are compressed between Execute and Save: the same stored bytes, only for the very same text."""

import sqlite3
import zlib
from contextlib import closing, contextmanager
from time import sleep

import pytest

from beta_engine.application.calendar_tour_contracts import CalendarTourCommand
from beta_engine.experiment_gen2 import threaded_deflate
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

TEXT = "".join(f'{{"rally":{index}}},' for index in range(150_000))


@pytest.fixture(autouse=True)
def threaded(monkeypatch):
    monkeypatch.setenv(threaded_deflate.FLAG, "1")
    monkeypatch.setattr(threaded_deflate, "_cpu_budget", lambda: 4)
    monkeypatch.setattr(threaded_deflate, "DELAY_S", 0.01)


def _begun(ahead):
    """Wait until the planned work has started."""
    while True:
        with ahead._lock:
            if ahead._timer is None:
                return ahead
        sleep(0.005)


@pytest.mark.parametrize("text", (TEXT, TEXT.encode(), TEXT + "č"))
def test_the_body_is_the_one_of_an_ordinary_save(text):
    ahead = threaded_deflate.Ahead()
    ahead.start({"digest": text}, 6)
    _begun(ahead)
    raw = text if type(text) is bytes else text.encode()
    assert ahead.take("digest", text, 6) == threaded_deflate.compress(raw, 6)
    assert ahead.take("digest", text, 6) is None  # handed over once


def test_only_the_same_text_and_level_take_the_body():
    for digest, text, level in (("digest", "x" + TEXT[1:], 6), ("digest", "".join(list(TEXT)), 6),
                                ("digest", TEXT, 9), ("other", TEXT, 6)):
        ahead = threaded_deflate.Ahead()
        ahead.start({"digest": TEXT}, 6)
        assert _begun(ahead)._bodies["digest"][2]
        assert ahead.take(digest, text, level) is None


def test_small_texts_and_the_plain_form_wait_for_the_save(monkeypatch):
    ahead = threaded_deflate.Ahead()
    ahead.start({"digest": TEXT[:threaded_deflate.MIN_BYTES - 1]}, 6)
    monkeypatch.delenv(threaded_deflate.FLAG)
    ahead.start({"digest": TEXT}, 6)
    assert not ahead._bodies


def test_a_failure_leaves_the_work_to_the_save(monkeypatch):
    def failing(*_):
        raise MemoryError("injected")

    monkeypatch.setattr(threaded_deflate, "_part", failing)
    ahead = threaded_deflate.Ahead()
    ahead.start({"digest": TEXT}, 6)
    assert _begun(ahead)._bodies["digest"][2] and ahead.take("digest", TEXT, 6) is None
    for name in ("_pool", "threading"):  # no room in the pool, no thread for the delay
        with monkeypatch.context() as patch:
            patch.setattr(threaded_deflate, name, failing)
            ahead.start({"digest": TEXT}, 6)
            assert not _begun(ahead)._bodies


def test_a_save_before_the_delay_does_the_work_itself(monkeypatch):
    monkeypatch.setattr(threaded_deflate, "DELAY_S", 60)
    started = []
    monkeypatch.setattr(threaded_deflate, "_started", lambda *_: started.append(1))
    ahead = threaded_deflate.Ahead()
    ahead.start({"digest": TEXT}, 6)
    timer = ahead._timer
    assert ahead.take("digest", TEXT, 6) is None
    ahead.start({"other": TEXT}, 6)
    assert ahead._timer is timer  # one plan for all texts
    ahead.clear()
    timer.cancel()
    ahead._begin()
    assert not started and ahead._timer is None


@pytest.fixture(scope="module")
def career(tmp_path_factory):
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _migrate

    return _migrate(tmp_path_factory.mktemp("save_ahead"))


@contextmanager
def _opened(target):
    from beta_engine.experiment_gen2.portable.runtime_env import configured_l5_verification_env

    with (configured_l5_verification_env(), closing(L5Store(target, run_id="run")) as store,
          closing(L5Runtime.open(store, "run", "branch")) as rt):
        yield rt


def _round(rt, name):
    command = CalendarTourCommand(
        action="next-slot", command_id=name, expected_saved_head=rt.head_id, expected_checkpoint_fingerprint=rt.cp_fp,
        expected_tour_fingerprint=rt.tour_fingerprint, seed=231, operator_label="Admin", audit_reason="Reviewed")
    review = rt.preview_payload(command)
    rt.execute({"command": command.model_dump(mode="json"), "explicit_confirmation": True,
                "expected_preview_fingerprint": review["preview_fingerprint"]})
    _begun(rt.sink.ahead)


@pytest.fixture
def copy(career, tmp_path):
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _copy

    def copied(name):
        _copy(career, target := tmp_path / f"{name}.sqlite")
        return target

    return copied


@pytest.fixture
def small_parts(monkeypatch):
    """Every text of the small career counts as large. Returns how the Save got its bodies."""
    monkeypatch.setattr(threaded_deflate, "MIN_BYTES", 4096)
    sources, take = [], threaded_deflate.Ahead.take

    def noted(self, digest, text, level):
        body = take(self, digest, text, level)
        if len(text) >= threaded_deflate.MIN_BYTES:
            sources.append(body is not None)
        return body

    monkeypatch.setattr(threaded_deflate.Ahead, "take", noted)
    return sources


def _rows(path):
    with closing(sqlite3.connect(path)) as db:
        return {name: sorted(db.execute(f"SELECT * FROM {name}"), key=repr)
                for name, in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'l5_%'")}


def test_a_career_stores_the_same_bytes(copy, monkeypatch, small_parts):
    stored = []
    for name in ("ahead", "save"):
        if name == "save":
            monkeypatch.setattr(threaded_deflate.Ahead, "start", lambda *_: None)
        small_parts.clear()
        with _opened(target := copy(name)) as rt:
            for number in range(2):
                _round(rt, f"round-{number}")
                rt.save(f"saved-{number}")
                assert not rt.sink.ahead._bodies
        assert any(small_parts) == (name == "ahead")
        stored.append(_rows(target))
    assert stored[0] == stored[1] and stored[0]["l5_blobs"]
    for _, body in stored[0]["l5_blobs"]:
        zlib.decompress(body)


def test_a_second_step_without_a_save_drops_what_it_replaces(copy, small_parts):
    with _opened(copy("draft")) as rt:
        _round(rt, "round-0")
        first = set(rt.sink.ahead._bodies)
        _round(rt, "round-1")
        assert first and set(rt.sink.ahead._bodies) <= set(rt.sink.pending)
        rt.save("both")
        assert any(small_parts) and not rt.sink.ahead._bodies


def test_a_failed_save_can_be_repeated(copy, monkeypatch, small_parts):
    with _opened(target := copy("failed")) as rt:
        _round(rt, "round-0")
        put, failures = rt.store.put_revision, [OSError("disk full")]
        monkeypatch.setattr(rt.store, "put_revision", lambda header: put(header) if not failures else _raise(failures.pop()))
        with pytest.raises(OSError, match="disk full"):
            rt.save("saved-0")
        rt.save("saved-0")
    with _opened(other := copy("plain")) as rt:
        _round(rt, "round-0")
        rt.save("saved-0")
    assert _rows(target) == _rows(other)


def _raise(error):
    raise error


def test_a_reload_and_a_close_end_the_work(copy, small_parts):
    with _opened(copy("closed")) as rt:
        _round(rt, "round-0")
        left = rt.sink.ahead
        assert left._bodies
        rt._load_head(semantic=rt._semantic)
        assert not left._bodies and not rt.sink.ahead._bodies
    with _opened(copy("left")) as rt:
        _round(rt, "round-0")
        left = rt.sink.ahead
    assert not left._bodies


def test_a_recovered_draft_prepares_nothing(copy, small_parts):
    with _opened(target := copy("recovered")) as rt:
        _round(rt, "round-0")
        assert rt.sink.ahead._bodies
    with _opened(target) as rt:
        assert rt.pending and not rt.sink.ahead._bodies
        rt.save("saved-0")
        assert small_parts and not any(small_parts)
