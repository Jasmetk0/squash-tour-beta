"""Small orchestration checks; no repeated native process or large fixture."""

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest

from beta_engine.api import gen2_admin
from tools.gen2_controlled_bench import cold_saved_inspect


def test_startup_only_observes_lifespan_without_sending_admin_get(monkeypatch, tmp_path):
    pending = []
    runtime = SimpleNamespace(run_id="run", pointer_id="branch", head_id="head", head_root="root", pending=pending,
                              tour_fingerprint="tour", cp_fp="checkpoint",
                              counters=SimpleNamespace(as_dict=lambda: {"headers_read": 7}))
    entered = []

    @asynccontextmanager
    async def lifespan(app):
        entered.append("entered")
        yield
        entered.append("closed")

    app = SimpleNamespace(state=SimpleNamespace(gen2=runtime), router=SimpleNamespace(lifespan_context=lifespan))
    monkeypatch.setattr(gen2_admin, "create_gen2_admin_app", lambda *_args: app)

    async def no_get(*_args):
        pytest.fail("startup-only must not trigger the full inspection path")

    monkeypatch.setattr(cold_saved_inspect, "get", no_get)
    local_file = tmp_path / "synthetic.sqlite"
    proof = asyncio.run(cold_saved_inspect.observe(local_file, "run", "branch", "head", expected_root="root",
                                                   startup_only=True, profile=True))
    assert entered == ["entered", "closed"]
    assert proof["startup_ledger_counters"] == {"headers_read": 7}
    assert proof["tour_fingerprint"] == "tour" and proof["checkpoint_fingerprint"] == "checkpoint"
    assert proof["full_get_executed"] is False
    assert "cold_get" not in proof
    assert proof["app_construction"]["wall_s"] >= 0
    assert proof["startup"]["cpu_s"] >= 0

    with pytest.raises(ValueError, match="exact clean Saved"):
        asyncio.run(cold_saved_inspect.observe(local_file, "run", "branch", "head", expected_root="wrong",
                                              startup_only=True, profile=False))
