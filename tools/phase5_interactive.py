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


def preview(url, active, week, row):
    view = active["data"]
    pending = view["pending_opening_entry"]
    assert pending["supported"] == (week != 60)
    start = time.perf_counter()
    if pending["supported"]:
        proposal = dict(command(active, REGULAR_SCOPE), action="resolve-live-entry",
                        command_id=pending["command_id"])
        assert request(url + "/preview", 200, proposal)["preview_fingerprint"]
        row["action"] = "resolve-live-entry"
    else:
        request(url + "/preview", 409, dict(command(active, {}), action="next-slot"))
        row["action"] = "blocked"
    row["preview_s"] = time.perf_counter() - start


def compare(active, full, proof):
    assert canonical_hash(full) == proof["admin"]["view"]
    assert active["data"]["week"] == full["state"]["week"]
    for key in ("players", "transition_blockers", "season_transition_blockers", "next_slot",
                "saved", "pending_opening_entry"):
        assert active["data"].get(key) == full.get(key), key
    for key in ("saved_head_revision_id", "draft_version", "tour_fingerprint", "checkpoint_fingerprint"):
        assert active[key] == full[key], key


def partial(url, suffix, row):
    page = read(url + "/v2/history" + suffix + "&size=1", row, "catalog")
    assert page["verification"] == "closed_authorities_only"
    first, = page["data"]["items"]
    assert not first["played_evidence_verified"]
    detail = read(url + "/v2/history/0" + suffix, row, "detail", (200, 409))
    if detail:
        assert detail["verification"] == "one_closed_edition"
        assert detail["data"]["edition_id"] == first["edition_id"]
        assert read(url + "/v2/history/0" + suffix, row, "detail_again") == detail
    return first["edition_id"], detail


def run(db, run_id, branch, week, proof, row, concurrent):
    start = time.perf_counter()
    checks = []
    with serve(db, run_id, branch) as base:
        row["startup_s"] = time.perf_counter() - start
        url = base + "/calendar-tour"
        active = read(url + "/v2/active", row, "active")
        row["time_to_active_s"] = time.perf_counter() - start
        assert active["verification"] == "active_window_only"
        assert not active["complete_edition_history"] and not active["full_replay_performed"]
        assert active["saved_head_revision_id"] == proof["history"][-1]["revision"]
        assert len(active["data"]["players"]) == proof["admin"]["players"]
        assert active["data"]["week"]["week"] == week+1
        assert read(url + "/v2/active", row, "active_again") == active
        suffix = "?snapshot=" + active["snapshot"]
        print("ACTIVE_FIRST", json.dumps(row))
        if concurrent:
            for name, operation in (("preview", lambda: preview(url, active, week, row)),
                                    ("partial", lambda: partial(url, suffix, row))):
                try:
                    value = operation()
                    if name == "partial":
                        pair = value
                except Exception as exc:
                    checks.append([name, str(exc)[:280]])
        full_path = url + "/v2/verified" + suffix
        with ThreadPoolExecutor(3) as pool:
            full = pool.submit(read, full_path, row, "full")
            if concurrent:
                time.sleep(.65)
                second = pool.submit(read, full_path, row, "second_full")
                simultaneous = pool.submit(read, url + "/v2/active", row, "during_full")
                assert simultaneous.result() == active
            verified = full.result()
            assert verified["complete_edition_history"]
            if concurrent:
                assert second.result() == verified
        original = read(url, row, "legacy_warm")
        assert original == verified["data"]
        compare(active, original, proof)
        row["view"] = canonical_hash(original)
        if concurrent and not checks:
            eid, details = pair
            if details is None:
                details = read(url + "/v2/history/0" + suffix, row, "fallback")
            assert details["data"]["evidence"] == original["edition_evidence"][eid]
            for pid, contributions in original["contributions"].items():
                items = [c for c in contributions if c.get("edition_id") == eid]
                if items:
                    part = url + "/v2/players/" + quote(pid, safe="") + "/contributions"
                    assert read(part + suffix, row, "contribution")["data"]["items"] == items
                    break
            else:
                checks.append(["contributions", list(contributions[0].keys()) if contributions else []])
        assert read(url + "/v2/active", row, "active_after") == active
        row["checks"] = checks
    assert row["full"]["seconds"] <= 120 and not checks, checks


def main(week):
    os.environ["SQUASH_GEN2_READ_V2"] = "1"
    run_id, branch, _, _ = source_identity(SOURCE, "v5")
    source = ROOT / f"boundary-{week:02}.db"
    proof = json.loads(source.with_suffix(".json").read_text())
    assert sha(source) == proof["database"]
    errors = []
    for cpus in ([4, 2, 1] if week == 5 else [4]):
        row = dict(week=week, bytes=proof["bytes"], source=proof["database"],
                   head=proof["history"][-1]["revision"], confirmed=proof["confirmed"])
        db = ROOT / f"p5-{week}-{cpus}.db"
        shutil.copyfile(source, db)
        try:
            with monitored(row, cpus):
                run(db, run_id, branch, week, proof, row, cpus == 4)
            assert not row["remaining_children"] and row["peak_concurrent_readers"] <= row["cpu_affinity"]
            if cpus == 1:
                assert row["readers_spawned"] == 0
            assert sha(db) == proof["database"]
            row["passed"] = True
        except Exception as exc:
            import traceback
            traceback.print_exc()
            errors.append((cpus, type(exc).__name__))
            row["passed"] = False
        finally:
            print("PHASE5_READ", json.dumps(row))
            (ROOT / f"interactive-{week:02}-{cpus}.json").write_text(json.dumps(row, indent=2))
            db.unlink()
    assert sha(source) == proof["database"] and not errors, errors


if __name__ == "__main__":
    main(int(sys.argv[1]))