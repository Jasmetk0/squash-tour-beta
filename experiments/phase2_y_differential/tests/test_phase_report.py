"""Synthetic timing inputs. No engine execution or speed assumptions."""

import json
from copy import deepcopy

import pytest

from experiments.phase2_y_differential.phase_report import summarize_phases


def _leg(wall, cpu):
    def clocks(t):
        return {"wall_s": t, "cpu_s": cpu}

    return {
        "status": "PASS",
        "samples": [
            {
                "index": 0,
                "operation": "semis",
                "phases": {"execute": clocks(wall), "save": clocks(1)},
            },
            {"index": 1, "operation": "read", "phases": {}},
            {
                "index": 2,
                "operation": "semis",
                "phases": {"execute": clocks(9), "save": clocks(2)},
            },
        ],
    }


def _pair(order="AB", a=1, b=3, cpu_a=0, cpu_b=0):
    return {
        "status": "PASS",
        "order": order,
        "compared": 3,
        "case_sha256": "fixture",
        "runs": {"A": _leg(a, cpu_a), "B": _leg(b, cpu_b)},
    }


def test_positional_pairing_and_order_direction():
    pairs = [_pair(), _pair("BA", 4, 2), _pair("AB", 2, 8)]
    before = deepcopy(pairs)
    report = summarize_phases(pairs)
    assert pairs == before
    assert report["n"] == 3 and report["order"] == "ABBAAB"
    assert report["operations_per_leg"] == 3
    assert [(s["index"], s["operation"]) for s in report["operations"]] == [
        (0, "semis"),
        (2, "semis"),
    ]
    first, last = report["operations"]
    assert last["phases"]["execute"]["wall_s"]["A"]["p50"] == 9
    assert first["phases"]["save"]["wall_s"]["B"]["p50"] == 1
    wall = first["phases"]["execute"]["wall_s"]
    assert wall["A"] == dict(n=3, p50=2, minimum=1, maximum=4)
    assert wall["B"] == dict(n=3, p50=3, minimum=2, maximum=8)
    # Median of pairwise values differs from either function of marginal medians.
    assert wall["ratio"] == dict(n=3, p50=3, minimum=0.5, maximum=4)
    assert wall["delta_s"] == dict(n=3, p50=2, minimum=-2, maximum=6)
    assert wall["by_order"] == {
        "AB": dict(n=2, delta_s_p50=4, ratio_n=2, ratio_p50=3.5),
        "BA": dict(n=1, delta_s_p50=-2, ratio_n=1, ratio_p50=0.5),
    }
    assert json.loads(json.dumps(report, allow_nan=False)) == report


def test_zero_clocks_retain_deltas_and_expose_ratio_population():
    pairs = [_pair("AB", 0, 0, 0, 1), _pair("BA", 0, 4, 2, 0)]
    metrics = summarize_phases(pairs)["operations"][0]["phases"]["execute"]
    wall, cpu = metrics["wall_s"], metrics["cpu_s"]
    assert wall["ratio"] is None
    assert wall["delta_s"]["p50"] == 2
    assert cpu["ratio"] == dict(n=1, p50=0, minimum=0, maximum=0)
    assert cpu["delta_s"] == dict(n=2, p50=-0.5, minimum=-2, maximum=1)
    assert cpu["by_order"]["AB"] == dict(n=1, delta_s_p50=1, ratio_n=0, ratio_p50=None)
    assert cpu["by_order"]["BA"]["ratio_p50"] == 0


def test_single_order_and_read_only_input():
    pair = _pair("BA")
    report = summarize_phases([pair])
    cpu = report["operations"][0]["phases"]["save"]["cpu_s"]
    assert list(cpu["by_order"]) == ["BA"]
    assert cpu["ratio"] is None and cpu["A"]["n"] == 1
    pair["compared"] = 1
    for run in pair["runs"].values():
        run["samples"] = [dict(index=0, operation="read", phases={})]
    assert summarize_phases([pair])["operations"] == []


@pytest.mark.parametrize(
    "change",
    [
        lambda s: s.pop(),
        lambda s: s.reverse(),
        lambda s: s[0].update(index=False),
        lambda s: s[1].update(operation="another-read"),
        lambda s: s[1].pop("phases"),
        lambda s: s[0].update(phases={}),
        lambda s: s[0]["phases"].pop("save"),
        lambda s: s[0].update(phases=dict(reversed(s[0]["phases"].items()))),
        lambda s: s[2]["phases"]["save"].pop("cpu_s"),
    ],
)
def test_incomplete_or_reordered_inputs_fail_even_in_later_pairs(change):
    pair = _pair("BA")
    change(pair["runs"]["B"]["samples"])
    with pytest.raises(ValueError):
        summarize_phases([_pair(), pair])


@pytest.mark.parametrize(
    "bad", [True, -1.0, 10**400, float("nan"), float("inf"), "0", None]
)
def test_bad_clocks_rejected_even_if_both_legs_match(bad):
    with pytest.raises(ValueError):
        summarize_phases([_pair(a=bad, b=bad)])


@pytest.mark.parametrize(
    "change",
    [
        lambda p: p.update(status="FAIL"),
        lambda p: p["runs"]["B"].update(status="NOT RUN"),
        lambda p: p.update(order="AA"),
        lambda p: p.update(case_sha256="another case"),
        lambda p: p.update(compared=2),
        lambda p: p.update(compared=3.0),
        lambda p: p["runs"].pop("A"),
    ],
)
def test_incomplete_pairs_do_not_enter_distributions(change):
    bad = _pair("BA")
    change(bad)
    with pytest.raises(ValueError):
        summarize_phases([_pair(), bad])


def test_empty_series_and_unrepresentable_ratio():
    with pytest.raises(ValueError):
        summarize_phases([])
    with pytest.raises(ValueError):
        summarize_phases([_pair(a=1e-310, b=1)])
