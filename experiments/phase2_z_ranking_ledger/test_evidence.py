"""Check published aggregate consistency without reusing it as a ranking oracle."""
import json
from pathlib import Path

import pytest

from .bench import ARMS, summarize

EVIDENCE = Path(__file__).with_name("evidence")


def read(name):
    return json.loads((EVIDENCE / f"{name}.json").read_bytes())


@pytest.mark.parametrize("name", ["small", "opening", "published", "deep", "century"])
def test_series_complete(name):
    data = read(name)
    assert len(data["plan"]) == data["completed"] == len(data["raw"])
    assert [ARMS[key] for key in data["plan"]] == [row["arm"] for row in data["raw"]]
    assert data["summary"] == summarize(data["raw"])
    for row in data["raw"]:
        assert row["peak_ws"] > 0 and row["peak_commit"] > 0
        if row["arm"] == "ledger":
            assert row["reason"] == "advance"
        if row["arm"] == "native":
            assert row["load_ns"] > 0


def test_engine_pairs_and_anchors():
    cups = read("cup")["reports"]
    large = read("large61")["reports"]["large61"]
    for row in (*cups.values(), large):
        assert len(row["arms"]) > 1
        for arm, metrics in row["arms"].items():
            counts = metrics["calls"]
            assert counts["pure"] == len(row["inputs"])
            assert counts["bridge"] == counts["k22"] > 0
            if arm == "native":
                assert counts["strict_proof"] == counts["pure"]
            if arm != "stock":
                assert metrics["comparison"]["status"] == "PASS"
                assert metrics["comparison"]["compared"] == len(row["case"]["operations"])
                assert metrics["comparison"]["differing_frames"] == 0
    for series, frame, idx in (("small", cups["paired52"], 7),
                               ("opening", large, 3), ("published", large, 7)):
        dim = read(series)["dimensions"]
        assert dim["input"] == frame["inputs"][idx]
        if idx == 7:
            assert dim["snapshot"] == frame["ranking"]


def test_matrix_coverage_and_independent_series():
    matrix = read("matrix")
    assert not matrix["stopped"]
    cells = {(x["case"]["n"], x["case"]["seasons"]): x for x in matrix["runs"]}
    assert len(cells) == len(matrix["runs"]) == 18
    for size in (1000, 5000, 10000):
        for depth in (1, 5, 10, 25, 50, 100):
            row = cells[size, depth]
            assert row["dimensions"]["history"] == 1024 * depth
            assert set(row["ns"]) == set(ARMS.values())
    for name, depth in (("deep", 10), ("century", 100)):
        assert read(name)["dimensions"] == cells[1000, depth]["dimensions"]


def test_sweep_has_both_orders():
    sweep = read("sweep")
    assert sweep["plan"] == "sssnnsnssn"
    assert set(map(int, sweep["rows"])) == {8, 16, 32, 64, 128, 256, 512}
    for size, data in sweep["rows"].items():
        assert data["dimensions"]["players"] == int(size)
        assert [leg["arm"] for leg in data["raw"]] == [ARMS[key] for key in sweep["plan"]]
        assert data["summary"] == summarize(data["raw"])
