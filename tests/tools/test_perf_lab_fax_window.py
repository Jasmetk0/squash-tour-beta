"""Offline and measurement contracts for the FAX window and acceptance probe."""

import hashlib
import json
import sys
from types import SimpleNamespace

import pytest

from tools.gen2_perf_lab import fax_window as lab


def test_settings_include_explicit_controls_without_paths_or_secrets(monkeypatch):
    keep = {
        "SQUASH_GEN2_PROFILE": "fast",
        "SQUASH_GEN2_SHARED_FIELD_SETS": "1",
        "SQUASH_GEN2_COMPACT_HISTORY": "0",
        "SQUASH_GEN2_MAX_READERS": "1",
        "SQUASH_GEN2_SLOT_WORKERS": "1",
        "BETA_ENGINE_MATCH_WORKERS": "0",
    }
    for key, value in keep.items():
        monkeypatch.setenv(key, value)
    for suffix in ("VERIFIED_HEADS_KEY", "DATABASE", "RUN_ID", "DENSE_ARCHIVE"):
        monkeypatch.setenv("SQUASH_GEN2_" + suffix, "secret")
    settings = lab._settings()
    assert keep.items() <= settings.items()
    assert "secret" not in json.dumps(settings)


def test_observe_real_choices_without_selecting_another_backend(monkeypatch, tmp_path):
    from beta_engine.experiment_gen2 import native_math, native_module

    marker = object()

    def select(stream, *, replay):
        return marker if stream == "accelerated" else None

    monkeypatch.setattr(native_math, "accelerator", select)
    with lab._math_calls() as counts:
        assert native_math.accelerator("accelerated", replay=False) is marker
        assert native_math.accelerator("other", replay=False) is None
        assert native_math.accelerator("other", replay=True) is None
    assert counts == {"native": 1, "fallback": 1, "replay": 1}
    assert native_math.accelerator is select
    path = tmp_path / "module"
    path.write_bytes(b"fixture")
    module = SimpleNamespace(__file__=str(path))
    monkeypatch.setitem(
        sys.modules, "beta_engine.experiment_gen2._g2_canonical", module
    )
    monkeypatch.setattr(native_module, "native_module", lambda: module)
    runtime = lab._runtime(counts)
    assert runtime["native_binary_sha256"] == hashlib.sha256(b"fixture").hexdigest()
    assert runtime["sport_math_available"] is True
    assert runtime["sport_math_calls"] == counts


def test_observer_restores_dispatch_even_on_replay_error(monkeypatch):
    from beta_engine.experiment_gen2 import native_math

    def wrong(stream, *, replay):
        return object()

    monkeypatch.setattr(native_math, "accelerator", wrong)
    with pytest.raises(RuntimeError, match="Replay"), lab._math_calls():
        native_math.accelerator("v3", replay=True)
    assert native_math.accelerator is wrong


def test_worker_results_count_only_successful_answers_and_restore_hook(monkeypatch):
    from beta_engine.experiment_gen2.match_workers import MatchWorkers

    def answer(self, result, *, success=True):
        if not success:
            raise ValueError("invalid answer")
        if result is not None:
            self.played += 1
        return result

    monkeypatch.setattr(MatchWorkers, "_result", answer)
    worker = object.__new__(MatchWorkers)
    worker.played = 7
    expected = object()
    with lab._worker_results() as counts:
        assert worker._result(expected) is expected
        with pytest.raises(ValueError, match="invalid answer"):
            worker._result(expected, success=False)
        with pytest.raises(RuntimeError, match="worker counter"):
            worker._result(None)
        assert counts == {"taken": 1}
    assert worker.played == 8 and MatchWorkers._result is answer


def test_probe_never_loads_an_unused_binary(monkeypatch):
    from beta_engine.experiment_gen2 import native_module

    monkeypatch.delitem(
        sys.modules, "beta_engine.experiment_gen2._g2_canonical", raising=False
    )
    monkeypatch.setattr(
        native_module, "native_module", lambda: pytest.fail("late load")
    )
    report = lab._runtime({"native": 0, "fallback": 0, "replay": 0})
    assert report["native_binary_sha256"] is None
    assert report["sport_math_available"] is False


@pytest.fixture
def source(tmp_path):
    source = tmp_path / "source.sqlite"
    source.write_bytes(b"fixture")
    source.with_suffix(".meta.json").write_text('{"run_id":"r","branch_id":"b"}')
    return source


@pytest.mark.parametrize("kind", ["sidecar", "destination", "metadata", "mutation"])
def test_private_copy_is_exclusive_and_the_input_is_preserved(source, tmp_path, kind):
    keep = tmp_path / "keep"
    if kind == "sidecar":
        source.with_name("source.sqlite-wal").touch()
    if kind == "destination":
        keep.mkdir()
    if kind == "metadata":
        source.with_suffix(".meta.json").write_text("{}")
    with (
        pytest.raises((ValueError, FileExistsError, RuntimeError)),
        lab._private(source, keep) as (path, _),
    ):
        assert kind == "mutation"
        path.write_bytes(b"private")
        source.with_suffix(".meta.json").write_text('{"run_id":"r","branch_id":"c"}')
    assert source.read_bytes() == b"fixture"


def test_window_records_every_saved_response_and_uses_original_time_intervals(
    source, monkeypatch, tmp_path
):
    class Runtime:
        def save(self, revision_id):
            self.head_id = revision_id
            self.head_root = "root-" + revision_id

    def execute(rt, action, command_id, *, save_id):
        rt.save(save_id)
        return {"result": command_id}

    def bench(db_path, **options):
        assert options == {
            "sport_rng_v3": True,
            "open_next_season": True,
            "target_ordinal": 66,
            "verify_reopen_restore": False,
            "verbose": False,
        }
        db_path.write_bytes(b"saved")
        rt = Runtime()
        for i in ("1", "2"):
            assert lab.fax._exec_and_save(rt, "slot", i, save_id=i) == {"result": i}
        return {
            "integrity": {"final_head_id": "2", "final_head_root": "root-2"},
            "phase_timers": {"action:slot_n": 2, "save_s": 0.1},
        }

    monkeypatch.setattr(lab.fax, "L5Runtime", Runtime)
    monkeypatch.setattr(lab.fax, "_exec_and_save", execute)
    monkeypatch.setattr(lab.fax, "configure_benchmark_runtime", lambda: None)
    monkeypatch.setattr(lab.fax, "run_benchmark", bench)
    result = lab.run(source, target=66, keep=tmp_path / "keep")
    assert result["source_sha256"] == hashlib.sha256(b"fixture").hexdigest()
    assert result["output_sha256"] == hashlib.sha256(b"saved").hexdigest()
    expected = [
        [i, "slot", "root-" + i, lab.fax.canonical_hash({"result": i})]
        for i in ("1", "2")
    ]
    assert result["witnesses"] == expected
    assert result["worker_results"] == 0
    assert (
        result["command_digest"]
        == hashlib.sha256(
            json.dumps(expected, separators=(",", ":")).encode()
        ).hexdigest()
    )
    assert len(result["commands"]) == 2
    for cmd in result["commands"]:
        assert cmd["wall_ns"] >= cmd["save"]["wall_ns"] >= 0
        assert cmd["cpu_ns"] >= cmd["save"]["cpu_ns"] >= 0
    assert lab.fax._exec_and_save is execute
    assert source.read_bytes() == b"fixture"


def test_acceptance_keeps_rollover_inventory_and_both_paired_reports(
    source, monkeypatch, tmp_path
):
    from tools.rng_v3 import accept_fax

    reports = tmp_path / "closing.json", tmp_path / "rollover.json"
    for i, path in enumerate(reports):
        path.write_text(json.dumps({"id": i}))

    def accept(db, **options):
        assert db != source and db.read_bytes() == source.read_bytes()
        assert options == {
            "rollover": True,
            "logs": True,
            "reports": ({"id": 0}, {"id": 1}),
        }
        return {"ok": True}

    monkeypatch.setattr(accept_fax, "accept", accept)
    result = lab.run(source, reports=reports)
    assert result["proof"]["ok"]
    assert result["settings"] == lab._settings()
    assert "witnesses" not in result


def test_record_switches_active_during_replay_separately(source, monkeypatch, tmp_path):
    from tools.rng_v3 import accept_fax

    report = tmp_path / "report.json"
    report.write_text("{}")
    key = "SQUASH_GEN2_SHARED_FIELD_SETS"
    monkeypatch.delenv(key, raising=False)

    def accept(db, **options):
        with monkeypatch.context() as during:
            during.setenv(key, "1")
            return accept_fax._replay(None)

    monkeypatch.setattr(accept_fax, "accept", accept)
    monkeypatch.setattr(accept_fax, "_replay", lambda store: {"steps": 0, "revisions": 0})
    result = lab.run(source, reports=(report, report), replay_phases=True)
    assert result["breakdown"]["replay_settings"][key] == "1"
    assert key not in result["settings"]


def test_window_refuses_a_missed_save(monkeypatch, source):
    def bench(**options):
        lab.fax._exec_and_save(SimpleNamespace(), "slot", "c", save_id="1")
        pytest.fail("A failed Save must stop measurement")

    monkeypatch.setattr(lab.fax, "_exec_and_save", lambda *args, **kwargs: {})
    monkeypatch.setattr(lab.fax, "configure_benchmark_runtime", lambda: None)
    monkeypatch.setattr(lab.fax, "run_benchmark", bench)
    with pytest.raises(RuntimeError, match="advance"):
        lab.run(source, target=66)
