"""One disposable Gen II decision/Draw window. Run in a fresh Linux process.

Input must be an offline, generated, single-branch SQLite snapshot. Emit only
identities, counts and timings. Keep profiling separate from paired timings.
"""
import argparse
import cProfile
import hashlib
import json
import os
import platform
import pstats
import resource
import shutil
import sqlite3
import tempfile
import time
from contextlib import closing, contextmanager, nullcontext
from pathlib import Path
from unittest.mock import patch

from tools import bench_fax_v03_full_season as bench


def _identity(rt, commands):
    rows = []
    for command in commands:
        receipt = next(r for r in rt.signed.receipts if r.command_id == command)
        result = receipt.result
        info = result["entry"]
        row = {"command": command, "receipt": bench.canonical_hash(receipt.model_dump(mode="json"))}
        if info["stage"] == "decide":
            portfolio = info["portfolio_result"]
            apps = portfolio["applications"]
            row.update(applications=len(apps), ordered_apps=bench.canonical_hash(apps),
                       changed=len(portfolio["changed"]), schema=portfolio["schema_version"],
                       closed_lists=len(portfolio.get("closed", ())),
                       closed_rows=sum(item["applications"] for item in portfolio.get("closed", ())))
        elif info.get("outcome") == "drawn":
            authority = next(a for a in rt.state.editions if a.edition.edition_id == info["edition_id"])
            binding = authority.canonical_binding
            row.update(field=bench.canonical_hash(result["approved_field"]),
                       draw=bench.canonical_hash(result["draw"]),
                       input=bench.canonical_hash(binding.draw_input.model_dump(mode="json")),
                       schedule=bench.canonical_hash(binding.schedule.model_dump(mode="json")))
        else:
            raise ValueError("Expected complete decision and drawn fields")
        rows.append(row)
    return {"head": [rt.head_id, rt.head_root], "rows": rows}


def _profile(profile):
    names = {"_application_evidence", "_build_field", "history_receipt", "model_validate_json",
             "to_validated_entry_slot", "model_dump", "iterencode", "_preferences", "deepcopy",
             "to_submission_batch", "_entry", "_projection", "_carried", "_previous_carry",
             "origin_submissions", "_origin_evidence", "read_result", "_apply_entry_decision",
             "_apply_ordinary_draw", "resolve_entry_portfolio", "check_keys", "close_entry_lists",
             "_guard", "_planned_digest", "_reusable", "reread_receipt", "private_json_copy"}
    return {f"{Path(path).name}:{line}:{name}": [calls, round(own, 6), round(total, 6)]
            for (path, line, name), (_, calls, own, total, _) in pstats.Stats(profile).stats.items()
            if name in names or (name == "fingerprint" and Path(path).name in {
                "entry_portfolio.py", "native_entry_portfolio.py", "native_qmain.py"})}


@contextmanager
def _observe(store, profile, counts):
    """Count actual reuse during profiling only. Keep no receipt or planned object."""
    from beta_engine.experiment_gen2 import entry_evidence, prepared_application

    original = entry_evidence.EntryEvidence.fact
    reusable = prepared_application._reusable

    def fact(memo, rt, command_id, name, portfolio, bind, build):
        hits, misses = memo.hits, memo.misses
        result = original(memo, rt, command_id, name, portfolio, bind, build)
        pair = counts["facts"].setdefault(name, {"hits": 0, "misses": 0})
        pair["hits"] += memo.hits - hits
        pair["misses"] += memo.misses - misses
        return result

    def reviewed(*args, **kwargs):
        ok = reusable(*args, **kwargs)
        counts["prepared" if ok else "fallback"] += 1
        return ok

    def trace(sql):
        counts["sql"] += 1
        counts["select"] += sql.startswith("SELECT")

    with patch.object(entry_evidence.EntryEvidence, "fact", fact), patch.object(
        prepared_application, "_reusable", reviewed
    ):
        store.db.set_trace_callback(trace)
        try:
            profile.enable()
            yield
        finally:
            profile.disable()
            store.db.set_trace_callback(None)


def _sample(rt, store, due, profiling):
    def counters():
        return {**store.counters.as_dict(), **store.serial_encoding_stats}

    seq = int(rt.head_id.removeprefix("rev-")) + 1
    before = counters()
    timers = {}
    observer = nullcontext()
    if profiling:
        counts = {"sql": 0, "select": 0, "facts": {}, "prepared": 0, "fallback": 0}
        profile = cProfile.Profile()
        observer = _observe(store, profile, counts)
    with observer:
        wall, cpu = time.perf_counter(), time.process_time()
        bench._exec_and_save(rt, "resolve-live-entry", due["command_id"], data=due["data"],
                             save_id=f"rev-{seq:06d}", timers=timers)
        elapsed, used = time.perf_counter() - wall, time.process_time() - cpu
    row = {"stage": due["stage"], "head": [rt.head_id, rt.head_root],
           "wall": round(elapsed, 6), "cpu": round(used, 6),
           "peak_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
           **{k: round(timers[k], 6) for k in ("preview_s", "execute_s", "save_s")},
           "delta": {k: v - before.get(k, 0) for k, v in counters().items() if v != before.get(k, 0)}}
    if profiling:
        row.update(counts, profile=_profile(profile))
    return row


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _context(rt):
    from beta_engine.experiment_gen2 import performance_profile as policy
    from beta_engine.experiment_gen2.native_module import native_module

    flags = ("SQUASH_GEN2_ENTRY_EVIDENCE_REUSE", "SQUASH_GEN2_PREPARED_APPLICATION_REUSE")
    settings = {k: os.getenv(k) for k, switch in policy.SWITCHES.items()
                if switch.values is not None and k not in flags}
    for key in ("SQUASH_GEN2_MAX_READERS", "SQUASH_GEN2_SLOT_WORKERS", "PYTHONHASHSEED"):
        settings[key] = os.getenv(key)
    return dict(python=platform.python_version(), system=platform.platform(), settings=settings,
                binary=_digest(Path(native_module().__file__)) if rt._native_writer is not None else None,
                schema=rt.world.entry_result_format or "entry_portfolio_result.v1",
                evidence=os.getenv(flags[0], "0"), prepared=os.getenv(flags[1], "0"))


def run(args, db):
    bench.configure_benchmark_runtime()
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    source = args.source.resolve(strict=True)
    if any(Path(str(source) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
        raise ValueError("Close and checkpoint the generated input first")
    digest = _digest(source)
    start = time.perf_counter()
    shutil.copyfile(source, db)
    copy_s = time.perf_counter() - start
    if _digest(db) != digest:
        raise ValueError("Copied input differs")
    with closing(sqlite3.connect(db)) as conn:
        run_id = conn.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()[0]
        [(branch, head, root)] = conn.execute("SELECT branch_id,head_revision_id,head_root FROM l5_branches")
    start = time.perf_counter()
    with closing(L5Store(db, run_id=run_id)) as store, closing(L5Runtime.open(store, run_id, branch)) as rt:
        if (rt.pending or rt.recovery or rt.state.week.ordinal != args.ordinal
                or (rt.head_id, rt.head_root) != (head, root)):
            raise ValueError("Expected a clean Saved start at the requested ordinal")
        report = {"input": digest, "run": run_id, "branch": branch, "ordinal": args.ordinal,
                  "source": [rt.head_id, rt.head_root], "players": len(rt.world.players),
                  "portfolio": rt.native_qmain.fingerprint, "editions": len(rt.state.editions),
                  "closed": {name: seq.base for name, seq in rt.closed.items() if seq.base},
                  "active_receipts": len(rt.signed.receipts), "copy_s": round(copy_s, 4),
                  "open_s": round(time.perf_counter() - start, 4)}
        report.update(context=_context(rt), profiled=args.profile)
        commands, samples = [], []
        while due := bench.native_entry_portfolio.pending(rt):
            if due["stage"] not in ("decide", "draw") or due["command_id"] in commands:
                raise ValueError("Unexpected or duplicate command")
            commands.append(due["command_id"])
            samples.append(_sample(rt, store, due, args.profile))
        if [row["stage"] for row in samples] != ["decide"] * args.decisions + ["draw"] * args.draws:
            raise ValueError("Incomplete Entry/Draw window")
        report.update(samples=samples, saved=_identity(rt, commands))
    start = time.perf_counter()
    with closing(L5Store(db, run_id=run_id)) as store:
        with closing(L5Runtime.open(store, run_id, branch)) as rt:
            if rt.pending or rt.recovery or _identity(rt, commands) != report["saved"]:
                raise ValueError("Reopened Saved window differs")
            report["reopen_s"] = round(time.perf_counter() - start, 4)
            if args.restore:
                report["restore"] = bench._restore_on_copy(
                    store, run_id, branch, rt.head_id, rt.head_root, report["source"][0], "restore-check")
        if args.replay:
            from beta_engine.experiment_gen2.l5audit import replay_audit
            report["replay"] = replay_audit(store, run_id, branch)
            if report["replay"]["head"] != report["saved"]["head"][0]:
                raise ValueError("Incomplete replay")
    if _digest(source) != digest:
        raise ValueError("Source changed")
    report["worker"] = os.urandom(16).hex()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    for name in ("ordinal", "decisions", "draws"):
        parser.add_argument(name, type=int)
    for flag in ("profile", "restore", "replay"):
        parser.add_argument("--" + flag, action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        print(json.dumps(run(args, Path(directory) / "copy.sqlite")))


if __name__ == "__main__":
    main()
