"""Physical SQLite/WAL profile of the actual native W16 production HTTP sequence.

Diagnostic only; never part of pytest or CI. See
docs/SQLITE_WAL_PHYSICAL_PERSISTENCE_V1.md. Run from the root of the engine
tree under test, each case in its own process, with
PYTHONPATH=src:.:tests/api, BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2,
BETA_ENGINE_MATCH_WORKERS=0, PYTHONHASHSEED=0 and REPRO_HARNESS pointing at
``scripts/`` of the pinned #1936 harness 51dbde8990e0118af9827485ac12d3f27286c3e4.

  run      --input <db> --sha <sha256> --stages plan,draw1,... --out <new dir>
           [--max-slots N] [--retry-saves] [--keep] [--keep-each-save]
           [--reader <historical revision id>] [--fail-first-execute]
  restart  --input <db> --sha <sha256> --out <new dir> [--expect-inspection <sha>]
  report   <run dir>                 per request: its SQLite transactions
  compare  <dir containing NN-A/NN-B trial dirs>

Stages, in pinned harness order for the current week: ``plan`` (create-edition
+ Save for each Edition planned two weeks ahead), ``draw1`` / ``drawrest`` /
``drawall`` (submit, approve, draw + Save), ``slots`` (next-slot + Save),
``confirm`` (confirm-result + Save), ``transition`` (Week Transition + Save).

Every write goes to a fresh copy whose SHA-256 is checked first. Every /save
keeps the unchanged 120 s client transport; a timeout is recorded as an
uncertain response and the identical request is retried. Setup reads and
commands may wait longer and are logged with their real duration (the first
cold GET of the 1,040-player W15 state alone exceeds 120 s). Persistence IDs
come from a fixed sequence so arms write the same logical bytes.

Probe options (environment; see scripts/sqlite_wal_probe.py):
PROBE_FRAMES=1 page numbers of every committed frame; PROBE_DBSTAT=1 owning
table of each written page (slow; separate attribution runs only);
PROBE_EXIT_AFTER_COMMIT=<label part> controlled termination right after a
matching committed write (recovery tests).

Windows: /proc counters (I/O bytes, peak reset) are reported as null; memory
uses scripts/process_measurement.py (working set). Physical WAL frame counts
come from the -shm wal-index header on every platform.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import shutil
import sqlite3
import statistics
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sqlite_wal_probe as probe  # noqa: E402
from process_measurement import machine, memory_kib  # noqa: E402

HARNESS = Path(os.environ["REPRO_HARNESS"]) if os.environ.get("REPRO_HARNESS") else None
REQUESTS: list[dict] = []
FAIL = {"armed": False, "fired": False}


def install_failure_injection():
    from beta_engine.application.calendar_tour_service import CalendarTourService
    original = CalendarTourService._verify_installed

    def verify(self, *a, **k):
        if FAIL["armed"]:
            FAIL["armed"], FAIL["fired"] = False, True
            raise ValueError("diagnostic injected failure after the flushed write")
        return original(self, *a, **k)

    CalendarTourService._verify_installed = verify
DB_OUT: dict = {"dir": None}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def status_kib() -> dict:
    try:
        return memory_kib()
    except OSError:
        return {}


def deterministic_ids(seed: str) -> None:
    import beta_engine.api.deps as deps

    counters: dict[str, int] = {}
    lock = threading.Lock()

    def factory(kind: str) -> str:
        with lock:
            counters[kind] = counters.get(kind, 0) + 1
            n = counters[kind]
        return f"{kind}-{hashlib.sha256(f'{seed}:{kind}:{n}'.encode()).hexdigest()[:32]}"

    deps._new_product_entity_id = factory


def install_request_log(db: Path, setup_timeout: float = 3600.0) -> None:
    from urllib import request as urlrequest
    from urllib.parse import urlsplit

    original = urlrequest.urlopen

    def logged(req, *args, **kwargs):
        target = req.full_url if hasattr(req, "full_url") else str(req)
        endpoint = urlsplit(target).path
        method = req.get_method() if hasattr(req, "get_method") else "GET"
        short = endpoint.rsplit("/branches/branch", 1)[-1] or endpoint
        if not endpoint.endswith("/save"):
            kwargs["timeout"] = setup_timeout
        index = len(REQUESTS) + 1
        label = f"{index:03d} {method} {short}"
        probe.set_label(label)
        with contextlib.suppress(OSError):
            Path("/proc/self/clear_refs").write_text("5")
        before_io, before_hdr, before_sizes = probe.process_io(), probe.shm_header(db), probe.file_sizes(db)
        t0, c0 = time.perf_counter(), time.process_time()
        status = None
        try:
            response = original(req, *args, **kwargs)
            status = getattr(response, "status", None)
            return response
        except BaseException as exc:
            status = getattr(exc, "code", type(exc).__name__)
            raise
        finally:
            after_io, after_hdr = probe.process_io(), probe.shm_header(db)
            row = {"label": label, "method": method, "endpoint": short, "status": status,
                   "wall_to_headers_s": round(time.perf_counter() - t0, 3),
                   "process_cpu_s": round(time.process_time() - c0, 3),
                   "peak_rss_kib": status_kib().get("VmHWM"),
                   "io": {k: after_io.get(k, 0) - before_io.get(k, 0) for k in ("wchar", "write_bytes", "rchar", "read_bytes", "syscw")},
                   "sizes_before": before_sizes, "sizes_after": probe.file_sizes(db),
                   "shm_before": before_hdr, "shm_after": after_hdr,
                   "transport_timeout_s": kwargs.get("timeout")}
            REQUESTS.append(row)
            with (DB_OUT["dir"] / "requests.jsonl").open("a") as stream:
                stream.write(json.dumps(row, default=str) + "\n")
            print("REQ", json.dumps({k: row[k] for k in ("label", "status", "wall_to_headers_s", "process_cpu_s")},
                                    default=str), file=sys.stderr, flush=True)
            probe.set_label("between")

    urlrequest.urlopen = logged


def harness():
    import runpy
    if HARNESS is None:
        raise SystemExit("REPRO_HARNESS must point at scripts/ of the pinned harness 51dbde8")
    return runpy.run_path(str(HARNESS / "giant_native_five_season_load.py"), run_name="repro")


def fields_for(server, ns, editions):
    from tests.api.test_calendar_tour_flow import inspect
    repo = server.app.state.runtime.repository
    world = repo.get_initial_world(run_id="run", branch_id="branch")
    if world.lifecycle_policy.requires_turn_pro:
        initial = tuple(sorted(world.initial_turn_pro.professional_player_ids))
    else:
        initial = tuple(sorted(p.player_id for p in world.players))
    view = inspect(server)
    active = {p["player_id"] for p in view["players"]}
    eligible = [pid for pid in initial if pid in active]
    season, week = editions[0].season, editions[0].week
    base = (season * 127 + week * 19) % len(eligible)
    return {e.edition_id: [eligible[(base + e.entrant_offset + n) % len(eligible)] for n in range(e.size)]
            for e in editions}


def history(database: Path) -> dict:
    with contextlib.closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as c:
        head = c.execute("SELECT saved_head_revision_id FROM run_branches WHERE run_id='run' AND branch_id='branch'").fetchone()[0]
        out = {"saved_head_revision_id": head}
        for name, sql in {
            "revisions": "SELECT revision_id, parent_revision_id, sequence, kind, content_hash, payload_json, change_summary_json FROM branch_saved_revisions ORDER BY sequence, revision_id",
            "audit": "SELECT audit_event_id, saved_revision_id, payload_json FROM branch_revision_audit_events ORDER BY audit_event_id",
            "nodes": "SELECT run_id, digest, body FROM saved_revision_nodes ORDER BY 1, 2",
            "drafts": "SELECT draft_id, base_revision_id, status, change_count, draft_version, draft_schema_version, changes_json FROM branch_working_drafts ORDER BY 1",
            "checkpoint": "SELECT run_id, branch_id, fingerprint, payload_json FROM calendar_player_sporting_checkpoints ORDER BY 1, 2",
            "tour": "SELECT run_id, branch_id, fingerprint, payload_json FROM calendar_tour_authorities ORDER BY 1, 2",
            "matches": "SELECT * FROM calendar_standalone_matches ORDER BY 1, 2",
            "branches": "SELECT * FROM run_branches ORDER BY 1",
        }.items():
            digest = hashlib.sha256()
            count = 0
            for row in c.execute(sql):
                digest.update(repr(row).encode())
                count += 1
            out[name] = {"count": count, "sha256": digest.hexdigest()}
        out["quick_check"] = c.execute("PRAGMA quick_check").fetchall()
    return out


def backup(database: Path, destination: Path) -> dict:
    with contextlib.closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as src, \
            contextlib.closing(sqlite3.connect(destination)) as dst:
        src.backup(dst)
        assert dst.execute("PRAGMA quick_check").fetchall() == [("ok",)]
    os.chmod(destination, 0o444)
    return {"database": str(destination), "sha256": sha256(destination), "size_bytes": destination.stat().st_size}


class LongReader:
    """Reads one real historical Saved revision through the history API while
    the next Save commits. Started right before the Save request."""

    def __init__(self, server, revision_id: str, delay: float = 0.0):
        self.server, self.revision_id, self.delay = server, revision_id, delay
        self.result: dict = {}
        self.thread = threading.Thread(target=self._run, name="long-reader", daemon=True)

    def _run(self):
        from tests.api.test_saved_revision_history_api import _request
        time.sleep(self.delay)
        url = (self.server.base_url + f"/run-containers/run/branches/branch/saved-revisions/{self.revision_id}")
        t0 = time.perf_counter()
        code, body = _request("GET", url)
        self.result = {"status": code, "wall_s": time.perf_counter() - t0, "t_start": t0,
                       "t_end": time.perf_counter(), "bytes": len(json.dumps(body))}

    def start(self):
        self.thread.start()


def run_stages(server, ns, stages, out: Path, db: Path, args) -> list[dict]:
    from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour
    schedule = ns["make_schedule"](5, 60, profile="compatible")
    view = inspect(server)
    week = view["state"]["week"]
    season_index, week_no = week["season_index"], week["week"]
    plan = [e for e in schedule if (e.season, e.week - 2) == (season_index, week_no)]
    play = [e for e in schedule if (e.season, e.week) == (season_index, week_no)]
    fields = fields_for(server, ns, play) if play else {}
    log = []

    def saved(step):
        if args.reader:
            revision = args.reader
            # Starts its own read args.reader_delay seconds after the Save is sent.
            reader = LongReader(server, revision, args.reader_delay)
        from tests.api.test_calendar_tour_flow import tour_url
        from tests.api.test_saved_revision_history_api import _request
        view = inspect(server)
        assert not view["saved"]
        body = {"expected_draft_version": view["draft_version"],
                "expected_calendar_tour_fingerprint": view["tour_fingerprint"]}
        t0 = time.perf_counter()
        if args.reader:
            reader.start()
        try:
            code, receipt = _request("POST", tour_url(server) + "/save", body)
        except TimeoutError:
            code, receipt = None, {}
        row = {"step": step, "save_wall_s": time.perf_counter() - t0, "http_status": code,
               "revision_id": receipt.get("saved_revision", {}).get("revision_id") if code == 201 else None}
        if code is None:
            # Uncertain response at the unchanged 120 s client deadline. Let the
            # server finish (the next inspect waits for the writer), then retry.
            row["uncertain"] = True
            if args.reader:
                reader.thread.join()
            view_after = inspect(server)
            code_r, receipt_r = _request("POST", tour_url(server) + "/save", body)
            row["uncertain_retry"] = {"http_status": code_r, "saved": view_after["saved"],
                                      "head": view_after["saved_head_revision_id"]}
            row["revision_id"] = view_after["saved_head_revision_id"]
        else:
            assert code == 201, receipt
        if args.retry_saves:
            # The same request again, as after an uncertain/lost response.
            code2, again = _request("POST", tour_url(server) + "/save", body)
            after = inspect(server)
            row["retry"] = {"http_status": code2, "saved": after["saved"],
                            "head": after["saved_head_revision_id"],
                            "detail": again.get("detail") if isinstance(again, dict) else None}
            assert code2 == 409 and after["saved"] and after["saved_head_revision_id"] == row["revision_id"], row
        if args.reader:
            reader.thread.join()
            row["reader"] = reader.result
        log.append(row)
        if args.keep_each_save:
            row["backup"] = backup(db, out / f"after-{len(log):02d}-{step.replace(':', '_')}.sqlite")

    for stage in stages:
        if stage == "plan":
            for event in plan:
                # Same payload as the pinned harness _plan_edition; its Save is
                # issued by saved() so an optional reader can span the commit.
                payload_view = inspect(server)
                w = payload_view["state"]["week"]
                payload = {
                    "schema_version": "calendar_tournament_edition.v2",
                    "edition_id": event.edition_id,
                    "name": (f"World Championship compatibility surrogate ({event.size}-entrant Main)"
                             if event.is_world_championship and event.size <= 8
                             else f"{event.tier.title()} Load Cup S{event.season + 1} W{event.week}"),
                    "week": {**w, "week": event.week},
                    "announcement_week": {**w, "week": event.week - 1},
                    "start_slot": 1, "simulation_seed": 90100 + event.number,
                    "main_entrant_count": event.size, "ranked": True,
                    "validity_weeks": ns["WEEKS_PER_SEASON"], "point_table": event.point_table,
                }
                execute(server, command(payload_view, "create-edition", name=event.edition_id + ":plan", data=payload))
                saved("plan:" + event.edition_id)
        elif stage in ("draw1", "drawall", "drawrest"):
            for event in {"draw1": play[:1], "drawall": play, "drawrest": play[1:]}[stage]:
                execute(server, command(inspect(server), "submit", name=event.edition_id + ":submit",
                                        edition_id=event.edition_id, data={"player_ids": fields[event.edition_id]}))
                for action in ("approve", "draw"):
                    execute(server, command(inspect(server), action, name=event.edition_id + ":" + action,
                                            edition_id=event.edition_id))
                saved("draw:" + event.edition_id)
        elif stage == "slots":
            count = 0
            while True:
                view = inspect(server)
                slot = view["next_slot"]
                if slot is None:
                    break
                count += 1
                if args.fail_first_execute and count == 1:
                    # Real production write, failed AFTER the flush of the
                    # rewritten live rows: the whole transaction must roll back.
                    from tests.api.test_calendar_tour_flow import tour_url
                    from tests.api.test_saved_revision_history_api import _request
                    cmd = command(view, "next-slot", name=f"load-s{season_index + 1}-w{week_no}-slot-{count}")
                    code, preview = _request("POST", tour_url(server) + "/preview", cmd)
                    assert code == 200, preview
                    request = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                               "explicit_confirmation": True}
                    FAIL["armed"] = True
                    code, body = _request("POST", tour_url(server) + "/execute", request)
                    after_fail = inspect(server)
                    log.append({"step": "injected-failure", "http_status": code,
                                "detail": body.get("detail") if isinstance(body, dict) else None,
                                "injected": FAIL["fired"],
                                "unchanged": {k: after_fail[k] == view[k] for k in
                                              ("saved", "saved_head_revision_id", "checkpoint_fingerprint",
                                               "tour_fingerprint", "draft_version")}})
                    assert code != 201 and FAIL["fired"] and all(log[-1]["unchanged"].values()), log[-1]
                    view = after_fail
                held = None
                if args.hold_reader and count == 1:
                    import subprocess
                    status_file, release = out / "hold-reader.json", out / "hold-reader.release"
                    held = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "hold-reader",
                                             "--database", str(db), "--revision", args.hold_reader,
                                             "--status", str(status_file), "--release", str(release)])
                    while not status_file.exists():
                        if held.poll() is not None:
                            raise SystemExit("hold-reader failed")
                        time.sleep(0.2)
                    log.append({"step": "hold-reader-snapshot", **json.loads(status_file.read_text()),
                                "shm": probe.shm_header(db)})
                execute(server, command(view, "next-slot", name=f"load-s{season_index + 1}-w{week_no}-slot-{count}"))
                saved(f"slot:{count}")
                if held is not None:
                    release.touch()
                    held.wait(timeout=600)
                    log.append({"step": "hold-reader-released", **json.loads(status_file.read_text()),
                                "shm": probe.shm_header(db), "sizes": probe.file_sizes(db)})
                    log.append({"step": "deferred-checkpoint", **deferred_checkpoint(db)})
                if args.max_slots and count >= args.max_slots:
                    break
        elif stage == "confirm":
            for event in play:
                execute(server, command(inspect(server), "confirm-result", name=event.edition_id + ":confirm",
                                        edition_id=event.edition_id))
                saved("confirm:" + event.edition_id)
        elif stage == "transition":
            execute(server, command(inspect(server), "transition",
                                    name=f"load-s{season_index + 1}-week-{week_no}-transition"))
            saved("transition")
        else:
            raise SystemExit(f"unknown stage {stage}")
    return log


def cmd_run(args):
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    work = out / "work.sqlite"
    if sha256(args.input) != args.sha:
        raise SystemExit("input SHA mismatch")
    shutil.copyfile(args.input, work)
    os.chmod(work, 0o644)
    if sha256(work) != args.sha:
        raise SystemExit("copy SHA mismatch")
    probe.install(work)
    probe.stream_to(out / "transactions.jsonl")
    DB_OUT["dir"] = out
    install_request_log(work)
    from tests.api.test_calendar_tour_flow import inspect
    from tests.api.test_saved_revision_history_api import ApiServer
    env = environment()
    deterministic_ids(args.id_seed)
    if args.fail_first_execute:
        install_failure_injection()
    ns = harness()
    result = {"environment": env, "input": str(args.input), "input_sha256": args.sha, "stages": args.stages,
              "before": history(work)}
    t0 = time.perf_counter()
    with ApiServer(database_url=f"sqlite:///{work}") as server:
        view = inspect(server)
        result["start_position"] = view["state"]["week"]
        result["steps"] = run_stages(server, ns, args.stages.split(","), out, work, args)
        final = inspect(server)
        result["final_position"] = final["state"]["week"]
        result["final_saved"] = final["saved"]
        result["final_inspection_sha256"] = hashlib.sha256(json.dumps(final, sort_keys=True).encode()).hexdigest()
        result["final_head"] = final["saved_head_revision_id"]
    result["total_wall_s"] = time.perf_counter() - t0
    result["after"] = history(work)
    # Linux: since the last per-request peak reset; per-request peaks are in requests.jsonl.
    result["peak_rss_kib_since_last_reset"] = status_kib().get("VmHWM")
    if args.keep:
        result["post"] = backup(work, out / "post.sqlite")
    probe.dump(out / "transactions.jsonl")
    (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n")
    for suffix in ("", "-wal", "-shm"):
        Path(str(work) + suffix).unlink(missing_ok=True)
    print(json.dumps({k: result[k] for k in ("total_wall_s", "start_position", "final_position", "steps")}, indent=1, default=str))


def cmd_hold_reader(args):
    """Separate process: one SQLite read transaction over a real historical
    revision's actual bytes (envelope + every reachable Saved v2 node), held
    until the release file appears. Reads only; never checkpoints."""
    started = time.perf_counter()
    connection = sqlite3.connect(Path(args.database).resolve().as_uri() + "?mode=ro", uri=True,
                                 isolation_level=None)
    connection.execute("BEGIN")
    envelope = connection.execute("SELECT payload_json FROM branch_saved_revisions WHERE revision_id = ?",
                                  (args.revision,)).fetchone()[0]
    root = json.loads(envelope)["saved_v2"]["root"]
    seen, stack, total, digest = set(), [root], 0, hashlib.sha256()
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        body = connection.execute("SELECT body FROM saved_revision_nodes WHERE run_id = 'run' AND digest = ?",
                                  (node,)).fetchone()[0]
        total += len(body)
        digest.update(body.encode())
        header = json.loads(body.partition("\n")[0])
        stack.extend(header["c"])
    status = {"snapshot_taken_s": time.perf_counter() - started, "nodes": len(seen), "chars": total,
              "logical_chars": json.loads(envelope)["saved_v2"]["chars"], "nodes_sha256": digest.hexdigest()}
    Path(args.status).write_text(json.dumps(status))
    release = Path(args.release)
    while not release.exists() and time.perf_counter() - started < 7200:
        time.sleep(0.2)
    connection.execute("COMMIT")
    connection.close()
    status["held_s"] = time.perf_counter() - started
    Path(args.status).write_text(json.dumps(status))


def deferred_checkpoint(db: Path) -> dict:
    """Instrumented only: the checkpoint a held reader postponed."""
    before = probe.shm_header(db)
    with contextlib.closing(sqlite3.connect(db, isolation_level=None)) as c:
        t0 = time.perf_counter()
        busy, log_frames, done = c.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
        elapsed = time.perf_counter() - t0
    return {"shm_before": before, "busy": busy, "wal_frames": log_frames, "checkpointed": done,
            "seconds": elapsed, "shm_after": probe.shm_header(db), "sizes": probe.file_sizes(db)}


def sqlite_library() -> dict:
    """The linked SQLite library and the PRAGMAs a production connection uses."""
    with contextlib.closing(sqlite3.connect(":memory:")) as c:
        options = [row[0] for row in c.execute("PRAGMA compile_options")]
        library_default = c.execute("PRAGMA secure_delete").fetchone()[0]
    out = {"version": sqlite3.sqlite_version, "secure_delete_compile_option": "SECURE_DELETE" in options,
           "secure_delete_library_default": library_default,
           "compile_defaults": [o for o in options if o.startswith("DEFAULT_")]}
    try:
        from sqlalchemy import text
        from beta_engine.infrastructure.db.engine import DatabaseSettings, create_sqlite_engine
        engine = create_sqlite_engine(DatabaseSettings(url="sqlite://"))
        with engine.connect() as connection:
            out["production_connection"] = {name: connection.execute(text(f"PRAGMA {name}")).scalar()
                                            for name in ("secure_delete", "synchronous", "journal_mode",
                                                         "wal_autocheckpoint", "journal_size_limit",
                                                         "cache_size", "page_size", "mmap_size", "foreign_keys")}
        engine.dispose()
    except Exception as exc:  # report only
        out["production_connection_error"] = repr(exc)
    return out


def environment() -> dict:
    import subprocess

    def git(*a):
        return subprocess.run(["git", *a], capture_output=True, text=True).stdout.strip()

    return {"head": git("rev-parse", "HEAD"), "tree": git("rev-parse", "HEAD^{tree}"),
            "dirty": bool(git("status", "--porcelain", "--untracked-files=no")),
            "machine": machine(), "sqlite": sqlite_library(),
            "env": {k: os.environ.get(k) for k in ("BETA_ENGINE_NEW_RUN_SAVED_STORAGE", "BETA_ENGINE_MATCH_WORKERS",
                                                   "PYTHONHASHSEED", "PROBE_FRAMES", "PROBE_FRAME_HASH", "PROBE_DBSTAT")}}


def cmd_restart(args):
    """Fresh process on a post-run copy: first read, history API, equality."""
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    work = out / "work.sqlite"
    if sha256(args.input) != args.sha:
        raise SystemExit("input SHA mismatch")
    shutil.copyfile(args.input, work)
    os.chmod(work, 0o644)
    for suffix in ("-wal", "-shm"):
        source = Path(str(args.input) + suffix)
        if source.exists():
            shutil.copyfile(source, Path(str(work) + suffix))
    probe.install(work)
    probe.stream_to(out / "transactions.jsonl")
    DB_OUT["dir"] = out
    install_request_log(work)
    from tests.api.test_calendar_tour_flow import inspect
    from tests.api.test_saved_revision_history_api import ApiServer
    ns = harness()
    result = {"environment": environment(), "input": str(args.input), "before": history(work)}
    with ApiServer(database_url=f"sqlite:///{work}") as server:
        t0 = time.perf_counter()
        view = inspect(server)
        result["first_inspect_wall_s"] = time.perf_counter() - t0
        result["inspection_sha256"] = hashlib.sha256(json.dumps(view, sort_keys=True).encode()).hexdigest()
        result["saved"] = view["saved"]
        result["head"] = view["saved_head_revision_id"]
        ns["verify_saved_history_http"](server, view["saved_head_revision_id"])
        result["history_api_verified"] = True
    result["after"] = history(work)
    result["revision_count"] = ns["verify_saved_v2_sqlite_history"](work, result["head"])
    if args.expect_inspection:
        result["inspection_equal"] = result["inspection_sha256"] == args.expect_inspection
    probe.dump(out / "transactions.jsonl")
    (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n")
    for suffix in ("", "-wal", "-shm"):
        Path(str(work) + suffix).unlink(missing_ok=True)
    print(json.dumps({k: result[k] for k in ("first_inspect_wall_s", "saved", "head", "revision_count", "inspection_sha256")}, indent=1))



# ---------------------------------------------------------------- reporting

MB = 1024 * 1024


def _mb(value):
    return None if value is None else round(value / MB, 2)


def load(path: Path):
    reqs = [json.loads(l) for l in (path / "requests.jsonl").read_text().splitlines() if l.strip()]
    txns = [json.loads(l) for l in (path / "transactions.jsonl").read_text().splitlines() if l.strip()]
    return reqs, txns


def report(path: Path, only: str | None = None):
    reqs, txns = load(path)
    by_label: dict[str, list] = {}
    for t in txns:
        by_label.setdefault(t["label"], []).append(t)
    for r in reqs:
        if only and only not in r["endpoint"]:
            continue
        if r["endpoint"] == "/health":
            continue
        ts = by_label.get(r["label"], [])
        writers = [t for t in ts if t["writes"]]
        print(f"{r['label']:<40} {r['status']} wall {r['wall_to_headers_s']:7.1f}s cpu {r['process_cpu_s']:7.1f}s "
              f"peak {(r['peak_rss_kib'] or 0)/1048576:5.2f}GiB  write_bytes {_mb(r['io'].get('write_bytes'))}MB wchar {_mb(r['io'].get('wchar'))}MB "
              f"db {r['sizes_after']['db_bytes']/MB:7.1f}MB wal {r['sizes_after']['wal_bytes']/MB:7.1f}MB")
        for t in ts:
            if not t["writes"] and (t.get("txn_s") or 0) < 1:
                continue
            w = t.get("wal") or {}
            f = t.get("frames") or {}
            top = sorted(t["stmts"].items(), key=lambda kv: -kv[1])[:6]
            print(f"   {t['begin']:<16} {t['end']:<8} txn {t['txn_s']:7.2f}s lockwait {t['lock_wait_s'] or 0:5.2f}s "
                  f"lockhold {t['lock_hold_s'] or 0:7.2f}s sql {t['sql_s']:6.2f}s flush {t['flush_s']:6.2f}s "
                  f"end_call {t['end_call_s']:6.2f}s params {t['param_bytes']/MB:7.1f}MB")
            if t["writes"]:
                print(f"      frames +{w.get('frames_appended')} backfilled {w.get('backfilled_in_call')} gen_changed {w.get('wal_generation_changed')} "
                      f"mx {w.get('mx_before')}->{w.get('mx_after')} nb {w.get('backfill_before')}->{w.get('backfill_after')} "
                      f"thread_io wb {_mb(t.get('thread_io', {}).get('write_bytes'))}MB wchar {_mb(t.get('thread_io', {}).get('wchar'))}MB")
                if f:
                    print(f"      distinct {f['distinct_pages']} same-txn-rewrites {f['frames_rewriting_page_in_same_txn']} "
                          f"already-in-wal {f['pages_already_in_wal_generation']} beyond-db {f['pages_beyond_previous_db_size']} "
                          f"identical {f.get('identical_page_rewrites')}/{f.get('compared_page_versions')} owners {f.get('pages_by_owner')}")
                print(f"      stmts {top}")



def trial(path: Path) -> dict:
    reqs = [json.loads(l) for l in (path / "requests.jsonl").read_text().splitlines() if l.strip()]
    txns = [json.loads(l) for l in (path / "transactions.jsonl").read_text().splitlines() if l.strip()]
    result = json.loads((path / "result.json").read_text())
    out = {"name": path.name, "total_wall_s": result["total_wall_s"],
           "after": result["after"], "final_inspection": result.get("final_inspection_sha256"),
           "steps": result["steps"], "tree": result["environment"]["tree"]}
    for kind in ("execute", "save"):
        rows = [r for r in reqs if r["endpoint"] == f"/calendar-tour/{kind}" and r["status"] == 201]
        if kind == "execute":
            # The first real execute of the measured command (helper retries excluded).
            rows = rows[:1]
        else:
            rows = rows[:1]
        if not rows:
            continue
        r = rows[0]
        writers = [t for t in txns if t["label"] == r["label"] and t["writes"]]
        t = writers[0] if writers else {}
        out[kind] = {
            "wall_s": r["wall_to_headers_s"], "cpu_s": r["process_cpu_s"],
            "peak_rss_gib": (r["peak_rss_kib"] or 0) / 1048576,
            "write_bytes_mb": _mb(r["io"].get("write_bytes")), "wchar_mb": _mb(r["io"].get("wchar")),
            "db_mb": r["sizes_after"]["db_bytes"] / MB, "wal_mb": r["sizes_after"]["wal_bytes"] / MB,
            "lock_hold_s": t.get("lock_hold_s"), "lock_wait_s": t.get("lock_wait_s"),
            "sql_s": t.get("sql_s"), "flush_s": t.get("flush_s"), "commit_s": t.get("end_call_s"),
            "frames": (t.get("wal") or {}).get("frames_appended"),
            "backfilled": (t.get("wal") or {}).get("backfilled_in_call"),
            "commit_thread_write_mb": _mb((t.get("thread_io") or {}).get("write_bytes")),
        }
    return out


def compare(root: Path):
    trials = [trial(p) for p in sorted(root.iterdir()) if p.is_dir() and (p / "result.json").exists()]
    keys = [("execute", k) for k in ("wall_s", "cpu_s", "lock_hold_s", "commit_s", "frames", "write_bytes_mb", "wal_mb", "db_mb", "peak_rss_gib")] + \
           [("save", k) for k in ("wall_s", "cpu_s", "lock_hold_s", "commit_s", "frames", "write_bytes_mb", "peak_rss_gib")]
    header = "trial      " + " ".join(f"{a[:2]}.{b[:12]:>12}" for a, b in keys) + "  total_s"
    print(header)
    for t in trials:
        cells = []
        for a, b in keys:
            v = t.get(a, {}).get(b)
            cells.append(f"{v:15.2f}" if isinstance(v, float) else f"{str(v):>15}")
        print(f"{t['name']:<10} " + " ".join(cells) + f" {t['total_wall_s']:8.1f}")
    print()
    for arm in ("A", "B"):
        group = [t for t in trials if t["name"].endswith(arm)]
        if not group:
            continue
        print(f"arm {arm} n={len(group)} tree {group[0]['tree'][:12]}")
        for a, b in keys:
            values = [t.get(a, {}).get(b) for t in group if t.get(a, {}).get(b) is not None]
            if values:
                print(f"   {a}.{b:<16} mean {statistics.mean(values):10.3f}  min {min(values):10.3f}  max {max(values):10.3f}")
    print()
    reference = trials[0]["after"]
    equal = all(t["after"] == reference for t in trials)
    inspections = {t["final_inspection"] for t in trials}
    print("logical state (revisions, audit, nodes, drafts, live checkpoint, Tour, matches, branches) equal across all trials:", equal)
    print("final Tour inspection digests:", inspections)
    for t in trials:
        print(t["name"], [(s["step"], s.get("http_status"), (s.get("retry") or {}).get("http_status"), s.get("revision_id")) for s in t["steps"]])
    if not equal:
        for t in trials:
            diff = {k: v for k, v in t["after"].items() if reference.get(k) != v}
            print(t["name"], "differs:", list(diff))




def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--input", type=Path, required=True)
    r.add_argument("--sha", required=True)
    r.add_argument("--stages", required=True)
    r.add_argument("--out", type=Path, required=True)
    r.add_argument("--id-seed", default="w16-phys")
    r.add_argument("--keep", action="store_true")
    r.add_argument("--keep-each-save", action="store_true")
    r.add_argument("--max-slots", type=int, default=0)
    r.add_argument("--reader", default=None, help="historical revision id read across each Save commit")
    r.add_argument("--reader-delay", type=float, default=0.0)
    r.add_argument("--retry-saves", action="store_true")
    r.add_argument("--fail-first-execute", action="store_true")
    r.add_argument("--hold-reader", default=None,
                   help="historical revision whose bytes a separate process reads in one SQLite "
                        "read transaction held across the first slot command and its Save")
    h = sub.add_parser("hold-reader")
    h.add_argument("--database", required=True)
    h.add_argument("--revision", required=True)
    h.add_argument("--status", required=True)
    h.add_argument("--release", required=True)
    q = sub.add_parser("restart")
    q.add_argument("--input", type=Path, required=True)
    q.add_argument("--sha", required=True)
    q.add_argument("--out", type=Path, required=True)
    q.add_argument("--expect-inspection", default=None)
    rep = sub.add_parser("report")
    rep.add_argument("dir", type=Path)
    rep.add_argument("--only", default=None)
    cmp_ = sub.add_parser("compare")
    cmp_.add_argument("dir", type=Path)
    args = parser.parse_args()
    if args.cmd == "report":
        return report(args.dir, args.only)
    if args.cmd == "compare":
        return compare(args.dir)
    {"run": cmd_run, "restart": cmd_restart, "hold-reader": cmd_hold_reader}[args.cmd](args)


if __name__ == "__main__":
    main()
