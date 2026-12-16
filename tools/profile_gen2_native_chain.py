"""Read-only, cold-process profile of one externally pinned typed native chain.

Run each mode in a new interpreter on the same disposable database. Timings
are inclusive (nested stages are not additive); RSS is process high-water
mark, including imports. No player data, database paths or credentials are
printed. This is diagnostic instrumentation, never a production read path.
"""
from argparse import ArgumentParser
from contextlib import ExitStack, closing
import json
from pathlib import Path
import sys
import time
from unittest.mock import patch


def _peak_rss():
    try:
        import resource
    except ImportError:
        return None
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024 if sys.platform.startswith("linux") else None


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    for name in ("run", "branch", "saved-head", "source-content-hash", "root",
                 "current-saved-head", "current-saved-root", "expected-tail"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--retain", choices=("full", "targets"), required=True)
    args = parser.parse_args()
    if args.database.is_symlink() or not args.database.is_file():
        parser.error("Provide the actual isolated native database file")
    path = args.database.resolve(strict=True)
    stat = path.stat()

    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2 import native_fork_chain as chain
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.ledger import sha, u_text

    scope = {
        "run_id": args.run, "branch_id": args.branch, "expected_head": args.saved_head,
        "expected_content_hash": args.source_content_hash, "expected_root": args.root,
    }
    stages = {}
    manifest = {"calls": 0, "wall_s": 0.0, "cpu_s": 0.0}

    def record(bucket, wall, cpu):
        bucket["calls"] += 1
        bucket["wall_s"] += time.perf_counter() - wall
        bucket["cpu_s"] += time.process_time() - cpu

    def measured(name, original):
        bucket = stages.setdefault(name, {"calls": 0, "wall_s": 0.0, "cpu_s": 0.0})

        def call(*args, **kwargs):
            wall, cpu = time.perf_counter(), time.process_time()
            try:
                return original(*args, **kwargs)
            finally:
                record(bucket, wall, cpu)

        return call

    original_json = L5Store.get_json

    def get_json(store, digest):
        if digest != scope["expected_root"]:
            return original_json(store, digest)
        wall, cpu = time.perf_counter(), time.process_time()
        try:
            return original_json(store, digest)
        finally:
            record(manifest, wall, cpu)

    with ExitStack() as patches:
        for name in ("_base_and_staged", "_state", "_replay_steps", "_build_chain_saved",
                     "_build_restore", "_require_new_identity", "_pending_chain"):
            patches.enter_context(patch.object(chain, name, measured(name, getattr(chain, name))))
        patches.enter_context(patch.object(L5Store, "get_json", get_json))
        initial_rss = _peak_rss()
        wall, cpu = time.perf_counter(), time.process_time()
        with closing(chain._reader(path, scope, expected_file_identity=(stat.st_dev, stat.st_ino))) as store:
            store.db.execute("BEGIN")
            state, report, history, _ = chain._chain(
                store, scope, args.current_saved_head, args.current_saved_root,
                retain_history=args.retain == "full")
            steps, _ = chain._pending_chain(store, state, expected_tail=args.expected_tail)
            result = chain._draft_report(state, report, steps)
            store.assert_same_file()
        wall_s, cpu_s = time.perf_counter() - wall, time.process_time() - cpu
        peak_rss = _peak_rss()

    def size(suffix):
        sidecar = Path(str(path) + suffix)
        return sidecar.stat().st_size if sidecar.exists() else 0

    print(json.dumps({
        "schema_version": "gen2_native_chain_profile.v1",
        "retain_mode": args.retain,
        "verified_revisions": result["verified_revisions"],
        "retained_history_states": len(history),
        "pending_steps": len(steps),
        "report_digest": sha(u_text(result)),
        "wall_s": wall_s, "cpu_s": cpu_s,
        "initial_peak_rss_bytes": initial_rss, "peak_rss_bytes": peak_rss,
        "database_bytes": size(""), "wal_bytes": size("-wal"), "shm_bytes": size("-shm"),
        "staged_manifest": manifest, "inclusive_stages": stages,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
