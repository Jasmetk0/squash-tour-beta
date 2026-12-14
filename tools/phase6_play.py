"""Run the built Admin against disposable, independently restored SQLite files."""
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import threading
import time
from urllib.request import urlopen


def _memory(pid):
    # Sample the workload trees only. RSS counts shared pages more than once.
    parents, rss = {}, {}
    for entry in Path("/proc").glob("[0-9]*/stat"):
        try:
            values = entry.read_text().rsplit(")", 1)[1].split()
            child = int(entry.parent.name)
            parents.setdefault(int(values[1]), []).append(child)
            rss[child] = int(values[21]) * os.sysconf("SC_PAGE_SIZE")
        except (OSError, ValueError, IndexError):
            continue
    def total(root):
        return rss.get(root, 0) + sum(total(c) for c in parents.get(root, ()))
    return total(pid), rss.get(pid, 0)


@contextmanager
def _sample():
    stats = {"sample_count": 0}
    stop = threading.Event()
    processes = {}
    def sample():
        while not stop.wait(.15):
            values = {}
            for key, pid in processes.copy().items():
                tree, root = _memory(pid)
                values[key] = tree
                if key == "server":
                    values.update(parent=root, workers=tree-root)
            values["combined"] = values.get("server", 0) + values.get("browser_and_driver", 0)
            for name, value in values.items():
                stats[name] = max(stats.get(name, 0), value)
            stats["sample_count"] += 1
    thread = threading.Thread(target=sample, daemon=True)
    thread.start()
    try:
        yield processes
    finally:
        stop.set()
        thread.join()
        print("PHASE6_RSS_BYTES", json.dumps(stats))


def _ready(port, server):
    deadline = time.monotonic() + 120
    while server.poll() is None and time.monotonic() < deadline:
        try:
            with urlopen(f"http://127.0.0.1:{port}/health", timeout=1) as response:
                assert json.load(response)["engine"] == "gen2"
            return
        except OSError:
            time.sleep(.04)
    raise RuntimeError("Gen II startup failed")


def _stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=45)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            raise


def _saved(db, branch):
    with closing(sqlite3.connect(db.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as conn:
        assert not conn.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone()
        row, = conn.execute("SELECT head_revision_id FROM l5_branches WHERE branch_id=?", (branch,))
        return row[0]


def session(db, run, branch, actions, label, expected, *, light=False, overlap=False, verify_final=False):
    from tests.api.test_saved_revision_history_api import _free_port

    port = str(_free_port())
    assert _saved(db, branch) == expected
    receipt = db.parent / (label + ".json")
    args = [sys.executable, "-m", "beta_engine.experiment_gen2.internal", "serve", str(db),
            "--run", run, "--branch", branch, "--port", port, "--web"]
    with _sample() as processes:
        start = time.monotonic()
        started = str(time.time_ns() // 1000000)
        server = subprocess.Popen(args, env=dict(os.environ, SQUASH_GEN2_READ_V2="1"))
        processes["server"] = server.pid
        try:
            _ready(port, server)
            print("PHASE6_START_SECONDS", label, time.monotonic()-start)
            env = dict(os.environ, PHASE6_STARTED_MS=started, PHASE6_EXPECT_HEAD=expected,
                       PHASE6_EXPECT_PLAYERS="8" if run == "run" else "1000",
                       PHASE6_REPORT=str(receipt), PHASE6_LIGHT=str(int(light)),
                       PHASE6_REQUIRE_OVERLAP=str(int(overlap)), PHASE6_VERIFY_FINAL=str(int(verify_final)))
            node = subprocess.Popen(["node", "scripts/phase6-browser.mjs", port, run, branch, *actions],
                                    cwd="web", env=env)
            processes["browser_and_driver"] = node.pid
            try:
                if node.wait(timeout=600 + 420 * len(actions)):
                    raise RuntimeError(f"Browser failed during {label}")
            finally:
                _stop(node)
        finally:
            _stop(server)
    report = json.loads(receipt.read_bytes())
    head = _saved(db, branch)
    assert report["success"] and head == report["saved_head_revision_id"] != expected
    return head


def small():
    from tempfile import TemporaryDirectory
    from tests.api.test_calendar_global_slots import ready
    from tests.api.test_calendar_tour_flow import inspect
    from tests.api.test_gen2_internal import invoke
    from tests.api.test_saved_revision_history_api import ApiServer

    with TemporaryDirectory() as work:
        source, target = (Path(work) / name for name in ("before.db", "small.db"))
        with ApiServer(database_url=f"sqlite:///{source}") as server:
            ready(server)
            head = inspect(server)["saved_head_revision_id"]
        subprocess.run(invoke("migrate", source, target, "--run", "run", "--branch", "branch",
                              "--saved-head", head), check=True, timeout=120)
        for label in ("first", "restart"):
            head = session(target, "run", "branch", ["next-slot"], label, head, light=True, verify_final=True)


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] != ["small"]:
        raise ValueError("Use python tools/phase6_play.py small with assertions on")
    small()
