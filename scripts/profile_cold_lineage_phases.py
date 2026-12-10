"""Phase timings of one cold Saved lineage validation (diagnostic only).

Runs the production repository's complete cold lineage validation of the W16
fixture's Viewer/active Branch directly (no HTTP), in a fresh process, with the
cyclic collector paused exactly as the native Preview does after #2024. It times:

* ``head_replay``: HEAD's complete component replay (the first
  ``_to_branch_saved_revision`` inside ``_prevalidate_oldest_first_in_scope``);
* ``ancestors``: ``_prevalidate_unproven_oldest_first``;
* ``total``: the complete ``_validated_branch_revision_lineage_in_session``.

``--profile-head <file>`` writes a cProfile of the HEAD replay alone.
``--digest`` prints a SHA-256 over the canonical record of the returned lineage
(revision ids, hashes, sequence) and the replay evidence fingerprints, so two
trees can be compared for identical results.

    PYTHONPATH=src:. BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 \
        python scripts/profile_cold_lineage_phases.py <fixture-dir> <out-dir>
"""

import argparse
import gc
import hashlib
import json
import resource
import shutil
import subprocess
import time
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--profile-head", type=Path)
    parser.add_argument("--label", default="")
    parser.add_argument("--gc", choices=("paused", "enabled"), default="paused")
    args = parser.parse_args()

    meta = json.loads((args.fixture / "input.json").read_text())
    args.output.mkdir(parents=True, exist_ok=True)
    database = args.output / "phases.sqlite"
    shutil.copyfile(args.fixture / "input.sqlite", database)

    from sqlalchemy import text

    from beta_engine.infrastructure.db import repositories as repos
    from beta_engine.infrastructure.db import (
        DatabaseSettings, SimulationPersistenceRepository, create_session_factory, create_sqlite_engine,
    )

    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{database}"))
    repo = SimulationPersistenceRepository(engine=engine, session_factory=create_session_factory(engine))
    repo.bootstrap_schema()

    timings: dict[str, float] = {}
    original_in_scope = repos.SimulationPersistenceRepository._prevalidate_oldest_first_in_scope
    original_to_record = repos.SimulationPersistenceRepository._to_branch_saved_revision
    original_ancestors = repos.SimulationPersistenceRepository._prevalidate_unproven_oldest_first
    state = {"in_scope": False, "head_done": False}

    def to_record(model, **kw):
        if state["in_scope"] and not state["head_done"]:
            state["head_done"] = True
            profiler = None
            if args.profile_head:
                import cProfile
                profiler = cProfile.Profile()
                profiler.enable()
            t = time.perf_counter()
            try:
                return original_to_record(model, **kw)
            finally:
                timings["head_replay"] = time.perf_counter() - t
                if profiler is not None:
                    profiler.disable()
                    profiler.dump_stats(str(args.profile_head))
        return original_to_record(model, **kw)

    def in_scope(self, *a, **kw):
        state["in_scope"] = True
        try:
            return original_in_scope(self, *a, **kw)
        finally:
            state["in_scope"] = False

    def ancestors(self, *a, **kw):
        t = time.perf_counter()
        try:
            return original_ancestors(self, *a, **kw)
        finally:
            timings["ancestors"] = time.perf_counter() - t

    repos.SimulationPersistenceRepository._to_branch_saved_revision = staticmethod(to_record)
    repos.SimulationPersistenceRepository._prevalidate_oldest_first_in_scope = in_scope
    repos.SimulationPersistenceRepository._prevalidate_unproven_oldest_first = ancestors

    if args.gc == "paused":
        gc.disable()
    wall0, cpu0 = time.perf_counter(), time.process_time()
    with repo._session_factory() as session:
        session.execute(text("BEGIN"))
        branch = session.execute(text("select branch_id from run_branches")).scalars().all()
        if len(branch) != 1:
            raise SystemExit(f"expected one Branch, got {branch}")
        branch_model = session.get(repos.RunBranchModel, branch[0])
        proofs: dict = {}
        lineage = repo._validated_branch_revision_lineage_in_session(
            session=session, branch=branch_model, payload_revision_ids=frozenset(),
            sporting_component_proofs=proofs)
    timings["total"] = time.perf_counter() - wall0
    cpu = time.process_time() - cpu0
    gc.enable()

    prefixes = proofs.get("_prefixes", {})
    evidence = {
        "lineage": [[r.revision_id, r.sequence, r.content_hash] for r in lineage],
        "replayed_checkpoints": sorted(prefixes.get("_global_replayed_checkpoints", {})),
        "replayed_tours": sorted(prefixes.get("_global_replayed_tours", {})),
        "replayed_values": sorted(repr(k) for k in prefixes.get("_global_replayed_values", {})),
        "checkpoint_value_hashes": sorted(
            f"{k}:{v.hex() if isinstance(v, bytes) else v}"
            for k, v in prefixes.get("_global_checkpoint_json_values", {}).items()),
    }
    record = {
        "label": args.label, "gc": args.gc,
        "head": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
        "fixture_sha256": meta["sha256"],
        **{k: round(v, 2) for k, v in timings.items()}, "cpu": round(cpu, 2),
        "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "revisions": len(lineage),
        "evidence_sha256": hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest(),
    }
    line = json.dumps(record, sort_keys=True)
    print(line, flush=True)
    with (args.output / "phases.jsonl").open("a") as out:
        out.write(line + "\n")
    database.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
