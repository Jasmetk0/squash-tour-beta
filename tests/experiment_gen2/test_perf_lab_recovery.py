"""Contract checks for the disposable benchmark, independent of production Saves."""

import asyncio
from contextlib import contextmanager, nullcontext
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


def test_cold_branches_require_fork_before_copy(tmp_path, monkeypatch):
    monkeypatch.setattr(probe.bench, "configure_benchmark_runtime", lambda: None)
    args = SimpleNamespace(cold_branches=True, fork=False, replay=False)
    with pytest.raises(ValueError, match="requires --fork"):
        asyncio.run(probe.run(args, tmp_path / "output"))
    assert not list(tmp_path.iterdir())


def test_worker_deletes_only_its_temporary_copy_and_refuses_reuse(tmp_path, monkeypatch):
    async def write(args, db):
        db.write_bytes(b"fixture")
        return db

    monkeypatch.setattr(probe, "run", write)
    assert not probe._worker(SimpleNamespace(keep=None)).exists()
    keep = tmp_path / "private"
    saved = probe._worker(SimpleNamespace(keep=keep))
    assert saved == keep / "copy.sqlite"
    saved.write_bytes(b"retained")
    with pytest.raises(FileExistsError):
        probe._worker(SimpleNamespace(keep=keep))
    assert saved.read_bytes() == b"retained"


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        (b"Name:\t\xff\nVmRSS:\t413 kB\nVmHWM:\t512 kB\n", 512),
        (b"VmRSS: 512 kB\n", None),
        (b"VmHWM: 512 B\n", None),
        (b"VmHWM: unknown\n", None),
        (None, None),
    ],
)
def test_linux_peak_uses_only_since_exec_high_water_mark(tmp_path, monkeypatch, fields, expected):
    from tools import gen2_portable_cold_probe as cold

    status = tmp_path / "status"
    if fields is not None:
        status.write_bytes(fields)
    monkeypatch.setattr(cold, "Path", lambda path: status)
    monkeypatch.setattr(cold, "sys", SimpleNamespace(platform="linux"))
    assert cold._linux_exec_peak_kib() == expected
    monkeypatch.setattr(cold, "sys", SimpleNamespace(platform="win32"))
    assert cold._linux_exec_peak_kib() is None


@pytest.mark.parametrize("drift", [None, "parent-id", "parent-root", "child-id", "child-root"])
def test_cold_branches_bind_both_heads_to_distinct_probes(tmp_path, monkeypatch, drift):
    from tools import bench_gen2_portable_archive as archive

    child, fork, parent = _case(monkeypatch)
    db = tmp_path / "private.sqlite"
    identity = {"run": "run", "branch": "sporting", "fork": child.record, "restored": parent}
    calls = []

    def cold(database, run_id, branch):
        calls.append((database, run_id, branch))
        side = "child" if branch == fork["pointer"] else "parent"
        rid, root = child.record["head"] if side == "child" else parent["head"]
        return {
            "head": "wrong" if drift == f"{side}-id" else rid,
            "head_root": "wrong" if drift == f"{side}-root" else root,
            "cold_open_ms": 23 if side == "child" else 7,
        }

    monkeypatch.setattr(archive, "_cold_open_subprocess", cold)
    if drift is not None:
        with pytest.raises(ValueError, match="verified Saved head"):
            probe._cold_branches(db, identity, fork["pointer"])
    else:
        output = probe._cold_branches(db, identity, fork["pointer"])
        assert calls == [(db, "run", "sporting"), (db, "run", "branch")]
        assert output["restored"]["cold_open_ms"] == 7
        assert output["fork"]["cold_open_ms"] == 23


@pytest.mark.parametrize(("only", "mode"), [(True, "time"), (False, "profile"), (False, "alloc")])
def test_restore_phases_only_wrap_the_normal_timing_run(tmp_path, monkeypatch, only, mode):
    monkeypatch.setattr(probe.bench, "configure_benchmark_runtime", lambda: None)
    args = SimpleNamespace(restore_phases=True, mode=mode, fork=False, replay=False, open_only=only)
    with pytest.raises(ValueError, match="time-only"):
        asyncio.run(probe.run(args, tmp_path / "output"))
    assert not list(tmp_path.iterdir())


class _Runtime:
    def _verify_ancestor(self, arg, *, semantic):
        return arg, semantic

    def _load_head(self, *, semantic):
        return self._decode_cp(semantic)

    def _decode_cp(self, result):
        return result


def test_restore_timers_are_nested_only_on_the_original_instance():
    events = []

    @contextmanager
    def measure(name):
        events.append(name)
        yield
        events.append("/" + name)

    rt = _Runtime()
    with probe._restore_phases(rt, measure):
        assert rt._verify_ancestor("ancestor", semantic=True) == ("ancestor", True)
        assert _Runtime()._load_head(semantic=False) is False
        assert rt._load_head(semantic=True) is True
    assert vars(rt) == {}
    assert events == ["verify_ancestor", "/verify_ancestor", "adopt", "adopt_checkpoint",
                      "/adopt_checkpoint", "/adopt"]


def test_unexpected_or_interrupted_load_never_reports_a_complete_timing():
    rt = _Runtime()
    with pytest.raises(RuntimeError, match="Unexpected Restore phases"), probe._restore_phases(rt, nullcontext):
        rt._load_head(semantic=True)
    assert vars(rt) == {}
    with pytest.raises(OSError, match="read"), probe._restore_phases(rt, nullcontext):
        raise OSError("read")
    assert vars(rt) == {}
