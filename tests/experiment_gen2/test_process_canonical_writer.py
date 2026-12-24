"""The compiled canonical writer outside an internal step: off by default, exact bytes when asked for."""

import json
import threading

import pytest
from pydantic import BaseModel

from beta_engine.domain import canonical_records
from beta_engine.domain.matches.content_hash import canonical_sha256
from beta_engine.domain.run_packages import RunPackageState
from beta_engine.experiment_gen2 import native_encoding
from beta_engine.experiment_gen2.native_encoding import LocalWriter, active_writer

VALUE = {"ž": [1, 1.0, True, None, -0.0], "a": {"b\n": "𝄞"}}
TEXT = json.dumps(VALUE, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


@pytest.fixture
def configured(monkeypatch):
    def configure(mode):
        if mode is None:
            monkeypatch.delenv(canonical_records.PROCESS_WRITER_SETTING, raising=False)
        else:
            monkeypatch.setenv(canonical_records.PROCESS_WRITER_SETTING, mode)
        monkeypatch.setattr(canonical_records, "_process_writer", canonical_records._UNREAD)
        return canonical_records.current_writer()
    return configure


@pytest.fixture
def built():
    return pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")


@pytest.mark.parametrize("mode", [None, "", "off"])
def test_the_ordinary_encoder_stays_the_default(configured, mode):
    assert configured(mode) is None
    assert canonical_records.canonical_bytes(VALUE) == TEXT


def test_an_unknown_mode_is_refused(configured):
    with pytest.raises(RuntimeError, match="Unknown compiled canonical mode"):
        configured("true")


def test_a_missing_build_falls_back_but_cannot_verify(configured, monkeypatch):
    def missing():
        raise ImportError("not built")

    monkeypatch.setattr(native_encoding, "_load", missing)
    assert configured("on") is None
    assert canonical_records.canonical_bytes(VALUE) == TEXT
    with pytest.raises(RuntimeError, match="requires the compiled canonical writer"):
        configured("verify")


@pytest.mark.parametrize("mode", ["on", "verify"])
def test_every_thread_gets_the_same_bytes(configured, built, mode):
    configured(None)
    state = RunPackageState(run_id="běh", branch_id="b")
    expected = canonical_sha256(VALUE), canonical_records.dumped_bytes(state)
    writer = configured(mode)
    found = []

    def work():
        found.append((canonical_records.canonical_bytes(VALUE), canonical_sha256(VALUE), canonical_records.dumped_bytes(state)))

    work()
    thread = threading.Thread(target=work)
    thread.start()
    thread.join()
    assert found == [(TEXT, *expected)] * 2
    assert writer.stats["calls"] == 6 and writer.stats["models"] == 2
    assert writer.stats.get("verified", 0) == (6 if mode == "verify" else 0)
    # A value the writer declines still gets, or fails with, the ordinary encoding.
    assert canonical_records.canonical_bytes({"x": float("inf")}) == b'{"x":Infinity}'
    with pytest.raises(TypeError):
        canonical_records.canonical_bytes({"x": object()})


def test_verification_reports_different_bytes(configured, monkeypatch):
    monkeypatch.setattr(native_encoding, "_load", lambda: lambda value: b"bad")
    monkeypatch.setattr(native_encoding, "_load_models", lambda: None)
    configured("verify")
    with pytest.raises(ValueError, match="encoding mismatch"):
        canonical_records.canonical_bytes(VALUE)


def test_an_internal_step_may_insist_on_the_ordinary_encoder(configured, monkeypatch):
    monkeypatch.setattr(native_encoding, "_load", lambda: lambda value: b"bad")
    monkeypatch.setattr(native_encoding, "_load_models", lambda: None)
    configured("on")
    assert canonical_records.canonical_bytes(VALUE) == b"bad"
    with active_writer(None):
        assert canonical_records.canonical_bytes(VALUE) == TEXT
        with active_writer(LocalWriter(lambda value: b"step", False, {})):
            assert canonical_records.canonical_bytes(VALUE) == b"step"
            with active_writer(None):
                assert canonical_records.canonical_bytes(VALUE) == TEXT
        assert canonical_records.canonical_bytes(VALUE) == TEXT
    assert canonical_records.canonical_bytes(VALUE) == b"bad"


def test_the_internal_runtime_ignores_the_process_setting(monkeypatch):
    import os

    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    monkeypatch.setattr(os, "environ", {canonical_records.PROCESS_WRITER_SETTING: "on"})
    configure_internal_runtime()
    assert canonical_records.PROCESS_WRITER_SETTING not in os.environ


def test_an_object_with_its_own_dump_keeps_it(configured, built):
    class Own(BaseModel):
        x: int = 1

        def model_dump(self, **_):
            return {"own": True}

    class Plain:
        def model_dump(self, mode):
            return {"plain": mode}

    configured("on")
    assert canonical_records.dumped_bytes(Own()) == b'{"own":true}'
    assert canonical_records.dumped_bytes(Plain()) == b'{"plain":"json"}'


def test_an_internal_step_uses_its_own_writer(configured, built):
    configured("on")
    stats = {}
    with active_writer(LocalWriter(built.encode, True, stats)):
        assert canonical_records.canonical_bytes(VALUE) == TEXT
    assert stats["calls"] == 1
