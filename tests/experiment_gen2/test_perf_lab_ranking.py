"""Only the experimental encoder is under test. Exercise real closed SQLite projections."""

from contextlib import closing
from types import SimpleNamespace

import pytest

from tools import bench_gen2_ranking_input as lab


def model(**data):
    return SimpleNamespace(**data, model_dump=lambda *, mode: data)


@pytest.mark.parametrize("budget", [1, 60, 65536])
def test_mixed_window_and_unicode(tmp_path, budget):
    rt = lab.runtime(tmp_path / "test.sqlite")
    with closing(rt.store):
        args = lab.inputs()
        assert lab.chunked(rt, args, budget) == rt.ranking_input(args)
        args.update(players=[model(player_id="Ž"), model(player_id="a")],
                    results=[model(edition_id=e, player_id="Ř", points=0.25)
                             for e in ("e2", "e0", "e1")])
        assert lab.chunked(rt, args, budget) == rt.ranking_input(args)
        lab.append(rt, lab.RESULTS, lab.result(1, count=2))
        baseline = rt.ranking_input(args)
        assert lab.chunked(rt, args, budget) == baseline
        lab.append(rt, lab.RESULTS, lab.result(3))
        assert lab.chunked(rt, args, budget) == rt.ranking_input(args) != baseline


@pytest.mark.parametrize("mode", ["time", "alloc"])
def test_witness_and_samples(tmp_path, mode):
    row = lab.trial(tmp_path / "sample.sqlite", 2, mode)
    assert row["closed_rows"] == 128
    assert row["after"] != row["before"]
    assert len(row["warm"]) == len(row["order"]) == 8
