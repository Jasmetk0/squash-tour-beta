"""Private Linux server benchmark. Emit only measurements and hashes."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import sys
import threading
import time
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import urlopen

from tools.gen2_fax_boundary import ROOT, SOURCE, canonical_hash, serve, sha, source_identity
from tools.gen2_fax_w2 import migrate
from tools.gen2_fax_w2 import command, request
from beta_engine.domain.tournaments.opening_main import REGULAR_SCOPE
from beta_engine.experiment_gen2.inspection_budget import reader_limit


def descendants(pid):
    todo, seen = [pid], set()
    while todo:
        current = todo.pop()
        if current in seen:
            continue
        seen.add(current)
        try:
            for path in Path(f"/proc/{current}/task").glob("*/children"):
                todo.extend(map(int, path.read_text().split()))
        except OSError:
            pass
    return seen - {pid}


def sample(stop, result):
    peak, high, worker_ids, seen = 0, 0, set(), set()
    while not stop.is_set():
        total, workers = 0, 0
        for pid in descendants(os.getpid()):
            try:
                base = Path("/proc") / str(pid)
                status = (base / "status").read_text()
                total += sum(int(line.split()[1]) for line in status.splitlines()
                             if line.startswith("VmRSS:"))
                if b"spawn_main" in (base / "cmdline").read_bytes():
                    workers += 1
                    worker_ids.add(pid)
                seen.add(pid)
            except OSError:
                continue
        peak = max(peak, total)
        high = max(high, workers)
        stop.wait(.08)
    result.update(tree_peak_rss_kib=peak, peak_concurrent_readers=high,
                  readers_spawned=len(worker_ids), child_count=len(seen))


@contextmanager
def monitored(row, cpus):
    affinity = os.sched_getaffinity(0)
    os.sched_setaffinity(0, sorted(affinity)[:cpus])
    row.update(cpu_affinity=len(os.sched_getaffinity(0)), admitted=reader_limit())
    stop = threading.Event()
    sampler = threading.Thread(target=sample, args=(stop, row))
    before = os.times()
    sampler.start()
    try:
        yield
    finally:
        stop.set()
        sampler.join()
        after = os.times()
        row["tree_cpu_s"] = after.children_user + after.children_system - before.children_user - before.children_system
        os.sched_setaffinity(0, affinity)
        row["remaining_children"] = len(descendants(os.getpid()))


def read(url, data, name, allowed=(200,)):
    start = time.perf_counter()
    try:
        response = urlopen(url, timeout=360)
    except HTTPError as exc:
        response = exc
    with response:
        headers = time.perf_counter()
        payload = response.read()
        end = time.perf_counter()
        code = response.status
    data[name] = dict(headers=headers-start, transfer=end-headers,
                      seconds=end-start, bytes=len(payload), status=code)
    assert code in allowed, (name, code, payload[:260])
    return json.loads(payload) if code == 200 else None


def compare(db, run, branch, cpus):
    row = dict(cpus=cpus)
    view = None
    with monitored(row, cpus):
        start = time.perf_counter()
        with serve(db, run, branch) as base:
            row["start"] = time.perf_counter() - start
            url = base + "/calendar-tour"
            active = read(url + "/v2/active", row, "active")
            assert active["data"]["closed_edition_count"] >= 2
            assert len(active["data"]["players"]) == 1000
            assert not active["complete_edition_history"]
            suffix = "?snapshot=" + active["snapshot"]
            page = read(url + "/v2/history" + suffix + "&size=2", row, "catalog")
            detail = url + "/v2/history/0" + suffix
            with ThreadPoolExecutor(4) as threads:
                first = threads.submit(read, detail, row, "detail")
                time.sleep(.65)
                active_read = threads.submit(read, url + "/v2/active", row, "concurrent_active")
                second = threads.submit(read, detail, row, "same_detail")
                assert active_read.result() == active
                if cpus > 1:
                    assert not first.done(), "Active read blocked by detail"
                data = first.result()
                assert second.result() == data
            assert data["verification"] == "one_closed_edition"
            assert data == read(detail, row, "repeat")
            eid = page["data"]["items"][0]["edition_id"]
            assert data["data"]["edition_id"] == eid
            complete = read(url, row, "legacy")
            assert data["data"]["evidence"] == complete["edition_evidence"][eid]
            assert active["data"]["players"] == complete["players"]
            assert complete == read(url + "/v2/verified" + suffix, row, "full")["data"]
            view = canonical_hash(complete)
    row["view"] = view
    print("DETAIL_REPORT", json.dumps(row))
    assert not row["remaining_children"]
    if cpus == 1:
        assert row["readers_spawned"] == 0
    else:
        assert row["readers_spawned"] >= 1
    return view


if __name__ == "__main__":
    os.environ["SQUASH_GEN2_READ_V2"] = "1"
    run, branch, head, _ = source_identity(SOURCE, "v5")
    db = ROOT / "migrated.db"
    migrate(SOURCE, db, run_id=run, branch_id=branch, expected_head=head, saved_draw_events=())
    saved = sha(db)
    left = compare(db, run, branch, 4)
    assert sha(db) == saved
    right = compare(db, run, branch, 1)
    assert sha(db) == saved
    assert left == right