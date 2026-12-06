"""[EXPERIMENT · DO NOT MERGE] Save / Cold Inspect harness for PR #1991.

Two sub-commands, each in its own fresh interpreter:

``build``   Genuinely produces a native global-slot Run over real HTTP and real
            SQLite (production app, uvicorn, MatchEngine), every step followed by
            an explicit confirmed Tour Save. Persistence UUIDs come from a
            deterministic harness sequence, so two source trees given the same
            arguments produce the same logical history.
            ``--storage v1|saved_v2`` selects the opt-in storage of the NEW Run.
            Wall/CPU per Save are recorded.

``inspect`` Copies a read-only input (SQLite backup API, input SHA-256 checked
            before and after) to a fresh directory, starts the production app in
            THIS new process and measures the first (cold) and a repeated (warm)
            ``GET .../calendar-tour`` plus the complete Saved history
            ``GET .../saved-revisions``. Reports wall, process CPU, peak RSS,
            response SHA-256 (exact bytes, nothing normalized) and, with
            ``--count``, how many logical payload characters were materialized,
            decoded and hashed.

Set ``EXPERIMENT_CHECKOUT`` to run the same harness against another checkout
(e.g. the pinned base A in a git worktree). Diagnostic only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

CHECKOUT = Path(os.environ.get("EXPERIMENT_CHECKOUT") or Path(__file__).resolve().parents[1]).resolve()
sys.path.insert(0, str(CHECKOUT / "src"))
sys.path.insert(0, str(CHECKOUT))
sys.path.insert(0, str(Path(__file__).resolve().parent))


def _status_kib():
    values = {}
    with open("/proc/self/status") as handle:
        for line in handle:
            if line.startswith(("VmRSS:", "VmHWM:")):
                key, value = line.split(":", 1)
                values[key] = int(value.split()[0])
    return values


def _reset_peak():
    try:
        with open("/proc/self/clear_refs", "w") as handle:
            handle.write("5")
    except OSError:
        pass


def _deterministic_ids(scope="experiment-1991"):
    import itertools
    import uuid

    import beta_engine.api.deps as deps

    counter = itertools.count()
    deps.uuid4 = lambda: uuid.uuid5(uuid.NAMESPACE_URL, f"{scope}:{next(counter)}")


def _flags():
    return {k: v for k, v in sorted(os.environ.items()) if k.startswith("BETA_ENGINE_")}


def _experiment_counters():
    out = {}
    module = sys.modules.get("beta_engine.infrastructure.db.immutable_history")
    if module is not None and hasattr(module, "COUNTERS"):
        out["incremental_counters"] = dict(module.COUNTERS)
    module = sys.modules.get("beta_engine.infrastructure.db.history_intern")
    if module is not None and hasattr(module, "stats"):
        out["intern_counters"] = module.stats()
    return out


def _source_identity():
    def git(*a):
        return subprocess.run(["git", "-C", str(CHECKOUT), *a], capture_output=True, text=True).stdout.strip()
    return {"checkout": str(CHECKOUT), "head": git("rev-parse", "HEAD"), "src_tree": git("rev-parse", "HEAD:src"),
            "src_dirty": bool(git("status", "--porcelain", "--", "src"))}


def build(args):
    if args.output.exists():
        raise SystemExit("output exists; never overwritten")
    os.environ["BETA_ENGINE_NEW_RUN_SAVED_STORAGE"] = args.storage
    _deterministic_ids()
    from tests.api.test_calendar_global_slots import ready
    from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour
    from tests.api.test_saved_revision_history_api import ApiServer

    saves = []
    original_save = save_tour

    def timed_save(server):
        wall, cpu = time.perf_counter(), time.process_time()
        _reset_peak()
        result = original_save(server)
        saves.append({"wall": round(time.perf_counter() - wall, 4), "cpu": round(time.process_time() - cpu, 4),
                      "rss_peak_kib": _status_kib().get("VmHWM")})
        return result

    import tests.api.test_calendar_global_slots as slots_module
    slots_module.save_tour = timed_save
    started = time.perf_counter()
    with ApiServer(database_url=f"sqlite:///{args.output}") as server:
        ready(server, 52, population=args.population)
        steps = 0
        for week in range(args.weeks):
            for number in range(1, 40):
                view = inspect(server)
                if view["next_slot"] is None:
                    break
                execute(server, command(view, "next-slot", name=f"slot-{week}-{number}"))
                timed_save(server)
                steps += 1
            if week == 0:
                for edition_id in ("parallel-a", "parallel-b"):
                    execute(server, command(inspect(server), "confirm-result",
                                            name=f"{edition_id}:confirm", edition_id=edition_id))
                    timed_save(server)
            if week + 1 < args.weeks:
                view = inspect(server)
                target = view["state"]["week"]["week"] + 1
                execute(server, command(view, "transition", name=f"week-{target}-{week}"))
                timed_save(server)
        # Growth cycles: two new parallel editions every two weeks, with the
        # same production command sequence as ``ready`` (create, announce,
        # submit, approve, draw, every slot, confirm), each step saved.
        players = [p["player_id"] for p in inspect(server)["players"]]
        for cycle in range(args.cycles):
            view = inspect(server)
            week = view["state"]["week"]
            editions = [f"cycle-{cycle}-{side}" for side in ("a", "b")]
            for eid in editions:
                execute(server, command(inspect(server), "create-edition", name=eid + ":create", data={
                    "schema_version": "calendar_tournament_edition.v2", "simulation_seed": 891 + cycle,
                    "edition_id": eid, "name": eid, "week": {**week, "week": week["week"] + 2},
                    "announcement_week": {**week, "week": week["week"] + 1}, "start_slot": 1,
                    "main_entrant_count": 4, "ranked": True, "validity_weeks": 52,
                    "point_table": {"champion": 100, "finalist": 60, "semifinal": 30}}))
                timed_save(server)
            for offset in (1, 2):
                execute(server, command(inspect(server), "transition",
                                        name=f"cycle-{cycle}-week-{week['week'] + offset}"))
                timed_save(server)
            for i, eid in enumerate(editions):
                chosen = players[(cycle * 8 + i * 4) % len(players):][:4]
                if len(chosen) < 4:
                    chosen = players[i * 4:i * 4 + 4]
                execute(server, command(inspect(server), "submit", name=eid + ":submit", edition_id=eid,
                                        data={"player_ids": chosen}))
                for action in ("approve", "draw"):
                    execute(server, command(inspect(server), action, name=eid + ":" + action, edition_id=eid))
                timed_save(server)
            for number in range(1, 40):
                view = inspect(server)
                if view["next_slot"] is None:
                    break
                execute(server, command(view, "next-slot", name=f"cycle-{cycle}-slot-{number}"))
                timed_save(server)
            for eid in editions:
                execute(server, command(inspect(server), "confirm-result", name=f"{eid}:confirm", edition_id=eid))
                timed_save(server)
    digest = hashlib.sha256(args.output.read_bytes()).hexdigest()
    with sqlite3.connect(args.output) as c:
        revisions = c.execute("SELECT count(*), sum(length(payload_json)) FROM branch_saved_revisions").fetchone()
        nodes = (c.execute("SELECT count(*), sum(length(body)) FROM saved_revision_nodes").fetchone()
                 if c.execute("SELECT 1 FROM sqlite_master WHERE name='saved_revision_nodes'").fetchone() else None)
    report = {"command": "build", "storage": args.storage, "population": args.population, "weeks": args.weeks, "cycles": args.cycles,
              "wall_seconds": round(time.perf_counter() - started, 3), "process_cpu_seconds": round(time.process_time(), 3),
              "sha256": digest, "bytes": args.output.stat().st_size, "revisions": revisions[0],
              "stored_payload_chars": revisions[1], "nodes": nodes, "saves": saves,
              "save_wall_total": round(sum(s["wall"] for s in saves), 3),
              "save_cpu_total": round(sum(s["cpu"] for s in saves), 3),
              "source": _source_identity(), "python": sys.version.split()[0], "flags": _flags(),
              "rss_peak_kib": _status_kib().get("VmHWM"), **_experiment_counters()}
    Path(str(args.output) + ".json").write_text(json.dumps(report, indent=1))
    print(json.dumps({k: v for k, v in report.items() if k != "saves"}, indent=1))


class Counters:
    def __init__(self):
        self.values = {}

    def add(self, key, chars):
        calls, total = self.values.get(key, (0, 0))
        self.values[key] = (calls + 1, total + chars)


def _install_counters(counters):
    from beta_engine.infrastructure.db import saved_v2_store as store
    from beta_engine.infrastructure.db import canonical_text

    original_materialize = store.materialize

    def materialize(*a, **kw):
        text = original_materialize(*a, **kw)
        counters.add("v2.materialize(full text)", len(text))
        return text
    store.materialize = materialize

    original_prove = canonical_text.PROOFS.prove

    def prove(text, *a, **kw):
        result = original_prove(text, *a, **kw)
        counters.add("canonical PROOFS.prove(text)", len(text) if type(text) is str else 0)
        return result
    canonical_text.PROOFS.prove = prove

    import beta_engine.infrastructure.db.repositories as repositories
    original_from_json = repositories._from_json

    def from_json(text, *a, **kw):
        counters.add("repositories._from_json", len(text) if type(text) is str else 0)
        return original_from_json(text, *a, **kw)
    repositories._from_json = from_json
    for name in ("immutable_history", ):
        module = sys.modules.get(f"beta_engine.infrastructure.db.{name}")
        if module is not None and hasattr(module, "COUNTERS"):
            module.COUNTERS.clear()


def inspect_cmd(args):
    from urllib import request

    with sqlite3.connect(args.input.resolve().as_uri() + "?mode=ro", uri=True):
        pass
    before = hashlib.sha256(args.input.read_bytes()).hexdigest()
    args.root.mkdir(parents=True, exist_ok=False)
    database = args.root / "copy.sqlite"
    with sqlite3.connect(args.input.resolve().as_uri() + "?mode=ro", uri=True) as source, \
            sqlite3.connect(database) as target:
        source.backup(target)
    if args.storage_override:
        os.environ["BETA_ENGINE_NEW_RUN_SAVED_STORAGE"] = args.storage_override
    counters = Counters()
    profile = None
    process_start = time.perf_counter()
    from tests.api.test_saved_revision_history_api import ApiServer
    if args.count:
        _install_counters(counters)
    import beta_engine.infrastructure.db.saved_v2_store as store  # noqa: F401
    phases = []
    base = "/admin/runs/run/branches/branch"
    urls = [("calendar-tour:cold", base + "/calendar-tour"), ("calendar-tour:warm", base + "/calendar-tour"),
            ("saved-revisions", "/run-containers/run/branches/branch/saved-revisions")]
    if args.profile:
        import cProfile
        profile = cProfile.Profile()
    with ApiServer(database_url=f"sqlite:///{database}") as server:
        ready_seconds = time.perf_counter() - process_start
        for label, path in urls:
            _reset_peak()
            if profile is not None and label == "calendar-tour:cold":
                profile.enable()
            wall, cpu = time.perf_counter(), time.process_time()
            try:
                with request.urlopen(server.base_url + path, timeout=args.timeout) as response:
                    status, raw = response.status, response.read()
            except Exception as exc:  # report, do not hide
                status = getattr(exc, "code", "error")
                raw = exc.read() if hasattr(exc, "read") else repr(exc).encode()
            seconds, cpu_seconds = time.perf_counter() - wall, time.process_time() - cpu
            if profile is not None and label == "calendar-tour:cold":
                profile.disable()
            phases.append({"phase": label, "status": status, "wall_seconds": round(seconds, 4),
                           "process_cpu_seconds": round(cpu_seconds, 4),
                           "rss_peak_kib": _status_kib().get("VmHWM"), "response_bytes": len(raw),
                           "response_sha256": hashlib.sha256(raw).hexdigest()})
            if args.keep_responses:
                (args.root / f"{label.replace(':', '-')}.json").write_bytes(raw)
    after = hashlib.sha256(args.input.read_bytes()).hexdigest()
    report = {"command": "inspect", "input": str(args.input), "input_sha256_before": before,
              "input_sha256_after": after, "server_ready_seconds": round(ready_seconds, 3),
              "process_wall_seconds": round(time.perf_counter() - process_start, 3),
              "process_cpu_seconds": round(time.process_time(), 3),
              "process_rss_peak_kib": _status_kib().get("VmHWM"), "phases": phases,
              "counters": {k: {"calls": c, "chars": n} for k, (c, n) in sorted(counters.values.items())},
              "source": _source_identity(), "python": sys.version.split()[0], "platform": platform.platform(),
              "label": args.label, "flags": _flags()}
    report.update(_experiment_counters())
    if profile is not None:
        import pstats
        profile.dump_stats(str(args.root / "cold.prof"))
        with open(args.root / "cold.txt", "w") as handle:
            pstats.Stats(profile, stream=handle).sort_stats("cumulative").print_stats(80)
            pstats.Stats(profile, stream=handle).sort_stats("tottime").print_stats(50)
    (args.root / "report.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))


def save_cmd(args):
    """Fresh process: Week Transition on a copy, then ONE profiled explicit Save and
    the first Inspect after it (the Save boundary of a growing Run)."""
    args.root.mkdir(parents=True, exist_ok=False)
    database = args.root / "copy.sqlite"
    before = hashlib.sha256(args.input.read_bytes()).hexdigest()
    with sqlite3.connect(args.input.resolve().as_uri() + "?mode=ro", uri=True) as source, \
            sqlite3.connect(database) as target:
        source.backup(target)
    _deterministic_ids("experiment-1991-save-probe")
    # The API test helpers use a fixed 120 s transport timeout; a 1 040-player
    # cold Inspect takes longer. Raise only the client-side wait of this probe.
    from urllib import request as _urllib_request
    _urlopen = _urllib_request.urlopen

    def _patient_urlopen(*a, timeout=None, **k):
        return _urlopen(*a, timeout=max(timeout or 0, args.timeout), **k)
    _urllib_request.urlopen = _patient_urlopen
    from tests.api.test_calendar_tour_flow import command, execute, inspect
    from tests.api.test_saved_revision_history_api import ApiServer, _request
    from tests.api.test_calendar_tour_flow import tour_url
    phases = []

    def phase(label, fn, profile=None):
        _reset_peak()
        if profile is not None:
            profile.enable()
        wall, cpu = time.perf_counter(), time.process_time()
        value = fn()
        if profile is not None:
            profile.disable()
        phases.append({"phase": label, "wall_seconds": round(time.perf_counter() - wall, 4),
                       "process_cpu_seconds": round(time.process_time() - cpu, 4),
                       "rss_peak_kib": _status_kib().get("VmHWM")})
        return value
    profile = None
    if args.profile:
        import cProfile
        profile = cProfile.Profile()
    with ApiServer(database_url=f"sqlite:///{database}") as server:
        view = phase("inspect:cold", lambda: inspect(server))
        tprof = None
        if os.environ.get("EXPERIMENT_PROFILE_TRANSITION"):
            import cProfile
            tprof = cProfile.Profile()
        step = "transition"
        if args.step == "auto" and view.get("next_slot") is not None:
            step = "next-slot"  # the next command a user would run on this Run
        phase(f"{step}:preview+execute", lambda: execute(server, command(view, step, name="save-probe")), tprof)
        if tprof is not None:
            import pstats
            tprof.dump_stats(str(args.root / "transition.prof"))
            with open(args.root / "transition.txt", "w") as handle:
                pstats.Stats(tprof, stream=handle).sort_stats("tottime").print_stats(25)
        view = phase("inspect:draft", lambda: inspect(server))

        def save():
            code, result = _request("POST", tour_url(server) + "/save", {
                "expected_draft_version": view["draft_version"],
                "expected_calendar_tour_fingerprint": view["tour_fingerprint"]})
            assert code == 201, result
            return result
        receipt = phase("save", save, profile)
        after = phase("inspect:after-save", lambda: inspect(server))
        assert after["saved"]
    if profile is not None:
        import pstats
        with open(args.root / "save.txt", "w") as handle:
            pstats.Stats(profile, stream=handle).sort_stats("cumulative").print_stats(70)
            pstats.Stats(profile, stream=handle).sort_stats("tottime").print_stats(40)
    report = {"command": "save", "input": str(args.input), "input_sha256_before": before,
              "input_sha256_after": hashlib.sha256(args.input.read_bytes()).hexdigest(),
              "phases": phases, "saved_revision": receipt["saved_revision"].get("revision_id"),
              "content_hash": receipt["saved_revision"].get("content_hash"),
              "head_after_tour_fingerprint": after["tour_fingerprint"],
              "process_rss_peak_kib": _status_kib().get("VmHWM"), "source": _source_identity(), "label": args.label,
              "flags": _flags(), "process_cpu_seconds": round(time.process_time(), 3),
              **_experiment_counters()}
    (args.root / "report.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--output", type=Path, required=True)
    b.add_argument("--storage", default="saved_v2")
    b.add_argument("--population", type=int, default=32)
    b.add_argument("--weeks", type=int, default=3)
    b.add_argument("--cycles", type=int, default=0)
    i = sub.add_parser("inspect")
    i.add_argument("--input", type=Path, required=True)
    i.add_argument("--root", type=Path, required=True)
    i.add_argument("--count", action="store_true")
    i.add_argument("--profile", action="store_true")
    i.add_argument("--keep-responses", action="store_true")
    i.add_argument("--timeout", type=float, default=3600)
    i.add_argument("--storage-override", default="")
    i.add_argument("--label", default="")
    v = sub.add_parser("save")
    v.add_argument("--input", type=Path, required=True)
    v.add_argument("--root", type=Path, required=True)
    v.add_argument("--profile", action="store_true")
    v.add_argument("--label", default="")
    v.add_argument("--timeout", type=float, default=3600, help="client-side HTTP wait (s)")
    v.add_argument("--step", choices=("transition", "auto"), default="transition",
                   help="auto: execute next-slot when one is available, else transition")
    args = parser.parse_args()
    {"build": build, "inspect": inspect_cmd, "save": save_cmd}[args.command](args)


if __name__ == "__main__":
    main()
