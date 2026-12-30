"""Checks of the growth tools that need no career. Run: python -m pytest tools/gen2_growth"""

import json
import zlib

import pytest

from tools.gen2_growth import model, play, summary


def test_fits_return_the_law_that_made_the_points():
    assert model.line({n: 7 + 3 * n for n in (1, 2, 5)}) == pytest.approx((7, 3))
    assert model.parabola({n: 7 + 3 * n + 2 * n * n for n in (1, 2, 3, 5)}) == pytest.approx((7, 3, 2))
    assert model.at((7, 3, 2), 10) == 237


def test_undetermined_fit_is_refused():
    with pytest.raises(ValueError, match="do not determine"):
        model.line({3: 1.0})


def test_older_runs_only_check_the_reading_fit():
    times = {str(n): {"open": {"wall_s": 10 + 50 * n}} for n in (1, 2, 3, 5)}
    columns = ["seasons", "open_s"]
    small = {"open_and_restore": {"columns": columns, "rows": [[10, 500]]}}
    large = {"open_and_restore": {"columns": columns, "rows": [[10, 5000]]}}
    one, two = (model.reading(times, old, "open", "open_s") for old in (small, large))
    assert one["modelled_s"] == two["modelled_s"]
    assert one["modelled_s"][100] == pytest.approx({"low": 5010, "middle": 5010, "high": 5010})
    assert (one["holdout"][10]["older_run_s"], two["holdout"][10]["older_run_s"]) == (500, 5000)


def test_repeated_scans_start_with_the_second_batch_of_finals():
    times = {str(n): {"open": {"wall_s": 10 + 50 * n}} for n in (1, 2, 3, 5)}
    old = {"open_and_restore": {"columns": ["seasons", "open_s"], "rows": []}}
    flat, again = (model.reading(times, old, "open", "open_s", rescan)["modelled_s"] for rescan in (0, 0.5))
    assert again[10]["middle"] - flat[10]["middle"] == pytest.approx(0.5 * 10 * 2)  # 4, 4 and 2 Finals
    assert again[100]["middle"] - flat[100]["middle"] == pytest.approx(0.5 * 100 * 24)


def test_mixed_log_is_refused(tmp_path):
    log = tmp_path / "log.jsonl"
    log.write_text("".join(json.dumps({"revision": f"rev-{n:06d}", "deflate_outside_save": 0}) + "\n" for n in (1, 3)))
    with pytest.raises(ValueError, match="uninterrupted"):
        summary.read(log)


def test_early_compression_writes_the_bytes_of_the_engine(monkeypatch):
    from beta_engine.experiment_gen2 import threaded_deflate

    monkeypatch.setenv(threaded_deflate.FLAG, "1")
    raw = b"".join(b'{"player_id":"P-%d","rally_seed":%d},' % (n % 977, n * 7919) for n in range(60_000))
    assert len(raw) > play.MIN_LAB_BYTES
    early = play.Early()
    early.engine = threaded_deflate
    assert early(raw) is None  # never queued, so the engine's own path stays in charge
    early.start(raw)
    body = early(raw)
    assert body == threaded_deflate.compress(raw, 6)
    assert zlib.decompress(body) == raw
    assert not early.started
