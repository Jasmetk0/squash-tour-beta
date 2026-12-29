"""Offline and measurement contracts for the FAX window and acceptance probe."""

import hashlib
import json
from types import SimpleNamespace

import pytest

from tools.gen2_perf_lab import fax_window as lab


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
    assert lab.run(source, reports=reports)["proof"]["ok"]


def test_window_refuses_a_missed_save(monkeypatch, source):
    def bench(**options):
        lab.fax._exec_and_save(SimpleNamespace(), "slot", "c", save_id="1")
        pytest.fail("A failed Save must stop measurement")

    monkeypatch.setattr(lab.fax, "_exec_and_save", lambda *args, **kwargs: {})
    monkeypatch.setattr(lab.fax, "configure_benchmark_runtime", lambda: None)
    monkeypatch.setattr(lab.fax, "run_benchmark", bench)
    with pytest.raises(RuntimeError, match="advance"):
        lab.run(source, target=66)
