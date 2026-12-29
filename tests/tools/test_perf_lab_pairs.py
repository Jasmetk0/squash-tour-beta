"""Pair deltas are adjacent run contrasts. An output mismatch invalidates the run."""

import copy

import pytest

from tools.gen2_perf_lab import pairs


def _audit(wall=10):
    return {
        "schema": "gen2.lab.checkpoint.v1",
        "operation": "audit",
        "source_sha256": "db",
        "head": ["r2", "root"],
        "result": {"fingerprint": "checkpoint"},
        "counters": {"blobs_read": 25},
        "cpus": 2,
        "python": "3.12.14",
        "sqlite": "3.53.1",
        "zlib": "1.3.2",
        "db_bytes": 100,
        "duration": {"wall_ns": wall, "cpu_ns": 10},
        "peak_rss_kib": 25,
    }


def _open():
    return {
        "mode": "time",
        "identity": {"source": {"head": ["rev", "root"]}},
        "writer_context": {"binary": "sha"},
        "samples": {
            name: {"counters": {"calls": 3}, "wall": 1.1, "cpu": 1.0, "peak_kib": 20}
            for name in ("fresh", "inspect")
        },
    }


def _window():
    return {
        "schema": "gen2.lab.fax_window.v1",
        "source_sha256": "db",
        "hash_seed": "0",
        "output_sha256": "out",
        "command_digest": "responses",
        "peak_rss_kib": 40,
        "commands": [
            {
                "revision": "new",
                "action": "next-slot",
                "wall_ns": 100,
                "cpu_ns": 110,
                "save": {"wall_ns": 3, "cpu_ns": 4},
            }
        ],
        "benchmark": {
            "config": {},
            "combined_digest": "combined",
            "saved_state_digest": "state",
            "integrity": {"final_head_id": "new"},
            "sporting_counts": {"total_matches_played": 10},
            "sqlite": {"db_bytes_after_checkpoint": 500},
            "totals": {"total_wall_s": 0.1, "total_cpu_s": 0.11},
            "phase_timers": {"action:next-slot_n": 1},
        },
    }


def test_keeps_raw_values_and_pairs_in_both_directions():
    raw = [10, 5, 40, 20, 200, 100, 40, 10]
    result = pairs.summarize([_audit(v) for v in raw])
    assert result["order"] == "ABBABAAB"
    assert result["metrics"]["wall_ns"] == {
        "raw": raw,
        "median_a": 30,
        "median_b": 25,
        "change_pct": -16.6667,
        "paired_pct": [-50, 100, 100, -75],
    }


@pytest.mark.parametrize(
    ("factory", "key", "expected"),
    [
        (_window, "save_cpu_ns", 4),
        (_window, "slot_wall_ns", 100),
        (_open, "inspect_wall_s", 1.1),
    ],
)
def test_measures_the_indicated_scope(factory, key, expected):
    result = pairs.summarize([factory() for _ in range(8)])
    assert result["metrics"][key]["raw"] == [expected] * 8


@pytest.mark.parametrize(
    ("factory", "path", "changed"),
    [
        (_audit, ("head", 1), "different"),
        (_audit, ("cpus",), 1),
        (_audit, ("counters", "blobs_read"), 28),
        (_audit, ("result", "fingerprint"), "damaged"),
        (_audit, ("duration", "cpu_ns"), float("nan")),
        (_audit, ("peak_rss_kib",), False),
        (_window, ("profile",), {}),
        (_window, ("command_digest",), "different"),
        (_window, ("output_sha256",), "repacked"),
        (_window, ("commands", 0, "revision"), "older"),
        (_window, ("benchmark", "phase_timers", "action:next-slot_n"), 2),
        (_open, ("mode",), "profile"),
        (_open, ("samples", "fork"), {"cpu": 2}),
        (_open, ("writer_context", "binary"), "other"),
        (_open, ("identity", "source", "head", 1), "damaged"),
    ],
)
def test_refuses_unlike_samples(factory, path, changed):
    reference = factory()
    reports = [copy.deepcopy(reference) for _ in range(8)]
    target = reports[5]
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = changed
    with pytest.raises(ValueError):
        pairs.summarize(reports)


def test_refuses_reused_file_and_incomplete_series(tmp_path):
    with pytest.raises(ValueError, match="eight"):
        pairs.summarize([_audit()] * 7)
    sample = tmp_path / "run.json"
    sample.touch()
    with pytest.raises(ValueError, match="separate"):
        pairs.main([sample] * 8)


def _runtime(arm):
    return {
        "affinity": [1, 2],
        "python": "3.12.14",
        "sqlite": "3.53.1",
        "zlib": "1.3.2",
        "native_binary_sha256": arm.lower() * 64,
        "sport_math_available": arm == "B",
        "sport_math_calls": {
            "native": 0 if arm == "A" else 11,
            "fallback": 11 if arm == "A" else 0,
            "replay": 0,
        },
    }


def test_window_keeps_arm_evidence_and_supports_historical_reports():
    reports = [_window() for _ in pairs.ORDER]
    original = pairs.summarize(reports)
    assert "runtime" not in original
    for arm, report in zip(pairs.ORDER, reports, strict=True):
        report["runtime"] = _runtime(arm)
    expected = {arm: _runtime(arm) for arm in "AB"}
    assert pairs.summarize(reports) == {**original, "runtime": expected}
    for report in reports:
        report["runtime"] = dict(
            _runtime("A"), affinity=None, native_binary_sha256=None
        )
    assert pairs.summarize(reports)["runtime"]["B"]["native_binary_sha256"] is None


def test_window_rejects_mixed_provenance_and_swapped_legs():
    reports = [dict(_window(), runtime=_runtime(arm)) for arm in pairs.ORDER]
    reports[2], reports[3] = reports[3], reports[2]
    with pytest.raises(ValueError, match="arm"):
        pairs.summarize(reports)
    reports[0].pop("runtime")
    with pytest.raises(ValueError, match="Incomplete"):
        pairs.summarize(reports)


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("affinity", [2, 1]),
        ("affinity", [0, 1]),
        ("python", "3.13"),
        ("sqlite", None),
        ("sqlite", "other"),
        ("zlib", "other"),
        ("native_binary_sha256", None),
        ("native_binary_sha256", "Z" * 64),
        ("sport_math_available", False),
        ("sport_math_calls", {"native": 1, "fallback": -1, "replay": 0}),
    ],
)
def test_window_checks_even_consistently_missing_or_incompatible_evidence(field, bad):
    reports = [dict(_window(), runtime=_runtime(arm)) for arm in pairs.ORDER]
    for arm, report in zip(pairs.ORDER, reports, strict=True):
        if arm == "B":
            report["runtime"][field] = bad
    with pytest.raises(ValueError):
        pairs.summarize(reports)


def test_window_checks_non_slot_counts_and_each_interval_before_summing():
    report = _window()
    report["benchmark"]["phase_timers"]["action:confirm-result_n"] = 1
    with pytest.raises(ValueError, match="counts"):
        pairs.summarize([report] * 8)
    other = copy.deepcopy(report["commands"][0])
    other.update(action="confirm-result", revision="prior")
    report["commands"].insert(0, other)
    metrics = pairs.summarize([report] * 8)["metrics"]
    assert metrics["save_wall_ns"]["median_a"] == 6
    assert metrics["slot_wall_ns"]["median_a"] == 100
    for invalid in (-1, True, 101, float("nan")):
        other["save"]["wall_ns"] = invalid
        with pytest.raises(ValueError, match="intervals"):
            pairs.summarize([report] * 8)
    other["save"]["wall_ns"] = 3
    other["revision"] = "new"
    with pytest.raises(ValueError, match="Repeated"):
        pairs.summarize([report] * 8)


def test_cache_state_cannot_be_mixed_or_assumed():
    reports = [_open() for _ in pairs.ORDER]
    marker = {"mode": "linux-mincore", "page_bytes": 4096, "pages": 2, "resident_after": 0}
    reports[1]["file_cache"] = marker
    with pytest.raises(ValueError, match="Different"):
        pairs.summarize(reports)
    for index, row in enumerate(reports):
        row["file_cache"] = dict(marker, resident_before=index % 3)
    assert pairs.summarize(reports)["common"]["file_cache"] == marker
    reports[1]["file_cache"]["resident_after"] = 1
    with pytest.raises(ValueError, match="Unconfirmed"):
        pairs.summarize(reports)


def _with_witness():
    from tools.bench_fax_v03_full_season import canonical_hash

    report = _window()
    report["benchmark"]["integrity"]["final_head_root"] = "a" * 64
    report["witnesses"] = [["new", "next-slot", "a" * 64, "b" * 64]]
    report["command_digest"] = canonical_hash(report["witnesses"])
    return report


def test_window_retains_one_verified_witness_per_response():
    reports = [_with_witness() for _ in pairs.ORDER]
    result = pairs.summarize(reports)
    assert result["common"]["witnesses"] == reports[0]["witnesses"]
    del reports[-1]["witnesses"]
    with pytest.raises(ValueError, match="Different"):
        pairs.summarize(reports)


@pytest.mark.parametrize("damage", ["revision", "action", "root", "response", "digest", "missing", "extra", "type"])
def test_witness_consistency_is_checked_even_if_all_legs_match(damage):
    from tools.bench_fax_v03_full_season import canonical_hash

    report = _with_witness()
    rows = report["witnesses"]
    if damage in ("revision", "action", "root"):
        rows[0][("revision", "action", "root").index(damage)] = "c" * 64
        report["command_digest"] = canonical_hash(rows)
    elif damage == "response":
        rows[0][3] = "d" * 64
    elif damage == "digest":
        rows[0][3] = "bad"
        report["command_digest"] = canonical_hash(rows)
    elif damage == "type":
        report["witnesses"] = None
    elif damage == "missing":
        rows.clear()
    else:
        rows.append(rows[0][:])
    with pytest.raises(ValueError, match="witnesses"):
        pairs.summarize([report] * 8)
