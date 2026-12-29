"""Small component tests. Real window isolation, timers, Save, SQLite and rollback.

The sporting command and manifest builder are stand-ins. No season is simulated.
"""

import json
import sqlite3
import sys
from contextlib import closing
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import runtime_l5
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, _Sink
from tools.gen2_perf_lab import save_probe as probe

fax = probe.fax_window.fax
TEXT = "Žlutý míček 🟡"
RAW = b"native bytes"


def _monitor_free():
    monitor = getattr(sys, "monitoring", None)
    return (monitor is not None and sys.implementation.name == "cpython"
            and not sys.gettrace() and not sys.getprofile()
            and all(monitor.get_tool(i) is None for i in range(6)))


@pytest.fixture(params=(False, True), ids=("engine", "sqlite"))
def sql(request):
    if request.param and not _monitor_free():
        pytest.skip("SQLite call events require CPython 3.12+ with an available monitor")
    return request.param


@pytest.fixture
def tiny(tmp_path, monkeypatch):
    source = tmp_path / "source.sqlite"
    monkeypatch.setenv("SQUASH_GEN2_DENSE_ARCHIVE", "0")
    monkeypatch.setenv("SQUASH_GEN2_FINALS_AHEAD", "0")
    monkeypatch.delenv("G2_CRASH", raising=False)
    monkeypatch.delenv("G2_FAULT", raising=False)
    initial = {"branch_id": "b", "revision_id": "r0", "sequence": 1,
               "payload_schema_version": "fixture", "top": {}}
    with closing(L5Store(source, create=True)) as store:
        store.put_blob("stored")
        root = store.put_revision(initial)
        store.move_branch("run", "b", "r0", root)
        store.db.execute("INSERT INTO l5_drafts VALUES (?,?,?,?,?,?)",
                         ("b", 1, root, "parent", "link", b"{}"))
    source.with_suffix(".meta.json").write_text('{"run_id":"run","branch_id":"b"}', encoding="utf-8")

    def command(rt, action, command_id, *, save_id):
        rt.sink.put_blob("stored")
        rt.sink.put_blob(RAW)
        rt.sink.put_blob(RAW)
        rt.sink.put_blob("raced")
        # A valid body appears between staging and Save. INSERT OR IGNORE
        # must not contribute its bytes to the inserted volume.
        rt.store.put_blob("raced")
        return rt.save(save_id)

    def parts(rt):
        rt.sink.put_blob("stored")
        rt.sink.put_blob("raced")
        summary = rt.sink.put_blob(TEXT)
        keys = (runtime_l5.LIFECYCLE_KEY, runtime_l5.HEALTH_KEY)
        return dict.fromkeys(keys, summary), summary, [], [("match", "m", summary, 0)] * 2

    def benchmark(*, db_path, **_):
        fax.configure_benchmark_runtime()  # real runner invokes it again
        with closing(L5Store(db_path)) as store:
            rt = object.__new__(L5Runtime)
            rt.store, rt.sink = store, _Sink(store)
            rt.run_id, rt.pointer_id, rt.branch_id = "run", "b", "b"
            rt.header, rt.head_id, rt.head_root = initial, "r0", root
            rt.draft_link, rt.pending, rt._head_proven = "link", [({}, {})], False
            rt.summary, rt.timers = {}, {}
            rt.cp_fp, rt.tour_fingerprint, rt.cp, rt.state = "cp", "tour", None, None
            rt._saved_life = rt._saved_health = rt._draft_life = rt._draft_health = ()
            rt.payload = {"content": {k: {"states": []} for k in (
                runtime_l5.LIFECYCLE_KEY, runtime_l5.HEALTH_KEY)}}
            fax._exec_and_save(rt, "fixture", "c", save_id="r1")
            assert store.branch_head("run", "b") == (rt.head_id, rt.head_root)
        return {
            "integrity": {"final_head_id": rt.head_id, "final_head_root": rt.head_root},
            "phase_timers": {"action:fixture_n": 1},
            "config": {}, "combined_digest": "test", "saved_state_digest": "test",
            "sporting_counts": {}, "sqlite": {"db_bytes_after_checkpoint": db_path.stat().st_size},
            "totals": {"total_wall_s": 0.0, "total_cpu_s": 0.0},
        }

    monkeypatch.setattr(fax, "configure_benchmark_runtime", lambda: None)
    monkeypatch.setattr(fax, "_exec_and_save", command)
    monkeypatch.setattr(L5Runtime, "_save_parts", parts)
    monkeypatch.setattr(fax, "run_benchmark", benchmark)
    return source


def test_real_save_and_timers_on_a_tiny_store(tiny, tmp_path, sql):
    target = tmp_path / "kept"
    before = tiny.read_bytes()
    control = probe.fax_window.run(tiny, target=1)
    result = probe.run(tiny, target=1, keep=target, sqlite_calls=sql)
    assert tiny.read_bytes() == before
    for k in ("witnesses", "command_digest", "output_sha256", "source_sha256"):
        assert result[k] == control[k]
    with pytest.raises(ValueError, match="unprofiled"):
        probe.pairs._window(result)
    data = result["profile"]
    assert len(data["commands"]) == 1
    p, v = data["phases"], data["volume"]
    assert p["save"]["calls"] == p["flush"]["calls"] == p["_after_save"]["calls"] == 1
    assert p["read_header"]["calls"] == p["move_branch"]["calls"] == 1
    assert p["_put_utf8"]["calls"] == p["compress"]["calls"] == 3
    for key in ("wall_ns", "cpu_ns"):
        assert sum(phase["other_" + key] for phase in p.values()) == p["save"][key]
    assert p["save"]["wall_ns"] <= result["commands"][0]["save"]["wall_ns"]
    assert p["save"]["cpu_ns"] <= result["commands"][0]["save"]["cpu_ns"]
    assert v["pending_at_save"] == 2
    assert v["pending.bytes.count"] == 1 and v["pending.bytes.utf8_bytes"] == len(RAW)
    assert v["pending.str.count"] == 2 and v["pending.str.chars"] == len(TEXT) + 5
    assert v["pending.str.utf8_bytes"] == len(TEXT.encode()) + 5
    for stage in ("pre_save", "save"):
        assert v[f"stage.{stage}.duplicate_pending.count"] == 1
        assert v[f"stage.{stage}.duplicate_stored.count"] == 1
    assert v["index.inserted"] == 1 and v["index.attempted"] == 2
    assert v["ignored.count"] == 1 and v["ignored.raw_bytes"] == 5
    assert v["inserted.count"] == 2 and v["inserted.raw_bytes"] == len(RAW) + len(TEXT.encode())
    with closing(L5Store(target / "fax.sqlite")) as store:
        rows = store.db.execute("SELECT digest, length(body) FROM l5_blobs").fetchall()
        sizes = [size for digest, size in rows if store.get_blob(digest) in (TEXT, RAW.decode())]
    assert v["inserted.body_bytes"] == sum(sizes)
    assert data["max_command"]["largest_body_bytes"] == max(sizes)
    assert data["max_command"]["inserted.body_bytes"] == sum(sizes)
    assert TEXT not in json.dumps(data, ensure_ascii=False)
    if sql:
        assert p["sql_insert_blob"]["calls"] == 3
        for key in ("sql_begin", "sql_commit", "sql_insert_index", "sql_insert_revision"):
            assert p[key]["calls"] == 1
        assert sys.monitoring.get_tool(4) is None
    else:
        assert not any(key.startswith("sql_") for key in p)


def test_failed_save_rolls_back_and_releases_observers(tiny, tmp_path, monkeypatch, sql):
    before = (fax.configure_benchmark_runtime, fax._exec_and_save, L5Runtime.save, L5Store._put_utf8)
    monkeypatch.setenv("G2_FAULT", "save_before_commit")
    target = tmp_path / "failed"
    with pytest.raises(RuntimeError, match="save_before_commit"):
        probe.run(tiny, target=1, keep=target, sqlite_calls=sql)
    assert before == (fax.configure_benchmark_runtime, fax._exec_and_save, L5Runtime.save, L5Store._put_utf8)
    assert probe._CURRENT.get() is None
    if sql:
        assert sys.monitoring.get_tool(4) is None
    with closing(sqlite3.connect(target / "fax.sqlite")) as db:
        assert db.execute("SELECT head_revision_id FROM l5_branches").fetchone() == ("r0",)
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (1,)
        assert db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone() == (2,)
        assert db.execute("SELECT COUNT(*) FROM l5_index").fetchone() == (0,)


def test_sql_observer_never_takes_over_an_active_monitor(tiny):
    if not _monitor_free():
        existing = sys.gettrace(), sys.getprofile()
        with pytest.raises(RuntimeError, match="CPython 3.12|alone"):
            probe.run(tiny, target=1, sqlite_calls=True)
        assert (sys.gettrace(), sys.getprofile()) == existing
        return
    monitor = sys.monitoring
    monitor.use_tool_id(4, "already-in-use")
    try:
        with pytest.raises(RuntimeError, match="alone"):
            probe.run(tiny, target=1, sqlite_calls=True)
        assert monitor.get_tool(4) == "already-in-use"
    finally:
        monitor.free_tool_id(4)


def test_reject_incomplete_or_misaligned_profile():
    with pytest.raises(RuntimeError, match="Missing"):
        probe._summary([], [], False)
    with pytest.raises(RuntimeError, match="order"):
        probe._summary([{"revision": "a"}], [{"revision": "b"}], False)


def test_nested_header_and_index_are_charged_only_to_their_immediate_parent():
    cmd = probe._Command(SimpleNamespace(sink=None, store=SimpleNamespace(db=None)))
    cmd.stack.extend(("save", "_save_parts"))
    cmd.add("read_header", (1, 1), (3, 3))
    cmd.add("index_put", (3, 3), (6, 6))
    cmd.stack.pop()
    cmd.add("_save_parts", (0, 0), (8, 8))
    for i, label in enumerate(("flush", "put_revision", "move_branch", "_after_save"), 8):
        cmd.add(label, (i, i), (i + 1, i + 1))
    cmd.stack.pop()
    cmd.add("save", (0, 0), (15, 15))
    p = cmd.finish(False)["phases"]
    assert p["save"]["other_wall_ns"] == p["_save_parts"]["other_cpu_ns"] == 3
    cmd.add("read_header", (1, 1), (2, 2))
    with pytest.raises(RuntimeError, match="coverage"):
        cmd.finish(False)


@pytest.mark.parametrize("env", ["py311", "trace", "profiler"])
def test_sql_mode_refuses_unavailable_or_busy_runtime(monkeypatch, env):
    from tools.gen2_perf_lab import save_sql

    stub = SimpleNamespace(implementation=SimpleNamespace(name="cpython"),
                           gettrace=lambda: env == "trace", getprofile=lambda: env == "profiler")
    if env != "py311":
        stub.monitoring = object()
    monkeypatch.setattr(save_sql, "sys", stub)
    with pytest.raises(RuntimeError, match="CPython 3.12|alone"), save_sql.sqlite_calls(None, None, None):
        pytest.fail("The SQL probe must not replace another observer")


def test_sqlite_error_preserves_failure_and_draft(tiny, tmp_path, sql):
    with closing(sqlite3.connect(tiny)) as db:
        db.execute(
            "CREATE TRIGGER reject_revision BEFORE INSERT ON l5_revisions "
            "BEGIN SELECT RAISE(FAIL, 'test revision refused'); END"
        )
        db.commit()
    unchanged = tiny.read_bytes()
    target = tmp_path / "rejected"
    with pytest.raises(sqlite3.IntegrityError, match="test revision refused"):
        probe.run(tiny, target=1, keep=target, sqlite_calls=sql)
    assert tiny.read_bytes() == unchanged
    assert probe._CURRENT.get() is None
    if sql:
        assert _monitor_free()
    with closing(sqlite3.connect(target / "fax.sqlite")) as db:
        assert db.execute("SELECT head_revision_id FROM l5_branches").fetchall() == [("r0",)]
        assert db.execute("SELECT revision_id FROM l5_revisions").fetchall() == [("r0",)]
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (1,)
        assert db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone() == (2,)
        assert db.execute("SELECT COUNT(*) FROM l5_index").fetchone() == (0,)


def test_transaction_probe_fails_closed_on_unsupported_call_sites():
    from tools.gen2_perf_lab.save_sql import _transaction_calls

    def missing_commit(db):
        db.execute("BEGIN IMMEDIATE")

    with pytest.raises(RuntimeError, match="Unsupported"):
        _transaction_calls(missing_commit)
