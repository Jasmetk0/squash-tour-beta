"""The hybrid and FAX must jointly retain failure ordering and store ownership."""
from types import SimpleNamespace
import pytest


def test_rejected_plan_closes_source_before_allocating_output(monkeypatch, tmp_path):
    from beta_engine.experiment_gen2 import l2, runtime_l5, saved_draw

    calls = []
    output = tmp_path / "should-not-exist"
    source = SimpleNamespace(close=lambda: calls.append("source closed"))
    runtime = SimpleNamespace(pending=False, close=lambda: calls.append("runtime closed"))
    monkeypatch.setattr(l2, "L2Store", lambda _: source)
    monkeypatch.setattr(runtime_l5.L2Runtime, "open", lambda *args, **kwargs: runtime)

    def reject(current, events):
        assert current is runtime and events == (("2000/2001", "004"),)
        calls.append("capture")
        raise ValueError("invalid draw inputs")

    monkeypatch.setattr(saved_draw, "capture_migration_plans", reject)
    with pytest.raises(ValueError, match="invalid draw inputs"):
        runtime_l5.migrate_from_l2("input", output, saved_draw_events=(("2000/2001", "004"),))
    assert calls == ["capture", "runtime closed", "source closed"]
    assert not output.exists()


def test_no_saved_draw_capture_without_semantic_verification(tmp_path):
    from beta_engine.experiment_gen2.runtime_l5 import G2Unsupported, migrate_from_l2

    with pytest.raises(G2Unsupported, match="Saved Draw migration requires semantic"):
        migrate_from_l2(tmp_path / "absent", tmp_path / "output", semantic=False,
                        saved_draw_events=(("2000/2001", "004"),))
