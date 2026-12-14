"""Synthetic W52 multi-season scale study on real commands, never the FAX calendar."""
from contextlib import contextmanager, closing
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import sqlite3
import threading
import time
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.request import urlopen

from gen2_controlled_bench import segment as bench
from tests.api.test_gen2_internal import serve, TOUR
from beta_engine.experiment_gen2.inspection_budget import reader_limit
from beta_engine.domain.run_packages import canonical_hash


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



def measure(db, report):
    new = db.with_suffix(".reader.sqlite")
    shutil.copyfile(db, new)
    start = time.perf_counter()
    with monitored(report, 4):
        with serve(new, "--run", "run", "--branch", "branch") as (root, _):
            report["startup_s"] = time.perf_counter() - start
            url = root + TOUR
            active = read(url + "/v2/active", report, "active")
            report["time_to_active_s"] = time.perf_counter() - start
            assert active["data"]["week"]["season_index"] == report["seasons"]
            assert active["data"]["week"]["week"] == 1
            assert active["saved_head_revision_id"] == report["head"]
            assert active == read(url + "/v2/active", report, "repeat_active")
            suffix = "?snapshot=" + active["snapshot"]
            last = active["data"]["closed_edition_count"]
            assert last == report["editions"], (last, report["editions"])
            small = read(url + "/v2/history" + suffix + "&start=" + str(last-1), report, "history_last")
            eid = small["data"]["items"][0]["edition_id"]
            assert not small["complete_edition_history"] and not small["data"]["items"][0]["played_evidence_verified"]
            complete = read(url + "/v2/verified" + suffix, report, "verified")
            assert complete["complete_edition_history"] and not complete["full_replay_performed"]
            legacy = read(url, report, "legacy_warm")
            assert legacy == complete["data"]
            assert legacy["players"] == active["data"]["players"]
            assert len(legacy["edition_evidence"]) == last
            detail = read(url + "/v2/history/" + str(last-1) + suffix, report, "detail")
            assert detail["data"]["evidence"] == legacy["edition_evidence"][eid]
            report["view"] = canonical_hash(legacy)
            report["contributions"] = sum(map(len, legacy["contributions"].values()))
    assert not report["remaining_children"]
    new.unlink()


def play(args, end, totals):
    driver = bench.Driver(args)
    try:
        index = 0
        while driver.rt.cp.week.season_index < end:
            index += 1
            assert index <= 52
            driver.measure(index)
            totals["matches"] += len(driver.matches)
            totals["commands"] += len(driver.commands)
            totals["saves"] += len(driver.saved)
            totals["editions"] += sum(cmd[0] == "confirm-result" for cmd in driver.commands)
            totals.update(driver.timing)
        return dict(totals, seasons=end, head=driver.rt.head_id, root=driver.rt.head_root)
    finally:
        driver.close()


def main():
    directory = Path(os.environ["RUNNER_TEMP"]) / "synthetic"
    directory.mkdir()
    evidence = Path("results")
    evidence.mkdir()
    args = SimpleNamespace(population=32, width=52, editions=2, size=4,
                           mode="segment", database=directory / "migrated.sqlite")
    staged, migration, cp = bench.build_source(args, directory)
    assert staged == args.database
    # The migration service clears inherited experiment switches. The frozen
    # benchmark expects these explicit serial settings in its own driver.
    os.environ.update(G2_PARALLEL="0", G2_SLOT_RANKING="0")
    totals = Counter()
    failures = []
    for season in range(1, 6):
        report = play(args, season, totals)
        report.update(population=args.population, bytes=staged.stat().st_size,
                      source_checkpoint=cp, width=args.width)
        assert report["editions"] == 96 + 100*(season-1)
        assert report["matches"] == report["editions"] * 3
        with closing(sqlite3.connect(staged)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        try:
            measure(staged, report)
        except Exception:
            import traceback
            traceback.print_exc()
            failures.append(season)
        report["passed"] = season not in failures
        print("SCALE", json.dumps(report), flush=True)
        (evidence / f"season-{season}.json").write_text(json.dumps(report, indent=2))
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from beta_engine.experiment_gen2.runtime_l5 import L5Store
    start = time.perf_counter()
    with closing(L5Store(staged)) as store:
        replay = replay_audit(store, "run", "branch", from_anchor=False)
    assert replay["head"] == report["head"] and replay["anchor"] == "not-used"
    replay.update(seconds=time.perf_counter()-start)
    print("SCALE_REPLAY", json.dumps(replay))
    (evidence / "replay.json").write_text(json.dumps(replay, indent=2))
    assert not failures, failures


if __name__ == "__main__":
    bench.emit = lambda *a, **k: None
    main()