"""Late-season Inspect -> Execute -> explicit Save profile on the #1936 after-W15 snapshot.

Diagnostic only; never part of pytest or CI and never a pass criterion.
Run from the root of the source tree under test with PYTHONPATH=src:.:tests/api,
BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2, BETA_ENGINE_MATCH_WORKERS=0 and
PYTHONHASHSEED=0. REPRO_HARNESS points at scripts/ of the pinned harness
51dbde8990e0118af9827485ac12d3f27286c3e4. REPRO_SCRIPT points at #1945's
scripts/repro_w16_draw_save.py (f23eb3f), whose copy, backup, history and
deterministic-id helpers this driver reuses unchanged (default: the copy in the
tree under test). Every write goes to a fresh disposable copy whose SHA-256 is
checked first; inputs are never opened for writing. See
docs/NATIVE_TOUR_EXECUTE_SAVED_SOURCE_REUSE_V1.md.

Subcommands
  advance  after-W15 -> the pinned harness week loop for S1 W16 and W17
           (plan W+2 + Save, submit/approve/draw + Save per Edition, slots + Save,
           confirm + Save, transition + Save). Read-only SQLite backups:
             w16e1-pre-save   W16 Edition 1 drawn (first Tour entry), before its Save
             w17-pre-transition  W17 confirmed and saved, before the transition
             after-W17        the transition Save, opening S1 W18
  measure  one case in THIS fresh process:
             cold-inspect    first GET after restart, then a second GET
             draw-save       GET, POST /save                (input w16e1-pre-save)
             transition      GET, preview, execute transition (+ the harness's exact
                             replayed execute), GET, POST /save (input w17-pre-transition)
             plan            GET, preview, execute create-edition for W20, GET, POST /save
                             (input after-W17; the ARM nightly timed out here)
             w18             the harness continuation from after-W17: first cold GET,
                             plan W20 (create-edition + Save each), W18 Edition
                             submit/approve/draw, Draw Save
           mode timing   : no instrumentation
           mode phases   : inclusive wall/thread-CPU per named function, per request
           mode identity : phases + the identity of each repeated large computation

Transport: every measured /save keeps the unchanged 120 s client timeout; after
a timeout the driver waits for the server's own outcome. Other requests use a
long setup transport so the scenario can continue; each request's real duration
is recorded and anything above 120 s is reported, never hidden.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import functools
import gc
import hashlib
import importlib.util
import json
import os
import sys
import threading
import time
import traceback
from pathlib import Path

REPRO = None
T0 = time.perf_counter()


def repro():
    global REPRO
    if REPRO is None:
        path = Path(os.environ.get("REPRO_SCRIPT", "scripts/repro_w16_draw_save.py")).resolve()
        spec = importlib.util.spec_from_file_location("repro_w16_draw_save", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        REPRO = module
    return REPRO


# ------------------------------------------------------------------ request log

REQUESTS: list[dict] = []
COMMITS: list[float] = []
PHASE_TABLE: dict = {}
IDENTITY: list[dict] = []
CURRENT = {"label": None}


def status_kib() -> dict:
    out = {}
    for line in Path("/proc/self/status").read_text().splitlines():
        key, _, value = line.partition(":")
        if key in ("VmRSS", "VmHWM"):
            out[key] = int(value.split()[0])
    return out


def install_commit_clock():
    from sqlalchemy import event
    from sqlalchemy.orm import Session

    @event.listens_for(Session, "after_commit")
    def _after_commit(session):  # noqa: ARG001
        COMMITS.append(time.perf_counter())


def install_transport(setup_timeout: float = 7200.0):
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
        timeout = kwargs.get("timeout", 120)
        phases_before = copy.deepcopy(PHASE_TABLE)
        identity_before = len(IDENTITY)
        commits_before = len(COMMITS)
        with contextlib.suppress(OSError):
            Path("/proc/self/clear_refs").write_text("5")
        rss0 = status_kib()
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
            wall, cpu = time.perf_counter() - t0, time.process_time() - c0
            rss1 = status_kib()
            row = {"index": len(REQUESTS) + 1, "label": CURRENT["label"], "method": method,
                   "endpoint": short, "status": status, "wall_s": round(wall, 3),
                   "process_cpu_s": round(cpu, 3), "transport_timeout_s": timeout,
                   "over_120_s": wall > 120.0,
                   "rss_before_kib": rss0.get("VmRSS"), "peak_rss_kib": rss1.get("VmHWM")}
            new_commits = COMMITS[commits_before:]
            if new_commits:
                row["last_commit_after_send_s"] = round(new_commits[-1] - t0, 3)
                row["commits"] = len(new_commits)
            if PHASE_TABLE:
                row["phases"] = phase_diff(phases_before, PHASE_TABLE)
            if len(IDENTITY) > identity_before:
                row["identity"] = IDENTITY[identity_before:]
            REQUESTS.append(row)
            brief = {k: v for k, v in row.items() if k not in ("phases", "identity")}
            print("REQ", json.dumps(brief), file=sys.stderr, flush=True)

    urlrequest.urlopen = logged


def phase_diff(before: dict, after: dict) -> dict:
    out = {}
    for label, row in after.items():
        prior = before.get(label, {"calls": 0, "wall_s": 0.0, "cpu_s": 0.0})
        calls = row["calls"] - prior["calls"]
        if calls:
            out[label] = {"calls": calls, "wall_s": round(row["wall_s"] - prior["wall_s"], 3),
                          "cpu_s": round(row["cpu_s"] - prior["cpu_s"], 3)}
    return dict(sorted(out.items(), key=lambda kv: -kv[1]["cpu_s"]))


# ------------------------------------------------------------- attribution

EXTRA_PHASES = [
    # categories: H history/authority, D strict decode, E canonical encode,
    # F fingerprint, R replay, W write
    ("beta_engine.application.calendar_native_tour_context", "native_working_context", "R native_working_context"),
    ("beta_engine.application.calendar_native_tour_context", "capture_live_tour_entry_triggers", "R capture_live_tour_entry_triggers"),
    ("beta_engine.application.calendar_tour_appended_slot_verification", "verify_appended_next_slot", "R verify_appended_next_slot"),
    ("beta_engine.infrastructure.db.saved_v2_store", "SavedV2Store.read_payload", "H saved_v2 read_payload"),
    ("beta_engine.infrastructure.db.saved_v2_store", "SavedV2Store.verify_revision", "H saved_v2 verify_revision"),
    ("beta_engine.application.calendar_tour_service", "CalendarTourService.inspect", "S service.inspect"),
    ("beta_engine.application.calendar_tour_service", "CalendarTourService.preview", "S service.preview"),
    ("beta_engine.application.calendar_tour_service", "CalendarTourService.execute", "S service.execute"),
    ("beta_engine.application.calendar_tour_service", "CalendarTourService._context", "R service._context"),
    ("beta_engine.application.run_working_draft_service", "RunWorkingDraftService.save_calendar_tour", "S service.save_calendar_tour"),
    ("beta_engine.application.calendar_native_tour_context", "working_proof_signature", "F working_proof_signature"),
]


def install_attribution(identity: bool) -> list[str]:
    r = repro()
    phases = list(r.PHASES) + EXTRA_PHASES
    r.PHASES[:] = phases
    missing = r.install_phases(PHASE_TABLE)
    if identity:
        install_identity()
    return missing


def _caller(depth: int = 3) -> str:
    frames = traceback.extract_stack(limit=depth + 4)[:-2]
    wanted = [f for f in frames if "beta_engine" in f.filename][-depth:]
    return " < ".join(f"{Path(f.filename).stem}:{f.name}:{f.lineno}" for f in reversed(wanted))


def install_identity():
    """Record, for each large repeated computation, what it actually read.

    A canonical fingerprint is a SHA-256 over canonical JSON, so equal outputs
    of the same kind prove equal canonical input bytes. Strict decoders record
    the SHA-256 of their exact input text. Encoders record the SHA-256 of
    output above 1 MB. Each row also records the object id and the call site.
    """
    import beta_engine.domain.tournaments.calendar_global_slots as slots
    import beta_engine.domain.run_revisions as revisions
    import beta_engine.infrastructure.db.calendar_sporting_checkpoint as checkpoint

    original_fp = slots._replay_fingerprint

    @functools.wraps(original_fp)
    def fp(value, *, sporting=False):
        t0 = time.thread_time()
        result = original_fp(value, sporting=sporting)
        dt = time.thread_time() - t0
        if dt > 0.05:
            IDENTITY.append({"kind": "fingerprint", "type": type(value).__name__, "sporting": sporting,
                             "object_id": id(value), "result": result[:16], "cpu_s": round(dt, 3),
                             "caller": _caller()})
        return result

    slots._replay_fingerprint = fp

    original_parse = checkpoint.parse_checkpoint_json

    @functools.wraps(original_parse)
    def parse(text, *args, **kwargs):
        t0 = time.thread_time()
        result = original_parse(text, *args, **kwargs)
        dt = time.thread_time() - t0
        if text is None:
            source = "decoded" if kwargs.get("_decoded") is not None else "proven" if kwargs.get("_proven") is not None else "none"
            IDENTITY.append({"kind": "strict_decode_checkpoint", "input": source, "result_id": id(result),
                             "cpu_s": round(dt, 3), "caller": _caller()})
        else:
            raw = text.encode() if isinstance(text, str) else bytes(text)
            IDENTITY.append({"kind": "strict_decode_checkpoint", "input_sha": hashlib.sha256(raw).hexdigest()[:16],
                             "input_bytes": len(raw), "proven": kwargs.get("_proven") is not None,
                             "result_id": id(result), "cpu_s": round(dt, 3), "caller": _caller()})
        return result

    checkpoint.parse_checkpoint_json = parse
    for module in list(sys.modules.values()):
        namespace = getattr(module, "__dict__", None)
        if isinstance(namespace, dict):
            for key, value in list(namespace.items()):
                if value is original_parse and module is not checkpoint:
                    namespace[key] = parse
                if value is original_fp and module is not slots:
                    namespace[key] = fp

    original_cj = revisions.canonical_json

    @functools.wraps(original_cj)
    def cj(value, *args, **kwargs):
        t0 = time.thread_time()
        result = original_cj(value, *args, **kwargs)
        dt = time.thread_time() - t0
        if len(result) > 1_000_000:
            IDENTITY.append({"kind": "canonical_json", "output_sha": hashlib.sha256(result.encode()).hexdigest()[:16],
                             "output_chars": len(result), "object_id": id(value), "cpu_s": round(dt, 3),
                             "caller": _caller()})
        return result

    revisions.canonical_json = cj

    import beta_engine.domain.run_packages as packages
    original_ch = packages.canonical_hash

    @functools.wraps(original_ch)
    def ch(value):
        t0 = time.thread_time()
        result = original_ch(value)
        dt = time.thread_time() - t0
        if dt > 0.2:
            IDENTITY.append({"kind": "canonical_hash", "result": result[:16], "object_id": id(value),
                             "top_keys": sorted(value)[:6] if isinstance(value, dict) else type(value).__name__,
                             "cpu_s": round(dt, 3), "caller": _caller()})
        return result

    packages.canonical_hash = ch
    for module in list(sys.modules.values()):
        namespace = getattr(module, "__dict__", None)
        if isinstance(namespace, dict) and module is not packages:
            for key, value in list(namespace.items()):
                if value is original_ch:
                    namespace[key] = ch
    for module in list(sys.modules.values()):
        namespace = getattr(module, "__dict__", None)
        if isinstance(namespace, dict) and module is not revisions:
            for key, value in list(namespace.items()):
                if value is original_cj:
                    namespace[key] = cj


# --------------------------------------------------------------------- flows


def env_record() -> dict:
    record = repro().environment_record(Path.cwd())
    record["argv"] = sys.argv
    return record


@contextlib.contextmanager
def label(name: str):
    CURRENT["label"] = name
    try:
        yield
    finally:
        CURRENT["label"] = None


def cmd_advance(args):
    from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour

    r = repro()
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    work = out / "work.sqlite"
    r.copy_input(args.golden, args.golden_sha, work)
    r.deterministic_ids("late-advance")
    install_commit_clock()
    missing = install_attribution(args.mode == "identity") if args.mode != "timing" else []
    install_transport()
    ns = r.harness_module()
    log = {"environment": env_record(), "input_sha256": args.golden_sha, "mode": args.mode,
           "phase_install_missing": missing, "checkpoints": {}, "operations": []}

    def checkpoint(name):
        t0 = time.perf_counter()
        info = r.backup(work, out / f"{name}.sqlite")
        info["history"] = r.history(out / f"{name}.sqlite")
        info["backup_wall_s"] = round(time.perf_counter() - t0, 3)
        log["checkpoints"][name] = info
        (out / "advance.json").write_text(json.dumps({**log, "requests": REQUESTS}, indent=2) + "\n")
        print("CHECKPOINT", name, info["sha256"], file=sys.stderr, flush=True)

    schedule = ns["make_schedule"](5, 60, profile="compatible")
    by_play, by_plan = {}, {}
    for event in schedule:
        by_play.setdefault((event.season, event.week), []).append(event)
        by_plan.setdefault((event.season, event.week - 2), []).append(event)
    with r.start(work) as server:
        repo = server.app.state.runtime.repository
        world = repo.get_initial_world(run_id="run", branch_id="branch")
        if world.lifecycle_policy.requires_turn_pro:
            initial = tuple(sorted(world.initial_turn_pro.professional_player_ids))
        else:
            initial = tuple(sorted(p.player_id for p in world.players))
        for week in range(16, args.through_week + 1):
            with label(f"W{week} first inspect"):
                view = inspect(server)
            assert (view["state"]["week"]["season_index"], view["state"]["week"]["week"]) == (0, week)
            for event in by_plan.get((0, week), []):
                t0 = time.perf_counter()
                with label(f"W{week} plan {event.edition_id}"):
                    ns["_plan_edition"](server, event)
                log["operations"].append({"op": "plan+save", "week": week, "edition": event.edition_id,
                                          "wall_s": round(time.perf_counter() - t0, 3)})
            events = tuple(by_play.get((0, week), []))
            if events:
                t0 = time.perf_counter()
                view = inspect(server)
                active = {p["player_id"] for p in view["players"]}
                eligible = [pid for pid in initial if pid in active]
                base = (0 * 127 + week * 19) % len(eligible)
                fields = {e.edition_id: [eligible[(base + e.entrant_offset + n) % len(eligible)] for n in range(e.size)]
                          for e in events}
                for index, event in enumerate(events):
                    eid = event.edition_id
                    with label(f"W{week} {eid} submit"):
                        execute(server, command(inspect(server), "submit", name=eid + ":submit",
                                                edition_id=eid, data={"player_ids": fields[eid]}))
                    for action in ("approve", "draw"):
                        with label(f"W{week} {eid} {action}"):
                            execute(server, command(inspect(server), action, name=eid + ":" + action, edition_id=eid))
                    if week == 16 and index == 0:
                        checkpoint("w16e1-pre-save")
                    with label(f"W{week} {eid} draw-save"):
                        save_tour(server)
                slot_count = 0
                while True:
                    with label(f"W{week} slot inspect"):
                        view = inspect(server)
                    slot = view["next_slot"]
                    if slot is None:
                        break
                    assert not slot["conflicts"] and slot["matches"], slot
                    slot_count += 1
                    with label(f"W{week} slot {slot_count}"):
                        execute(server, command(view, "next-slot", name=f"load-s1-w{week}-slot-{slot_count}"))
                    with label(f"W{week} slot {slot_count} save"):
                        save_tour(server)
                for event in events:
                    eid = event.edition_id
                    with label(f"W{week} {eid} confirm"):
                        execute(server, command(inspect(server), "confirm-result", name=eid + ":confirm", edition_id=eid))
                    with label(f"W{week} {eid} confirm-save"):
                        save_tour(server)
                    view = inspect(server)
                    assert next(row for row in view["state"]["editions"]
                                if row["edition"]["edition_id"] == eid)["result_confirmed"]
                log["operations"].append({"op": "play", "week": week, "editions": [e.edition_id for e in events],
                                          "slots": slot_count, "wall_s": round(time.perf_counter() - t0, 3)})
            if week == 17:
                checkpoint("w17-pre-transition")
            t0 = time.perf_counter()
            with label(f"W{week} transition"):
                execute(server, command(inspect(server), "transition", name=f"load-s1-week-{week}-transition"))
            with label(f"W{week} transition-save"):
                save_tour(server)
            log["operations"].append({"op": "transition+save", "week": week,
                                      "wall_s": round(time.perf_counter() - t0, 3)})
            if week == 17:
                checkpoint("after-W17")
            (out / "advance.json").write_text(json.dumps({**log, "requests": REQUESTS}, indent=2) + "\n")
    ns["verify_saved_v2_sqlite_history"](work, r.history(work)["saved_head_revision_id"])
    log["final_history"] = r.history(work)
    work.unlink()
    for suffix in ("-wal", "-shm"):
        Path(str(work) + suffix).unlink(missing_ok=True)
    (out / "advance.json").write_text(json.dumps({**log, "requests": REQUESTS}, indent=2) + "\n")


def save_with_retry(server, result: dict, key: str, retry: bool):
    from tests.api.test_calendar_tour_flow import inspect, tour_url
    from tests.api.test_saved_revision_history_api import _request

    with label(key + " inspect"):
        view = inspect(server)
    assert not view["saved"]
    body = {"expected_draft_version": view["draft_version"],
            "expected_calendar_tour_fingerprint": view["tour_fingerprint"]}
    with label(key):
        try:
            code, receipt = _request("POST", tour_url(server) + "/save", body)
        except TimeoutError:
            code, receipt = None, None
    if code is None:
        # Uncertain response: wait for the server's own outcome.
        deadline = time.perf_counter() + 1800
        commits = len(COMMITS)
        while time.perf_counter() < deadline and len(COMMITS) == commits:
            time.sleep(0.5)
    result[key] = {"http_status": code,
                   "revision_id": (receipt or {}).get("saved_revision", {}).get("revision_id") if code == 201 else None,
                   "detail": None if code in (201, None) else receipt}
    if retry:
        with label(key + " retry"):
            rcode, rbody = _request("POST", tour_url(server) + "/save", body)
        with label(key + " retry inspect"):
            after = inspect(server)
        result[key + " retry"] = {"http_status": rcode,
                                  "detail": rbody.get("detail") if isinstance(rbody, dict) else None,
                                  "saved": after["saved"], "saved_head_revision_id": after["saved_head_revision_id"]}


def cmd_measure(args):
    from tests.api.test_calendar_tour_flow import command, execute, inspect

    r = repro()
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    work = out / "work.sqlite"
    r.copy_input(args.input, args.sha, work)
    r.deterministic_ids("late-measure")
    install_commit_clock()
    result = {"case": args.case, "mode": args.mode, "input": str(args.input), "input_sha256": args.sha,
              "environment": env_record()}
    if args.mode in ("phases", "identity"):
        result["phase_install_missing"] = install_attribution(args.mode == "identity")
    install_transport()
    gc_stats = {"collections": 0, "s": 0.0}
    gc_start = {}

    def on_gc(phase, info):  # noqa: ARG001
        if phase == "start":
            gc_start["t"] = time.perf_counter()
        elif "t" in gc_start:
            gc_stats["collections"] += 1
            gc_stats["s"] += time.perf_counter() - gc_start.pop("t")

    gc.callbacks.append(on_gc)
    ns = r.harness_module() if args.case in ("plan", "w18") else None
    with r.start(work) as server:
        if args.case == "cold-inspect":
            with label("first cold inspect"):
                inspect(server)
            with label("second inspect"):
                inspect(server)
        elif args.case == "draw-save":
            save_with_retry(server, result, "draw-save", args.retry)
        elif args.case == "transition":
            with label("transition inspect"):
                view = inspect(server)
            with label("transition execute"):
                execute(server, command(view, "transition", name="load-s1-week-17-transition"))
            save_with_retry(server, result, "transition-save", args.retry)
        elif args.case == "plan":
            schedule = ns["make_schedule"](5, 60, profile="compatible")
            events = [e for e in schedule if (e.season, e.week - 2) == (0, 18)]
            event = events[0]
            with label("plan inspect"):
                view = inspect(server)
            week = view["state"]["week"]
            assert (week["season_index"], week["week"]) == (0, 18), week
            payload = {
                "schema_version": "calendar_tournament_edition.v2",
                "edition_id": event.edition_id,
                "name": (f"World Championship compatibility surrogate ({event.size}-entrant Main)"
                         if event.is_world_championship and event.size <= 8
                         else f"{event.tier.title()} Load Cup S{event.season + 1} W{event.week}"),
                "week": {**week, "week": event.week},
                "announcement_week": {**week, "week": event.week - 1},
                "start_slot": 1, "simulation_seed": 90100 + event.number,
                "main_entrant_count": event.size, "ranked": True,
                "validity_weeks": 52, "point_table": event.point_table,
            }
            with label("plan execute"):
                execute(server, command(view, "create-edition", name=event.edition_id + ":plan", data=payload))
            save_with_retry(server, result, "plan-save", args.retry)
        elif args.case == "w18":
            schedule = ns["make_schedule"](5, 60, profile="compatible")
            with label("w18 first cold inspect"):
                view = inspect(server)
            assert (view["state"]["week"]["season_index"], view["state"]["week"]["week"]) == (0, 18)
            for event in [e for e in schedule if (e.season, e.week - 2) == (0, 18)]:
                with label(f"w18 plan {event.edition_id}"):
                    ns["_plan_edition"](server, event)
            events = [e for e in schedule if (e.season, e.week) == (0, 18)]
            repo = server.app.state.runtime.repository
            world = repo.get_initial_world(run_id="run", branch_id="branch")
            initial = (tuple(sorted(world.initial_turn_pro.professional_player_ids))
                       if world.lifecycle_policy.requires_turn_pro else tuple(sorted(p.player_id for p in world.players)))
            active = {p["player_id"] for p in inspect(server)["players"]}
            eligible = [pid for pid in initial if pid in active]
            base = (0 * 127 + 18 * 19) % len(eligible)
            first = events[0]
            entrants = [eligible[(base + first.entrant_offset + n) % len(eligible)] for n in range(first.size)]
            eid = first.edition_id
            for action in ("submit", "approve", "draw"):
                with label(f"w18 {eid} {action}"):
                    execute(server, command(inspect(server), action, name=eid + ":" + action, edition_id=eid,
                                            data={"player_ids": entrants} if action == "submit" else None))
            save_with_retry(server, result, "w18-draw-save", args.retry)
        result["gc"] = gc_stats
    result["requests"] = REQUESTS
    result["process"] = {"cpu_s": round(time.process_time(), 3), "wall_s": round(time.perf_counter() - T0, 3)}
    result["history"] = r.history(work)
    if args.keep:
        result["post"] = r.backup(work, out / "post.sqlite")
    work.unlink()
    for suffix in ("-wal", "-shm"):
        Path(str(work) + suffix).unlink(missing_ok=True)
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    summary = [{k: v for k, v in q.items() if k not in ("phases", "identity")} for q in REQUESTS]
    print(json.dumps({"history": result["history"], "requests": summary}, indent=2))


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("advance")
    a.add_argument("--golden", type=Path, required=True)
    a.add_argument("--golden-sha", required=True)
    a.add_argument("--through-week", type=int, default=17)
    a.add_argument("--mode", choices=("timing", "phases", "identity"), default="timing")
    a.add_argument("--out", type=Path, required=True)
    m = sub.add_parser("measure")
    m.add_argument("--input", type=Path, required=True)
    m.add_argument("--sha", required=True)
    m.add_argument("--case", choices=("cold-inspect", "draw-save", "transition", "plan", "w18"), required=True)
    m.add_argument("--mode", choices=("timing", "phases", "identity"), default="timing")
    m.add_argument("--retry", action="store_true")
    m.add_argument("--keep", action="store_true")
    m.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    {"advance": cmd_advance, "measure": cmd_measure}[args.cmd](args)


if __name__ == "__main__":
    main()
