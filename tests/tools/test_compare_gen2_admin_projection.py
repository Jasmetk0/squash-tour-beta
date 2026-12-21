"""Contract of the independent per-leg comparison, separate from the real HTTP tests."""

import pytest

from tools.compare_gen2_admin_projection import compare

pytestmark = pytest.mark.pr_critical


def report(seconds):
    return {
        "mode": "time",
        "identity": {
            "input": "fixture",
            "responses": {
                phase: [200, 21, "a" * 64, "b" * 64] for phase in ("first", "repeat")
            },
        },
        "disk_bytes": 1000,
        "samples": {
            key: {"wall": seconds, "cpu": seconds / 2}
            for key in ("imports", "open", "first", "repeat")
        },
    }


def test_abba_sums_per_leg_before_aggregating_and_keeps_raw_values():
    result = compare(map(report, (3, 1, 2, 5)))
    stats = result["seconds_mean_median_min_max"]
    assert stats["ready"]["wall"]["A"] == [8, 8, 6, 10]
    assert stats["ready"]["cpu"]["B"] == [1.5, 1.5, 1, 2]
    assert stats["with_imports"]["wall"]["B"] == [4.5, 4.5, 3, 6]
    assert result["legs"]["B2"]["samples"]["first"]["wall"] == 2


@pytest.mark.parametrize("damage", ["profile", "input", "response", "missing", "short"])
def test_refuse_incomplete_or_mixed_runs(damage):
    reports = [report(1) for _ in range(4)]
    last = reports[-1]
    if damage == "profile":
        last["mode"] = "profile"
    elif damage == "input":
        last["identity"]["input"] = "another"
    elif damage == "response":
        last["identity"]["responses"]["first"][2] = "changed"
    elif damage == "missing":
        del last["samples"]["repeat"]
    else:
        reports.pop()
    with pytest.raises(ValueError):
        compare(reports)


def test_mixed_preview_order_rejected_and_separate_bootstrap_preserved():
    reports = [report(1) for _ in range(4)]
    for index, row in enumerate(reports):
        row["direct_preview"] = True
        row["bootstrap_wall"] = (index + 1) / 10
        for phase in (
            "preview",
            "execute",
            "draft",
            "save",
            "stale",
            "saved",
            "history",
        ):
            row["samples"][phase] = {"wall": 2, "cpu": 1}
            code = {"execute": 201, "save": 201, "stale": 409}.get(phase, 200)
            row["identity"]["responses"][phase] = [code, 21, "a" * 64, "b" * 64]
    result = compare(reports)
    assert result["bootstrap_wall"]["B2"] == 0.3
    assert result["seconds_mean_median_min_max"]["command"]["wall"]["B"][0] == 10
    assert "recovery" not in result["seconds_mean_median_min_max"]
    reports[-1]["direct_preview"] = False
    with pytest.raises(ValueError, match="different command sequence"):
        compare(reports)


@pytest.mark.parametrize(
    "index, replacement", [(0, 500), (1, 0), (2, ""), (3, "c" * 64)]
)
def test_identical_legs_still_require_valid_stable_http_evidence(index, replacement):
    reports = [report(1) for _ in range(4)]
    for row in reports:
        row["identity"]["responses"]["repeat"][index] = replacement
    with pytest.raises(ValueError, match="HTTP"):
        compare(reports)
