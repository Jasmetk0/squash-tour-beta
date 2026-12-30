"""Tests of preflight integrity and useful locations when digests cascade."""

from experiments.phase2_y_differential.compare import Trace, compare, sealed


def test_trace_refuses_large_crossing_before_one_write(tmp_path):
    import pytest
    from experiments.phase2_y_differential.compare import TraceLimit

    path = tmp_path / "trace"
    with pytest.raises(TraceLimit), Trace(path, "a", byte_limit=2048) as out:
        out.add("create", {})
        before = path.stat().st_size
        out.add("semis", {"log": "a" * 2048})
    assert path.stat().st_size == before
    assert not sealed(path, "a", ["create"])


def test_seal_required_before_leg_status(tmp_path):
    path = tmp_path / "trace"
    assert not sealed(path, "a", ["semis"])
    with Trace(path, "a") as out:
        out.add("semis", {"revision": "id"})
    assert sealed(path, "a", ["semis"])
    assert not sealed(path, "b", ["semis"])
    assert not sealed(path, "a", ["final"])
    assert not sealed(path, "a", ["semis", "final"])
    path.write_bytes(path.read_bytes()[:-1])
    assert not sealed(path, "a", ["semis"])


def test_locate_earliest_rally_over_aggregate_hash(tmp_path):
    paths = [tmp_path / "a", tmp_path / "b"]
    for i, path in enumerate(paths):
        event = dict(rally_index=11, rally_in_set=2, set_number=2, rally_seed=str(i))
        match = dict(
            result=dict(rally_log=dict(events=[event])), log_anchor_hash=str(i)
        )
        with Trace(path, "a") as out:
            out.add(
                "semis",
                dict(
                    receipt=dict(slot=3), matches={"id~/sf": match}, checkpoint=str(i)
                ),
            )
    delta = compare(*paths, "a", ["semis"])
    first = delta["first"]
    assert first["path"] == "/matches/id~0~1sf/result/rally_log/events/0/rally_seed"
    assert first["location"] == dict(
        match="id~/sf", slot=3, rally_index=11, rally_in_set=2, set_number=2
    )
