"""Tiny Entry observer tests, separate from a real career run."""

import cProfile
import sqlite3
from contextlib import closing
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import entry_evidence, prepared_application
from tools import bench_gen2_entry_draw as probe
from tools import make_gen2_entry_depth


def test_observer_counts_real_memo_hits_and_cleans_up_on_error(monkeypatch):
    def eligible(value):
        return value

    monkeypatch.setattr(prepared_application, "_reusable", eligible)
    original = entry_evidence.EntryEvidence.fact
    memo = entry_evidence.EntryEvidence()
    row = SimpleNamespace(command_id="c", result={"players": ["p"]})
    runtime = SimpleNamespace(signed=SimpleNamespace(receipts=[row]))
    counts = dict(facts={}, sql=0, select=0, prepared=0, fallback=0)
    with closing(sqlite3.connect(":memory:")) as db:
        with pytest.raises(RuntimeError, match="expected failure"):
            with probe._observe(SimpleNamespace(db=db), cProfile.Profile(), counts):
                for _ in range(2):
                    value = memo.fact(runtime, "c", "origin", "portfolio",
                                      lambda r: r.result, lambda data: tuple(data["players"]))
                    assert value == ("p",)
                assert prepared_application._reusable(True)
                assert not prepared_application._reusable(False)
                db.execute("SELECT 1").fetchone()
                raise RuntimeError("expected failure")
        db.execute("SELECT 2").fetchone()
    assert counts == dict(facts={"origin": {"hits": 1, "misses": 1}},
                          sql=1, select=1, prepared=1, fallback=1)
    assert prepared_application._reusable is eligible
    assert entry_evidence.EntryEvidence.fact is original


@pytest.mark.parametrize("version", [1, 2])
def test_identity_distinguishes_changed_from_newly_closed(version):
    portfolio = dict(schema_version=f"entry_portfolio_result.v{version}", applications=[{"id": 1}], changed=[])
    if version == 2:
        portfolio["closed"] = [{"applications": 3}, {"applications": 2}]
    result = {"entry": {"stage": "decide", "portfolio_result": portfolio}}
    receipt = SimpleNamespace(command_id="c", result=result, model_dump=lambda **_: result)
    runtime = SimpleNamespace(signed=SimpleNamespace(receipts=[receipt]), head_id="rev", head_root="root")
    (row,) = probe._identity(runtime, ["c"])["rows"]
    assert row["schema"] == portfolio["schema_version"]
    assert row["changed"] == 0 and row["applications"] == 1
    assert row["closed_lists"] == (2 if version == 2 else 0)
    assert row["closed_rows"] == (5 if version == 2 else 0)


def test_refuse_unknown_fixture_length_before_creation(tmp_path):
    with pytest.raises(ValueError, match="depth"):
        make_gen2_entry_depth.generate(tmp_path / "input", through=8)
    assert not (tmp_path / "input").exists()
