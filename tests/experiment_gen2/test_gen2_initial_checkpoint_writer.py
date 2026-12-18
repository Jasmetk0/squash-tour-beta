"""The opt-in encoder may substitute bytes only for one authenticated cold hash call."""

from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import native_encoding
from beta_engine.experiment_gen2.l5hash import CheckpointHash, Sha256State
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime


def _checkpoint():
    own = SimpleNamespace(model_dump=lambda mode: {"message": "říční", "point": -0.0})
    cached = SimpleNamespace(model_dump=lambda mode: {"message": "cached"})
    unknown = SimpleNamespace(model_dump=lambda mode: {"message": "not in decoded store"})
    cp = SimpleNamespace(run_id="run", branch_id="branch", schema_version="test", events=(own, cached, unknown))
    default_calls = []

    def reference(event):
        default_calls.append(event)
        return u_text(event.model_dump(mode="json"))

    def hashed():
        return CheckpointHash(Sha256State().update(b'{"events":['), 0, reference)

    probe = SimpleNamespace(
        run_id="run", branch_id="branch", pointer_id="branch", head_id="head", head_root="root",
        cp=cp, cp_hash=hashed(), _native_writer=None, _slot_encoding=None, _event_text=reference,
        _digests={id(own): (own, "signed", None), id(cached): (cached, "signed-cached", reference(cached))},
    )
    probe.cp_fingerprint = lambda current: probe.cp_hash.fingerprint(current)
    baseline = hashed().fingerprint(cp)
    default_calls.clear()
    return cp, probe, baseline, default_calls


@pytest.mark.parametrize("fallback", (False, True))
def test_initial_checkpoint_uses_only_known_authenticated_event_and_preserves_digest(fallback):
    cp, probe, expected, default_calls = _checkpoint()
    writers = []

    def encode(value):
        writers.append(value)
        return None if fallback else u_text(value).encode("utf-8")

    assert L5Runtime._initial_checkpoint_fingerprint(probe, cp, ("head", "root"), encode) == expected
    assert writers == [{"message": "říční", "point": -0.0}]
    assert default_calls == list(cp.events[1:])
    assert probe.cp_hash.text_of == probe._event_text
    # Warm fingerprint should be the exact unchanged prefix without invoking the optional writer.
    assert L5Runtime._initial_checkpoint_fingerprint(probe, cp, ("head", "root"), encode) == expected
    assert len(writers) == 1


@pytest.mark.parametrize("excluded", ("no-writer", "external-revision", "wrong-head", "fork", "slot", "command"))
def test_other_positions_never_use_the_cold_writer(excluded):
    cp, probe, expected, default_calls = _checkpoint()
    head = ("head", "root")
    writer = lambda _: pytest.fail("cold writer was used outside the initial signed owner")
    if excluded == "no-writer":
        writer = None
    elif excluded == "external-revision":
        head = None
    elif excluded == "wrong-head":
        head = ("foreign", "root")
    elif excluded == "fork":
        probe.pointer_id = "fork"
    elif excluded == "slot":
        probe._slot_encoding = object()
    elif excluded == "command":
        probe._native_writer = object()
    assert L5Runtime._initial_checkpoint_fingerprint(probe, cp, head, writer) == expected
    assert default_calls == list(cp.events)


def test_mismatched_bytes_never_return_a_fingerprint_and_callback_does_not_escape():
    cp, probe, _, _ = _checkpoint()
    strict = native_encoding.LocalWriter(lambda _: b"{}", True, {})
    with pytest.raises(ValueError, match="Native canonical encoding mismatch"):
        L5Runtime._initial_checkpoint_fingerprint(probe, cp, ("head", "root"), strict)
    assert probe.cp_hash.text_of == probe._event_text
    assert not probe.cp_hash.chain


def test_explicit_cold_unavailable_modes_and_command_configuration_are_independent(monkeypatch):
    def unavailable():
        raise ImportError("not compiled")
    monkeypatch.setattr(native_encoding, "_load", unavailable)
    monkeypatch.setenv("G2_CPP_CANONICAL", "off")
    assert native_encoding.configured_checkpoint_writer("off", None) is None
    assert native_encoding.configured_checkpoint_writer("on", None) is None
    with pytest.raises(RuntimeError, match="compiled canonical writer"):
        native_encoding.configured_checkpoint_writer("verify", None)
    with pytest.raises(ValueError, match="invalid initial checkpoint writer mode"):
        native_encoding.configured_checkpoint_writer("surprise", None)
    assert native_encoding.configured_writer(None) is None

    calls = []
    monkeypatch.setattr(native_encoding, "_load", lambda: lambda value: calls.append(value) or u_text(value).encode())
    store = SimpleNamespace(initial_checkpoint_encoding_stats={}, serial_encoding_stats={})
    cold = native_encoding.configured_checkpoint_writer("verify", store)
    assert cold({"id": "cold"}) == b'{"id":"cold"}'
    assert store.initial_checkpoint_encoding_stats["verified"] == 1
    assert store.serial_encoding_stats == {}
    assert calls == [{"id": "cold"}]


def test_api_mode_rejects_active_reader_migrated_and_invalid_request(monkeypatch, tmp_path):
    from beta_engine.api import gen2_admin

    database = tmp_path / "not-a-career.sqlite"
    database.touch()
    with pytest.raises(ValueError, match="invalid initial checkpoint writer mode"):
        gen2_admin.create_gen2_admin_app(database, "run", "branch", cold_checkpoint_writer_mode="surprise")
    monkeypatch.setenv("SQUASH_GEN2_READ_V2", "1")
    with pytest.raises(ValueError, match="dedicated Gen II"):
        gen2_admin.create_gen2_admin_app(database, "run", "branch", cold_checkpoint_writer_mode="verify")
    monkeypatch.delenv("SQUASH_GEN2_READ_V2")
    monkeypatch.setattr(gen2_admin, "check_store", lambda *_: {"payload_schema_version": "migrated"})
    with pytest.raises(ValueError, match="requires a native Gen II Tour"):
        gen2_admin.create_gen2_admin_app(database, "run", "branch", cold_checkpoint_writer_mode="verify")


@pytest.mark.parametrize("extra, env", [
    (["--engine", "gen1"], None), (["--web"], None), ([], "1"),
])
def test_only_dedicated_local_cli_accepts_the_optional_writer(tmp_path, monkeypatch, capsys, extra, env):
    import sys

    from beta_engine.experiment_gen2 import internal

    database = tmp_path / "not-a-career.sqlite"
    database.touch()
    monkeypatch.delenv("SQUASH_GEN2_READ_V2", raising=False)
    if env is not None:
        monkeypatch.setenv("SQUASH_GEN2_READ_V2", env)
    monkeypatch.setattr(sys, "argv", ["internal", "serve", str(database), "--run", "run", "--branch", "branch",
                                     "--initial-checkpoint-writer", "verify", *extra])
    with pytest.raises(SystemExit) as result:
        internal.main()
    assert result.value.code == 2
    assert "dedicated Gen II local API" in capsys.readouterr().err
