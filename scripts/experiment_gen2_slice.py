#!/usr/bin/env python
"""EXPERIMENT — DO NOT MERGE. Gen II-L vertical slice and equivalence check.

Subcommands (each run in its own process; the input database is opened
read-only and only temporary copies are written):

  reference SRC ROOT [--steps N]
      Real production engine over HTTP on a COPY of SRC: cold Inspect, N x
      (next-slot preview+execute, draft Inspect, explicit Save, Inspect),
      Restore of the original HEAD, Inspect, one more next-slot + Save.
      Writes ROOT/reference.json (requests, results, views, Save receipts).

  import SRC STORE
      One-time migration of SRC into a new Gen II-L store (byte-checked).

  phase STORE ROOT NAME
      One prototype process: cold open (integrity + sporting fold), then the
      operations of phase NAME, comparing every result with reference.json.

  slice SRC ROOT [--steps N]
      reference + import + phases A, B, C in separate processes + summary.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO))

# Fields of the Tour inspection that are physical bookkeeping, not logical state.
PHYSICAL_VIEW_KEYS = {"draft_version"}


def _status_kib():
    out = {}
    with open("/proc/self/status") as handle:
        for line in handle:
            if line.startswith(("VmHWM", "VmRSS")):
                out[line.split(":")[0]] = int(line.split()[1])
    return out


def _sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _copy(src, dst):
    with sqlite3.connect(f"file:{src}?mode=ro", uri=True) as source, sqlite3.connect(dst) as target:
        source.backup(target)


def _deterministic_ids(scope):
    import itertools
    import uuid

    import beta_engine.api.deps as deps

    counter = itertools.count()
    deps.uuid4 = lambda: uuid.uuid5(uuid.NAMESPACE_URL, f"{scope}:{next(counter)}")


_COUNTERS = None  # set by prototype phases: the store's Counters object


def _timed(log, label, fn):
    before = _COUNTERS.as_dict() if _COUNTERS is not None else None
    wall = time.perf_counter()
    value = fn()
    row = {"op": label, "wall_seconds": round(time.perf_counter() - wall, 4), **_status_kib()}
    if before is not None:
        after = _COUNTERS.as_dict()
        row["io"] = {k: after[k] - before[k] for k in after if after[k] != before[k]}
    log.append(row)
    return value


# ----------------------------------------------------------------- reference

def _api_client(database, scope):
    _deterministic_ids(scope)
    from urllib import request as urllib_request

    original = urllib_request.urlopen
    urllib_request.urlopen = lambda *a, timeout=None, **k: original(*a, timeout=max(timeout or 0, 3600), **k)
    from tests.api.test_calendar_tour_flow import command, execute, inspect, tour_url
    from tests.api.test_saved_revision_history_api import ApiServer, _request

    class Api:
        def __init__(self, server):
            self.server = server

        def inspect(self):
            return inspect(self.server)

        def execute(self, view, name):
            return execute(self.server, command(view, "next-slot", name=name))

        def save(self, draft):
            code, receipt = _request("POST", tour_url(self.server) + "/save", {
                "expected_draft_version": draft["draft_version"],
                "expected_calendar_tour_fingerprint": draft["tour_fingerprint"]})
            assert code == 201, receipt
            return receipt

        def restore(self, target, view):
            code, restored = _request("POST", self.server.base_url
                                      + f"/run-containers/run/branches/branch/saved-revisions/{target}/restore", {
                "expected_head_saved_revision_id": view["saved_head_revision_id"],
                "expected_draft_version": view["draft_version"],
                "expected_current_viewer_branch_id": "branch", "explicit_confirmation": True})
            assert code == 201, restored
            return restored
    return ApiServer(database_url=f"sqlite:///{database}"), Api


class _IsolatedApi:
    """Every HTTP operation in its OWN fresh process (bounded RSS per operation)."""

    def __init__(self, database, root):
        self.database, self.root, self.calls, self.peaks = database, Path(root), 0, []

    def _call(self, op, *payload):
        self.calls += 1
        arg = self.root / f"ref-op-{self.calls:03d}.json"
        arg.write_text(json.dumps(payload))
        out = subprocess.run([sys.executable, str(Path(__file__).resolve()), "ref-op", str(self.database), op,
                              str(arg)], check=True, capture_output=True, text=True).stdout
        value = json.loads(out.strip().splitlines()[-1])
        self.peaks.append({"op": op, "VmHWM": value["VmHWM"], "child_wall_seconds": value["wall_seconds"]})
        return value["value"]

    def inspect(self):
        return self._call("inspect")

    def execute(self, view, name):
        return tuple(self._call("execute", view, name))

    def save(self, draft):
        return self._call("save", draft)

    def restore(self, target, view):
        return self._call("restore", target, view)


def ref_op(args):
    payload = json.loads(Path(args.arg).read_text())
    server, Api = _api_client(args.database, f"experiment-gen2-slice:{Path(args.arg).name}")
    with server:
        api = Api(server)
        started = time.perf_counter()
        value = getattr(api, args.op)(*payload)
        wall = round(time.perf_counter() - started, 4)
    print(json.dumps({"value": value, "wall_seconds": wall, "VmHWM": _status_kib()["VmHWM"]}))


class _SkipRestore(Exception):
    pass


def reference(args):
    root = Path(args.root)
    root.mkdir(parents=True, exist_ok=True)
    database = root / "reference.sqlite"
    before = _sha_file(args.src)
    _copy(args.src, database)
    timings, ops = [], []
    if args.isolated:
        api, server = _IsolatedApi(database, root), None
    else:
        server, Api = _api_client(database, "experiment-gen2-slice")
        server.__enter__()
        api = Api(server)
    try:
        view = _timed(timings, "inspect:cold", api.inspect)
        ops.append({"op": "inspect", "view": view})
        origin_head = view["saved_head_revision_id"]

        def step(name):
            nonlocal view
            if view.get("next_slot") is None:
                raise SystemExit("reference: no next slot available on this fixture")
            result, request = _timed(timings, f"execute:{name}", lambda: api.execute(view, name))
            draft = _timed(timings, f"inspect:draft:{name}", api.inspect)
            receipt = _timed(timings, f"save:{name}", lambda: api.save(draft))
            view = _timed(timings, f"inspect:saved:{name}", api.inspect)
            ops.append({"op": "step", "name": name, "request": request, "result": result, "draft_view": draft,
                        "receipt": receipt["saved_revision"], "saved_view": view})

        for i in range(1, args.steps + 1):
            step(f"g2-step-{i}")
        if args.no_restore:
            raise _SkipRestore
        restored = _timed(timings, "restore", lambda: api.restore(origin_head, view))
        view = _timed(timings, "inspect:restored", api.inspect)
        ops.append({"op": "restore", "target": origin_head, "response": restored, "view": view})
        step("g2-after-restore")
    except _SkipRestore:
        pass
    finally:
        if server is not None:
            server.__exit__(None, None, None)
    conn = sqlite3.connect(database)
    revisions = {r[0]: {"content_hash": r[1], "sequence": r[2], "parent": r[3], "kind": r[4],
                        "change_summary": json.loads(r[5])}
                 for r in conn.execute("SELECT revision_id, content_hash, sequence, parent_revision_id, kind, "
                                       "change_summary_json FROM branch_saved_revisions WHERE run_id='run'")}
    conn.close()
    peak = (max(p["VmHWM"] for p in api.peaks) if args.isolated else _status_kib().get("VmHWM"))
    report = {"source": str(args.src), "source_sha256_before": before, "source_sha256_after": _sha_file(args.src),
              "isolated_processes": bool(args.isolated), "ops": ops, "timings": timings, "revisions": revisions,
              "VmHWM_kib": peak, "per_process_peaks": getattr(api, "peaks", None)}
    (root / "reference.json").write_text(json.dumps(report))
    print(json.dumps({"timings": timings, "revisions": len(revisions), "VmHWM_kib": peak}, indent=1))


def advance(args):
    """Build a fixture with the REAL engine: copy SRC, then Week Transition +
    Save (and optionally next-slot + Save) until ``--slots`` next-slot steps
    have been played and a next slot is open. Writes DST (a new file)."""
    dst = Path(args.dst)
    if dst.exists():
        raise SystemExit("dst exists")
    _copy(args.src, dst)
    _deterministic_ids(f"experiment-gen2-advance-{dst.name}")
    from urllib import request as urllib_request

    original = urllib_request.urlopen
    urllib_request.urlopen = lambda *a, timeout=None, **k: original(*a, timeout=max(timeout or 0, 3600), **k)
    from tests.api.test_calendar_tour_flow import command, execute, inspect, tour_url
    from tests.api.test_saved_revision_history_api import ApiServer, _request

    log, played = [], 0
    with ApiServer(database_url=f"sqlite:///{dst}") as server:
        view = inspect(server)
        if args.restore_seq:
            with sqlite3.connect(dst) as conn:
                target = conn.execute("SELECT revision_id FROM branch_saved_revisions WHERE run_id='run' AND "
                                      "branch_id='branch' AND sequence=?", (args.restore_seq,)).fetchone()[0]
            code, restored = _request("POST", server.base_url + f"/run-containers/run/branches/branch/saved-revisions/{target}/restore", {
                "expected_head_saved_revision_id": view["saved_head_revision_id"],
                "expected_draft_version": view["draft_version"],
                "expected_current_viewer_branch_id": "branch", "explicit_confirmation": True})
            assert code == 201, restored
            view = inspect(server)
            log.append({"action": f"restore:{args.restore_seq}", "next_slot": view.get("next_slot") is not None})
            print(json.dumps(log[-1]), flush=True)
        while True:
            if view.get("next_slot") is not None and played >= args.slots:
                break
            action = "next-slot" if view.get("next_slot") is not None else "transition"
            if action == "transition" and view.get("transition_blockers"):
                action = "season-transition" if not view.get("season_transition_blockers") else None
            if action is None:
                raise SystemExit(f"blocked: {view.get('transition_blockers')}")
            started = time.perf_counter()
            execute(server, command(view, action, name=f"g2-advance-{len(log)}"))
            draft = inspect(server)
            code, receipt = _request("POST", tour_url(server) + "/save", {
                "expected_draft_version": draft["draft_version"],
                "expected_calendar_tour_fingerprint": draft["tour_fingerprint"]})
            assert code == 201, receipt
            played += action == "next-slot"
            log.append({"action": action, "seconds": round(time.perf_counter() - started, 2)})
            print(json.dumps(log[-1]), flush=True)
            view = inspect(server)
    print(json.dumps({"dst": str(dst), "steps": log}))


def grow(args):
    """N-scaling fixture with the REAL engine: ``cycles`` x (next-slot + Save,
    Restore of the origin HEAD). Each cycle adds 2 Saved Revisions; the
    sporting history length H stays bounded; HEAD keeps an open slot."""
    dst = Path(args.dst)
    if dst.exists():
        raise SystemExit("dst exists")
    _copy(args.src, dst)
    _deterministic_ids(f"experiment-gen2-grow-{dst.name}")
    from urllib import request as urllib_request

    original = urllib_request.urlopen
    urllib_request.urlopen = lambda *a, timeout=None, **k: original(*a, timeout=max(timeout or 0, 3600), **k)
    from tests.api.test_calendar_tour_flow import command, execute, inspect, tour_url
    from tests.api.test_saved_revision_history_api import ApiServer, _request

    with ApiServer(database_url=f"sqlite:///{dst}") as server:
        view = inspect(server)
        origin = view["saved_head_revision_id"]
        for cycle in range(args.cycles):
            started = time.perf_counter()
            execute(server, command(view, "next-slot", name=f"g2-grow-{cycle}"))
            draft = inspect(server)
            code, receipt = _request("POST", tour_url(server) + "/save", {
                "expected_draft_version": draft["draft_version"],
                "expected_calendar_tour_fingerprint": draft["tour_fingerprint"]})
            assert code == 201, receipt
            view = inspect(server)
            code, restored = _request("POST", server.base_url + f"/run-containers/run/branches/branch/saved-revisions/{origin}/restore", {
                "expected_head_saved_revision_id": view["saved_head_revision_id"],
                "expected_draft_version": view["draft_version"],
                "expected_current_viewer_branch_id": "branch", "explicit_confirmation": True})
            assert code == 201, restored
            view = inspect(server)
            print(json.dumps({"cycle": cycle, "seconds": round(time.perf_counter() - started, 2)}), flush=True)
    with sqlite3.connect(dst) as conn:
        print(json.dumps({"dst": str(dst), "revisions": conn.execute(
            "SELECT count(*) FROM branch_saved_revisions").fetchone()[0]}))


# ----------------------------------------------------------------- prototype

def import_cmd(args):
    from beta_engine.experiment_gen2.ledger import G2Store
    from beta_engine.experiment_gen2.migrate import import_run

    if Path(args.store).exists():
        raise SystemExit("store exists")
    before = _sha_file(args.src)
    store = G2Store(args.store, create=True)
    stats = import_run(args.src, store, check_production_hash=not args.fast)
    stats["production_hash_function_checked"] = not args.fast
    store.close()
    stats.update(source_unchanged=_sha_file(args.src) == before, store_bytes=Path(args.store).stat().st_size,
                 VmHWM_kib=_status_kib().get("VmHWM"))
    print(json.dumps(stats))
    return stats


def _view_diff(reference_view, proto_view):
    keys = sorted(set(reference_view) | set(proto_view))
    return [k for k in keys if k not in PHYSICAL_VIEW_KEYS and reference_view.get(k) != proto_view.get(k)]


def phase(args):
    from beta_engine.experiment_gen2.ledger import G2Store
    from beta_engine.experiment_gen2.runtime import G2Runtime

    ref = json.loads((Path(args.root) / "reference.json").read_text())
    steps = [op for op in ref["ops"] if op["op"] == "step"]
    restore_op = next((op for op in ref["ops"] if op["op"] == "restore"), None)
    checks, timings = [], []

    def check(label, ok, detail=None):
        checks.append({"check": label, "ok": bool(ok), **({"detail": detail} if detail else {})})

    def json_round(value):
        return json.loads(json.dumps(value))

    store = G2Store(args.store)
    global _COUNTERS
    _COUNTERS = store.counters
    rt = _timed(timings, "open:cold", lambda: G2Runtime.open(store, "run", "branch", semantic=not args.no_semantic))
    open_counters = store.counters.as_dict()
    check("recovery_draft", rt.recovery is None, rt.recovery)

    def compare_view(label, reference_view):
        proto = json_round(_timed(timings, f"inspect:{label}", rt.inspection))
        diff = _view_diff(reference_view, proto)
        check(f"view:{label}", not diff, {"differing_keys": diff} if diff else None)

    def do_step(op):
        result = json_round(_timed(timings, f"execute:{op['name']}", lambda: rt.execute(op["request"])))
        check(f"result:{op['name']}", result == op["result"])
        compare_view(f"draft:{op['name']}", op["draft_view"])
        receipt = op["receipt"]
        saved = _timed(timings, f"save:{op['name']}", lambda: rt.save(receipt["revision_id"]))
        check(f"envelope:{op['name']}", (saved["sequence"], saved["change_summary"]) ==
              (receipt["sequence"], receipt["change_summary"]))
        compat = _timed(timings, f"audit-compat:{op['name']}", rt.compat_content_hash)
        check(f"content_hash:{op['name']}", compat == receipt["content_hash"],
              {"prototype": compat, "reference": receipt["content_hash"]})
        compare_view(f"saved:{op['name']}", op["saved_view"])

    if args.name == "A":
        compare_view("cold", ref["ops"][0]["view"])
        do_step(steps[0])
    elif args.name == "B":
        compare_view("after-restart", steps[0]["saved_view"])
        for op in steps[1:-1] if restore_op is not None else steps[1:]:
            do_step(op)
    if args.name == "B" and restore_op is not None:
        restore = restore_op["response"]
        restored_id = restore.get("restore_saved_revision_id") or restore.get("saved_revision", {}).get("revision_id")
        result = _timed(timings, "restore", lambda: rt.restore(
            restore_op["target"], restored_id, previous_viewer_branch_id="branch", restored_viewer_branch_id="branch",
            semantic=not args.no_semantic))
        compat = rt.compat_content_hash()
        expected = ref["revisions"][restored_id]["content_hash"]
        check("content_hash:restore", compat == expected, {"prototype": compat, "reference": expected})
        check("envelope:restore", result["sequence"] == ref["revisions"][restored_id]["sequence"])
        compare_view("restored", restore_op["view"])
        do_step(steps[-1])
    elif args.name == "C":
        compare_view("final-after-restart", steps[-1]["saved_view"])
        # Logical Saved history: every lineage revision's ORIGINAL content hash.
        from beta_engine.experiment_gen2.ledger import compat_content_hash

        mismatched = []
        for rid, _, header in rt.lineage.headers:
            cp = header.get("checkpoint")
            events = (store.verify_chain("run", cp["ledger"]["link"], cp["ledger"]["length"], {}, collect=True)
                      if cp else [])
            if compat_content_hash(header, rt.lineage.blobs, events) != ref["revisions"][rid]["content_hash"]:
                mismatched.append(rid)
        check("history:all_content_hashes", not mismatched and len(rt.lineage.headers) == len(ref["revisions"]),
              {"mismatched": mismatched, "prototype": len(rt.lineage.headers), "reference": len(ref["revisions"])})
    rt.close()
    store.close()
    report = {"phase": args.name, "checks": checks, "timings": timings, "open_counters": open_counters,
              "counters": store.counters.as_dict(), "VmHWM_kib": _status_kib().get("VmHWM")}
    Path(args.root, f"phase-{args.name}.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))
    if not all(c["ok"] for c in checks):
        raise SystemExit(f"phase {args.name}: equivalence check failed")


def bench_open(args):
    """Fresh process: one cold open of STORE, integrity only or + sporting fold."""
    from beta_engine.experiment_gen2.ledger import G2Store
    from beta_engine.experiment_gen2.runtime import G2Runtime

    import beta_engine.application.calendar_tour_service  # noqa: F401 - import cost excluded
    store = G2Store(args.store)
    started = time.perf_counter()
    rt = G2Runtime.open(store, "run", "branch", semantic=args.semantic)
    opened = time.perf_counter() - started
    started = time.perf_counter()
    rt.inspection(with_save_projection=False)
    inspect = time.perf_counter() - started
    projection = time.perf_counter()
    rt.save_projection_fingerprint()
    projection = time.perf_counter() - projection
    print(json.dumps({"store": args.store, "semantic": args.semantic, "open_seconds": round(opened, 4),
                      "inspect_seconds": round(inspect, 4), "save_projection_seconds": round(projection, 4),
                      "counters": store.counters.as_dict(), "VmHWM_kib": _status_kib()["VmHWM"],
                      "VmRSS_kib": _status_kib()["VmRSS"], "store_bytes": Path(args.store).stat().st_size,
                      "revisions": len(rt.lineage.headers), "events": rt.events_len}))


def slice_cmd(args):
    root = Path(args.root)
    root.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    me = str(Path(__file__).resolve())

    def run(*argv):
        print("$", *argv[1:], flush=True)
        subprocess.run([py, me, *argv], check=True)
    if not (root / "reference.json").exists():
        run("reference", args.src, str(root), "--steps", str(args.steps))
    store = root / "proto.g2"
    if store.exists():
        store.unlink()
    run("import", args.src, str(store))
    for name in ("A", "B", "C"):
        run("phase", str(store), str(root), name, *(["--no-semantic"] if args.no_semantic else []))
    print("slice: all phases passed")


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("reference"); p.add_argument("src"); p.add_argument("root"); p.add_argument("--steps", type=int, default=2)
    p.add_argument("--isolated", action="store_true"); p.add_argument("--no-restore", action="store_true")
    p.set_defaults(fn=reference)
    p = sub.add_parser("ref-op"); p.add_argument("database"); p.add_argument("op"); p.add_argument("arg")
    p.set_defaults(fn=ref_op)
    p = sub.add_parser("advance"); p.add_argument("src"); p.add_argument("dst"); p.add_argument("--slots", type=int, default=0)
    p.add_argument("--restore-seq", type=int, default=0); p.set_defaults(fn=advance)
    p = sub.add_parser("grow"); p.add_argument("src"); p.add_argument("dst"); p.add_argument("--cycles", type=int, required=True)
    p.set_defaults(fn=grow)
    p = sub.add_parser("import"); p.add_argument("src"); p.add_argument("store"); p.add_argument("--fast", action="store_true")
    p.set_defaults(fn=import_cmd)
    p = sub.add_parser("phase"); p.add_argument("store"); p.add_argument("root"); p.add_argument("name")
    p.add_argument("--no-semantic", action="store_true"); p.set_defaults(fn=phase)
    p = sub.add_parser("bench-open"); p.add_argument("store"); p.add_argument("--semantic", action="store_true")
    p.set_defaults(fn=bench_open)
    p = sub.add_parser("slice"); p.add_argument("src"); p.add_argument("root"); p.add_argument("--steps", type=int, default=2)
    p.add_argument("--no-semantic", action="store_true"); p.set_defaults(fn=slice_cmd)
    args = parser.parse_args()
    os.environ.setdefault("PYTHONHASHSEED", "0")
    args.fn(args)


if __name__ == "__main__":
    main()
