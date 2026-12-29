"""Contract checks for the disposable benchmark, independent of production Saves."""

import asyncio
from types import SimpleNamespace

import pytest

from tools import bench_gen2_recovery as probe


def _case(monkeypatch):
    earlier = [("restored", "r"), ("base", "b")]
    fork = {"revision_id": "child", "root": "c", "pointer": "branch"}
    child = SimpleNamespace(
        header={"steps": []},
        pointer_id="branch",
        path=[("child", "c"), *earlier],
        record={
            "head": ["child", "c"],
            "checkpoint": "cp",
            "tour": "tour",
            "ranking": "ranking",
            "components": {},
        },
    )
    child.ancestors = lambda: child.path
    parent = dict(
        child.record,
        head=["restored", "r"],
        lineage=probe.bench.canonical_hash(earlier),
    )
    monkeypatch.setattr(probe, "_identity", lambda rt: rt.record)
    return child, fork, parent


def test_fork_witness(monkeypatch):
    child, fork, parent = _case(monkeypatch)
    assert probe._check_fork(child, fork, parent) == child.record


@pytest.mark.parametrize("key", ["tour", "checkpoint", "ranking", "components", "head"])
def test_fork_snapshot_drift(monkeypatch, key):
    child, fork, parent = _case(monkeypatch)
    child.record[key] = "changed"
    with pytest.raises(ValueError, match="Fork restart"):
        probe._check_fork(child, fork, parent)


@pytest.mark.parametrize("reason", ["pointer", "steps", "older", "parent", "short"])
def test_fork_ownership_and_lineage(monkeypatch, reason):
    child, fork, parent = _case(monkeypatch)
    if reason == "pointer":
        child.pointer_id = "other"
    elif reason == "steps":
        child.header["steps"] = ["unexpected-command"]
    elif reason == "older":
        child.path[-1] = ("base", "other-root")
    elif reason == "parent":
        child.path[1] = ("other", "r")
    else:
        child.path.pop(1)
        child.path.pop()
    with pytest.raises(ValueError, match="Fork restart"):
        probe._check_fork(child, fork, parent)


def test_refuse_occupied_destination_and_wal(tmp_path, monkeypatch):
    monkeypatch.setattr(probe.bench, "configure_benchmark_runtime", lambda: None)
    source, target = tmp_path / "source", tmp_path / "destination"
    args = SimpleNamespace(source=source, replay=False, age=1)
    source.write_bytes(b"fixture")
    target.write_bytes(b"owned")
    with pytest.raises(FileExistsError):
        asyncio.run(probe.run(args, target))
    assert target.read_bytes() == b"owned"
    (tmp_path / "source-wal").touch()
    with pytest.raises(ValueError, match="checkpoint"):
        asyncio.run(probe.run(args, target))
    assert source.read_bytes() == b"fixture"
