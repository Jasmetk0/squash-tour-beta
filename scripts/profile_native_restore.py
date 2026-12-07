"""Real HTTP/SQLite measurement of the production Saved Revision Restore.

One *case* = one fresh OS process on a disposable copy of an immutable Saved v2
SQLite fixture (SHA-256 verified first, the input is only ever read). The case
starts the production FastAPI app (``create_app`` + uvicorn, real HTTP), then
performs the requested phases in order and records for each phase wall time,
process CPU, ``/proc/self/io`` counters, RSS before/after and the peak RSS
(``VmHWM`` reset per phase through ``/proc/self/clear_refs``) plus a 0.2 s
RSS timeline:

  inspect   cold ``GET calendar-tour`` (authenticates the lineage; baseline cost)
  preflight ``GET .../restore-preflight``
  restore   ``POST .../restore`` of the revision ``--target-back`` steps before HEAD
  inspect2  first ``GET calendar-tour`` after Restore
  step      optional next sporting operation (``transition``) + explicit Save
  history   ``GET`` of the complete Saved history + SHA-256 of every
            ``branch_saved_revisions`` row (``content_hash`` column and byte hash)
  restart   (second app in the SAME process only with ``--restart-in-process``;
            the default is a separate ``--phases inspect,history`` case)

A baseline that is killed (OOM) leaves a partial JSON with ``"status":"killed"``
semantics: the parent ``run`` sub-command records the child's exit status and the
last timeline sample. It is never reported as a measured speed.

Never part of pytest or CI; timings are never a pass criterion. Run from the
root of the tree under test::

    PYTHONPATH=src:.:tests/api BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 \
        python scripts/profile_native_restore.py case --fixture F.sqlite \
        --expect-sha <sha256> --root work/restore-a --target-back 10 \
        --phases inspect,restore,inspect2,step,history
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
import resource
import shutil
import sqlite3
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(ROOT / "tests" / "api"), str(ROOT / "scripts")]


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 22), b""):
            digest.update(chunk)
    return digest.hexdigest()


def proc_status():
    values = {}
    for line in Path("/proc/self/status").read_text().splitlines():
        key, _, rest = line.partition(":")
        if key in ("VmRSS", "VmHWM", "RssAnon", "RssFile", "VmSwap"):
            values[key] = int(rest.split()[0])
    return values


def proc_io():
    values = {}
    for line in Path("/proc/self/io").read_text().splitlines():
        key, _, rest = line.partition(":")
        values[key] = int(rest)
    return values


def reset_peak():
    try:
        Path("/proc/self/clear_refs").write_text("5")  # reset VmHWM to current RSS
    except OSError:
        pass


class Sampler(threading.Thread):
    def __init__(self, interval=0.2):
        super().__init__(daemon=True)
        self.interval, self.phase, self.samples, self.stop = interval, "init", [], threading.Event()
        self.t0 = time.perf_counter()

    def run(self):
        while not self.stop.wait(self.interval):
            status = proc_status()
            self.samples.append((round(time.perf_counter() - self.t0, 2), self.phase,
                                 status["VmRSS"] // 1024, status.get("RssAnon", 0) // 1024))


def database_facts(path):
    con = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        rows = con.execute(
            "SELECT revision_id, sequence, kind, content_hash, length(payload_json) "
            "FROM branch_saved_revisions ORDER BY sequence").fetchall()
        head = con.execute("SELECT saved_head_revision_id FROM run_branches WHERE branch_id='branch'").fetchone()[0]
    finally:
        con.close()
    return rows, head


def history_digest(path):
    """Order-sensitive digest of every Saved row: identity, hashes and the canonical bytes."""
    con = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    digest, count = hashlib.sha256(), 0
    try:
        for row in con.execute("SELECT revision_id, sequence, kind, parent_revision_id, content_hash, "
                               "length(payload_json) FROM branch_saved_revisions ORDER BY sequence"):
            digest.update(json.dumps(row).encode())
            count += 1
        # Saved v2 stores values/nodes separately; hash every stored table row's text deterministically.
        tables = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%saved%v2%' ORDER BY name")]
        for table in tables:
            for row in con.execute(f"SELECT * FROM {table} ORDER BY 1, 2"):
                digest.update(repr(row).encode())
    finally:
        con.close()
    return digest.hexdigest(), count


TRACED = (
    "_validated_saved_revision_in_session", "_prevalidate_cold_global_lineage",
    "_restore_source_revisions_in_session", "_validated_branch_revision_lineage_in_session",
    "_viewer_branch_working_draft_in_session", "_to_branch_saved_revision",
    "restore_saved_ranking_component", "restore_saved_initial_world", "restore_saved_run_package_state",
    "restore_saved_run_tournament_lab_drafts", "restore_saved_lifecycle", "restore_saved_health",
    "validate_saved_entry_match_slot_collisions", "restore_saved_run_entry_decision_slots",
    "restore_saved_application_validation_slots", "restore_saved_application_submissions",
    "restore_saved_definitive_wild_card_assignments", "restore_saved_tour_entry_triggers",
    "restore_saved_sporting", "restore_saved_calendar_match", "restore_saved_simulation_slots",
    "load_saved_revision_season_closure", "viewer_branch_saved_revision_payload",
    "capture_saved_lifecycle", "capture_saved_health", "capture_saved_run_entry_decision_slots",
    "capture_saved_application_validation_slots", "capture_saved_application_submissions",
    "capture_saved_definitive_wild_card_assignments", "capture_saved_tour_entry_triggers",
    "capture_saved_sporting", "capture_saved_run_prospect_source", "capture_saved_simulation_slots",
    "capture_saved_calendar_match", "_to_json", "_saved_revision_content_hash_from_new_canonical_parts",
    "actual_dependency_signature", "reuse_verified_append_ancestors", "missing_component_coverage",
    "missing_run_scoped_reference_coverage", "validate_live_run_prospect_source_against_saved",
    "decode_prevalidated_lifecycle", "decode_prevalidated_calendar_sources",
    "remember_committed_ancestor_proofs",
)


EXTRA_TRACED = (
    "calendar_global_slot_origins.verify_saved_global_origins",
    "calendar_terminal_results.verify_saved_terminal_results",
    "native_fork_runtime_state.verify_with_actual_dependencies",
    "native_fork_runtime_state.actual_dependency_signature",
    "native_fork_runtime_state.reuse_verified_append_ancestors",
    "native_fork_source_projection.decoded_global_tour_source",
    "calendar_standalone_match_state.load_saved_calendar_sources",
    "calendar_standalone_match_state.decode_prevalidated_calendar_sources",
    "calendar_sporting_checkpoint.parse_checkpoint_json",
    "calendar_sporting_checkpoint.saved_checkpoint",
    "calendar_native_competition.verify_competition_payload",
    "calendar_tour.saved_tour",
    "calendar_tour.verify_tour_origins",
    "calendar_tour.capture_tour",
)
SNAP_AFTER = ("_restore_source_revisions_in_session", "restore_saved_calendar_match",
              "viewer_branch_saved_revision_payload", "capture_saved_calendar_match", "_to_json")


def tm_snapshot(label, events):
    import tracemalloc

    current, peak = tracemalloc.get_traced_memory()
    top = tracemalloc.take_snapshot().filter_traces((tracemalloc.Filter(False, tracemalloc.__file__),)).statistics("lineno")[:14]
    events.append({"snapshot": label, "traced_current_mib": current // 2**20, "traced_peak_mib": peak // 2**20,
                   "top": [[str(stat.traceback[0]).split("/src/")[-1], stat.size // 2**20, stat.count] for stat in top]})


MSTATS = []
STREAM_PATH = os.environ.get("PROFILE_TRACE_STREAM")
MSTATS_AT = ("_viewer_branch_working_draft_in_session", "restore_saved_calendar_match",
             "viewer_branch_saved_revision_payload", "capture_saved_lifecycle")


def install_trace(events, sampler, tm=False):
    """Wrap the Restore steps (measurement only; no behaviour change, results returned unchanged)."""
    import functools

    from beta_engine.infrastructure.db import repositories

    stack = []

    def wrap(owner, name):
        import inspect as _inspect

        static = _inspect.getattr_static(owner, name, None)
        original = getattr(owner, name, None)
        if original is None or not callable(original):
            return
        keep = staticmethod if isinstance(static, staticmethod) else (classmethod if isinstance(static, classmethod) else None)

        @functools.wraps(original)
        def traced(*a, **k):
            before = proc_status()["VmRSS"] // 1024
            t0, previous = time.perf_counter(), sampler.phase
            sampler.phase = f"{previous.split('>')[0]}>{name}" if previous.startswith("restore") else previous
            stack.append(name)
            if MSTATS and name in MSTATS_AT and sampler.phase.startswith("restore"):
                events.append({"malloc_before": name, "n": len(events), **malloc_stats(MSTATS[0] / f"pymalloc-before-{name}-{len(events)}.txt")})
            try:
                return original(*a, **k)
            finally:
                stack.pop()
                sampler.phase = previous
                if tm and sampler.phase == "restore" and name in SNAP_AFTER:
                    tm_snapshot(f"after {name} #{len(events)}", events)
                event = {"fn": name, "depth": len(stack), "wall_s": round(time.perf_counter() - t0, 3),
                         "rss_before_mib": before, "rss_after_mib": proc_status()["VmRSS"] // 1024}
                events.append(event)
                if STREAM_PATH:  # survives an OOM kill, which discards result.json
                    with open(STREAM_PATH, "a") as stream:
                        stream.write(json.dumps(event) + "\n")

        setattr(owner, name, keep(traced) if keep else traced)

    import importlib

    for dotted in EXTRA_TRACED:
        module_name, _, name = dotted.rpartition(".")
        try:
            wrap(importlib.import_module("beta_engine.infrastructure.db." + module_name) if "." not in module_name
                 else importlib.import_module(module_name), name)
        except ImportError:
            pass
    for name in TRACED:
        if hasattr(repositories.SimulationPersistenceRepository, name):
            wrap(repositories.SimulationPersistenceRepository, name)
        elif hasattr(repositories, name):
            wrap(repositories, name)


def malloc_stats(dump):
    """pymalloc arena usage (sys._debugmallocstats) and glibc mallinfo2 in MiB (diagnostic)."""
    import ctypes

    gc.collect()
    fd = os.dup(2)
    with open(dump, "w") as target:
        os.dup2(target.fileno(), 2)
        try:
            sys._debugmallocstats()
        finally:
            os.dup2(fd, 2)
            os.close(fd)
    text = Path(dump).read_text()
    facts = {}
    for key in ("# arenas allocated current", "# bytes in allocated blocks", "# bytes in available blocks",
                "# bytes lost to pool headers", "# bytes lost to quantization", "# bytes lost to arena alignment",
                "Total"):
        for line in text.splitlines():
            if line.strip().startswith(key) or line.strip().startswith(key.lstrip("# ")):
                digits = "".join(ch for ch in line.split("=")[-1] if ch.isdigit())
                if digits:
                    facts[key] = round(int(digits) / 2**20, 1)
                break

    class Info(ctypes.Structure):
        _fields_ = [(n, ctypes.c_size_t) for n in ("arena", "ordblks", "smblks", "hblks", "hblkhd", "usmblks",
                                                  "fsmblks", "uordblks", "fordblks", "keepcost")]

    libc = ctypes.CDLL("libc.so.6")
    libc.mallinfo2.restype = Info
    info = libc.mallinfo2()
    facts["glibc_arena_mib"] = info.arena // 2**20
    facts["glibc_in_use_mib"] = info.uordblks // 2**20
    facts["glibc_free_held_mib"] = info.fordblks // 2**20
    facts["glibc_mmapped_mib"] = info.hblkhd // 2**20
    status = Path("/proc/self/smaps_rollup").read_text()
    for line in status.splitlines():
        if line.startswith(("Rss:", "Anonymous:", "Private_Dirty:")):
            facts["smaps_" + line.split(":")[0]] = int(line.split()[1]) // 1024
    return facts


def case(args):
    from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour
    import tests.api.test_saved_revision_history_api as http_helpers
    from tests.api.test_saved_revision_history_api import ApiServer
    from urllib import error as urlerror, request as urlrequest

    def _request(method, url, payload=None):
        """Same wire contract as the test helper, but a measurement-only 3 h client timeout.

        The production server and its limits are untouched; every request's real duration
        is recorded per phase, so a >120 s answer is reported as such, never hidden.
        """
        body = None if payload is None else json.dumps(payload).encode()
        req = urlrequest.Request(url, data=body, method=method)
        req.add_header("content-type", "application/json")
        try:
            with urlrequest.urlopen(req, timeout=10800) as response:
                raw = response.read().decode()
                return response.status, (json.loads(raw) if raw else {})
        except urlerror.HTTPError as exc:
            raw = exc.read().decode()
            return int(exc.code), (json.loads(raw) if raw else {})

    http_helpers._request = _request  # the shared inspect/execute/save helpers use this module global
    import tests.api.test_calendar_tour_flow as tour_flow
    tour_flow._request = _request

    if args.deterministic_ids:
        # Same trick as measure_saved_v2_growth.py: only this process's id factory, so two source
        # trees produce byte-comparable Restore revisions (identity, payload and content_hash).
        import itertools

        from types import SimpleNamespace

        from beta_engine.api import deps

        counter = itertools.count(1)
        deps.uuid4 = lambda: SimpleNamespace(hex=f"{next(counter):032x}")
    if args.crash_during_restore:
        # Real process death (no Python cleanup) while the Restore transaction is open.
        def _die():
            time.sleep(args.crash_during_restore)
            os._exit(137)

        crash_timer = threading.Thread(target=_die, daemon=True)
    root = Path(args.root)
    if root.exists():
        raise SystemExit(f"{root} exists; use a fresh case directory")
    root.mkdir(parents=True)
    database = root / "run.sqlite"
    fixture = Path(args.fixture)
    if args.expect_sha:
        actual = sha256_file(fixture)
        if actual != args.expect_sha:
            raise SystemExit(f"fixture SHA-256 mismatch: {actual}")
    shutil.copyfile(fixture, database)
    wal = Path(str(fixture) + "-wal")
    if wal.exists() and wal.stat().st_size:
        raise SystemExit("fixture must be a consolidated SQLite file (non-empty WAL beside it)")
    os.environ.setdefault("BETA_ENGINE_NEW_RUN_SAVED_STORAGE", "saved_v2")
    revisions, head = database_facts(database)
    by_id = {row[0]: row for row in revisions}
    ordered = [row[0] for row in revisions]
    target = ordered[ordered.index(head) - args.target_back] if args.target_back else None

    result = {"schema_version": "native_restore_profile.v1", "args": vars(args) | {"root": str(root)},
              "fixture": {"path": fixture.name, "sha256": args.expect_sha or sha256_file(fixture),
                          "revisions": len(revisions), "head": head,
                          "head_payload_chars": by_id[head][4],
                          "total_payload_chars": sum(row[4] for row in revisions)},
              "target": target and {"revision_id": target, "sequence": by_id[target][1], "kind": by_id[target][2]},
              "phases": [], "timeline": None, "status": "running"}
    sampler = Sampler()
    sampler.start()
    out = root / "result.json"
    events = []
    result["events"] = events
    if args.cprofile:
        import cProfile
        import pstats

        from beta_engine.infrastructure.db import repositories as _repositories

        _original = _repositories.SimulationPersistenceRepository.restore_branch_saved_revision_atomically

        def _profiled(self, *a, **k):
            profile = cProfile.Profile()
            try:
                return profile.runcall(_original, self, *a, **k)
            finally:
                with open(root / "restore.cprofile.txt", "w") as out:
                    pstats.Stats(profile, stream=out).sort_stats("cumulative").print_stats(70)

        _repositories.SimulationPersistenceRepository.restore_branch_saved_revision_atomically = _profiled
    if args.trace:
        if args.malloc_stats:
            MSTATS.append(root)
        if args.tracemalloc:
            import tracemalloc
            tracemalloc.start(1)
        install_trace(events, sampler, tm=args.tracemalloc)

    def flush(status):
        result["status"] = status
        result["timeline"] = sampler.samples[-1500:]
        out.write_text(json.dumps(result, indent=1))

    def phase(name, func):
        sampler.phase = name
        gc.collect()
        reset_peak()
        before_status, before_io = proc_status(), proc_io()
        cpu0, t0 = time.process_time(), time.perf_counter()
        error = None
        try:
            value = func()
        except BaseException as exc:  # noqa: BLE001 - recorded, not hidden
            value, error = None, f"{type(exc).__name__}: {exc}"[:500]
        wall = time.perf_counter() - t0
        after_status, after_io = proc_status(), proc_io()
        record = {"name": name, "wall_s": round(wall, 3), "cpu_s": round(time.process_time() - cpu0, 3),
                  "rss_before_mib": before_status["VmRSS"] // 1024, "rss_after_mib": after_status["VmRSS"] // 1024,
                  "peak_rss_mib": after_status["VmHWM"] // 1024, "peak_anon_mib": after_status.get("RssAnon", 0) // 1024,
                  "io_read_bytes": after_io["read_bytes"] - before_io["read_bytes"],
                  "io_rchar": after_io["rchar"] - before_io["rchar"],
                  "io_write_bytes": after_io["write_bytes"] - before_io["write_bytes"],
                  "io_wchar": after_io["wchar"] - before_io["wchar"], "error": error}
        if args.trim_probe:
            # Diagnostic only: separate live objects from memory the allocator merely holds.
            gc.collect()
            record["rss_after_gc_mib"] = proc_status()["VmRSS"] // 1024
            try:
                import ctypes

                ctypes.CDLL("libc.so.6").malloc_trim(0)
            except OSError:
                pass
            record["rss_after_malloc_trim_mib"] = proc_status()["VmRSS"] // 1024
        if args.trace and args.tracemalloc:
            tm_snapshot(f"after phase {name}", events)
        if args.malloc_stats:
            record["malloc"] = malloc_stats(root / f"pymalloc-after-{name}.txt")
        result["phases"].append(record)
        flush("running")
        if error:
            raise RuntimeError(f"phase {name} failed: {error}")
        return value

    holder = {}
    try:
        with ApiServer(database_url=f"sqlite:///{database}") as server:
            holder["server"] = server
            phases = args.phases.split(",")
            if "settle" in phases:
                # A fixture captured between an executed Tour command and its explicit Save: perform the
                # missing Save (production path) so the live Tour equals the Saved HEAD again.
                def settle():
                    view = inspect(server)
                    result["settle"] = {"was_saved": bool(view.get("saved"))}
                    if not view.get("saved"):
                        save_tour(server)
                phase("settle", settle)
            if "inspect" in phases:
                def first():
                    holder["view0"] = inspect(server)
                    return holder["view0"]
                phase("inspect", first)
            base = f"{server.base_url}/run-containers/run/branches/branch/saved-revisions/{target}/restore"
            if "preflight" in phases or "restore" in phases:
                def pre():
                    code, body = _request("GET", base + "-preflight")
                    assert code == 200 and body["can_restore"], (code, body)
                    holder["pre"] = body
                phase("preflight", pre)
            if "restore" in phases:
                def restore():
                    if args.crash_during_restore:
                        crash_timer.start()
                    body = holder["pre"]
                    code, restored = _request("POST", base, {
                        "expected_head_saved_revision_id": body["saved_head_revision_id"],
                        "expected_draft_version": body["draft_version"],
                        "expected_current_viewer_branch_id": body["current_viewer_branch_id"],
                        "explicit_confirmation": True})
                    assert code == 201, (code, str(restored)[:300])
                    holder["restored"] = {k: restored.get(k) for k in restored if k != "payload"}
                phase("restore", restore)
                result["restore_response_keys"] = sorted(holder.get("restored") or {})
            if "inspect2" in phases:
                def second():
                    holder["view1"] = inspect(server)
                    return holder["view1"]
                phase("inspect2", second)
                view = holder["view1"]
                result["post_restore_view"] = {
                    "saved": view.get("saved"), "week": view["state"]["week"],
                    "tour_fingerprint": view.get("tour_fingerprint"),
                    "checkpoint_fingerprint": view.get("checkpoint_fingerprint"),
                    "saved_head_revision_id": view.get("saved_head_revision_id")}
            if "step" in phases:
                def step():
                    view = inspect(server)
                    execute(server, command(view, args.step_action, name=f"restore-profile-{args.step_action}"))
                phase("step", step)
                phase("save", lambda: save_tour(server))
            if "history" in phases:
                def history():
                    code, body = _request("GET", f"{server.base_url}/run-containers/run/branches/branch/saved-revisions")
                    assert code == 200, (code, str(body)[:300])
                    holder["history_http"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
                phase("history_http", history)
    except BaseException as exc:  # noqa: BLE001
        result["failure"] = f"{type(exc).__name__}: {exc}"[:800]
        sampler.stop.set()
        flush("failed")
        raise
    sampler.stop.set()
    # Leave a consolidated file (no WAL) so a later case can start cold from this exact result.
    con = sqlite3.connect(database)
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    con.close()
    digest, count = history_digest(database)
    result["final_db"] = {"revisions": count, "history_digest": digest,
                          "bytes": database.stat().st_size,
                          "head": database_facts(database)[1]}
    result["history_http_sha256"] = holder.get("history_http")
    con = sqlite3.connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        result["restore_revision"] = con.execute(
            "SELECT revision_id, sequence, kind, content_hash, payload_json FROM branch_saved_revisions "
            "WHERE kind LIKE '%restore%' ORDER BY sequence DESC LIMIT 1").fetchone()
    finally:
        con.close()
    result["process"] = {"ru_maxrss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024,
                         "vmhwm_mib": proc_status()["VmHWM"] // 1024}
    flush("complete")
    print(json.dumps({"status": "complete", "phases": result["phases"], "target": result["target"]}, indent=1))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("case")
    c.add_argument("--fixture", required=True)
    c.add_argument("--expect-sha")
    c.add_argument("--root", required=True)
    c.add_argument("--target-back", type=int, default=1, help="Restore the revision this many steps before HEAD")
    c.add_argument("--phases", default="inspect,restore,inspect2")
    c.add_argument("--step-action", default="transition")
    c.add_argument("--tracemalloc", action="store_true", help="With --trace: tracemalloc snapshots (3-5x slower)")
    c.add_argument("--deterministic-ids", action="store_true", help="Counter-based entity ids (A/B byte comparison)")
    c.add_argument("--cprofile", action="store_true", help="cProfile of the Restore request thread (attribution only, never a timing sample)")
    c.add_argument("--crash-during-restore", type=float, default=0, help="os._exit(137) this many seconds into the Restore request")
    c.add_argument("--malloc-stats", action="store_true", help="pymalloc/glibc/smaps breakdown after each phase")
    c.add_argument("--trim-probe", action="store_true", help="Record RSS after gc.collect() and malloc_trim(0) per phase")
    c.add_argument("--trace", action="store_true", help="Record per-step RSS inside Restore (diagnostic wrappers)")
    args = parser.parse_args(argv)
    case(args)


if __name__ == "__main__":
    main()
