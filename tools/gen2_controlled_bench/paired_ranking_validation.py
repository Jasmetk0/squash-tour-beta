"""Measure identical validation of a synthetic Saved archive under two reviewed source trees."""

import argparse
import gc
import hashlib
import importlib.util
import json
import shutil
import statistics
import sys
import time
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from beta_engine.domain.rankings.calendar_official import (
    CalendarOfficialRankingSnapshot,
)
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from tools.gen2_controlled_bench.cold_saved_inspect import (
    ID,
    SHA256,
    check_source,
    digest,
    exact_checkpoint,
)


def load_reviewed_model(module, source_sha):
    """The operator pins contents of the old source, never code from a Save."""
    if module.is_symlink() or not module.is_file() or digest(module) != source_sha:
        raise ValueError("Provide the reviewed baseline module and its exact SHA-256")
    spec = importlib.util.spec_from_file_location("_reviewed_ranking_baseline", module)
    baseline = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = baseline
    spec.loader.exec_module(baseline)
    return baseline.CalendarOfficialRankingSnapshot


def ranking_archive(copy, run, branch, head, root):
    identity = copy.stat()
    with closing(L5Store.inspection_reader(copy, run, (identity.st_dev, identity.st_ino))) as store:
        manifest = store.get_json(store.read_header(run, head, root)["summary"])["closed"]["tour.rankings"]
        seq = ClosedSeq("tour.rankings", manifest["base"], manifest["pages"], manifest["tail"])
        return tuple(store.get_blob(i) for i in seq.element_digests(store))


def measure(raw, owners, baseline, *, quartets):
    names = {"A": baseline, "B": CalendarOfficialRankingSnapshot}
    cpu = {"A": [], "B": []}
    wall = {"A": [], "B": []}
    seen = set()
    for model in names.values():
        model.model_validate_json(raw[0])
    for arm in "ABBA" * quartets:
        gc.collect()
        started_cpu, started_wall = time.process_time(), time.perf_counter()
        snapshots = [names[arm].model_validate_json(value) for value in raw]
        cpu[arm].append(time.process_time() - started_cpu)
        wall[arm].append(time.perf_counter() - started_wall)
        proof = hashlib.sha256()
        for snapshot in snapshots:
            if (snapshot.run_id, snapshot.branch_id) != owners:
                raise ValueError("The archived ranking belongs to another Run or Branch")
            proof.update(snapshot.model_dump_json().encode())
            proof.update(b"\n")
        seen.add((sum(len(snapshot.rows) for snapshot in snapshots), proof.hexdigest()))
        del snapshots
    if len(seen) != 1:
        raise ValueError("The two source trees did not validate identical exact ranking JSON")
    rows, checksum = seen.pop()
    return {
        "snapshots": len(raw), "validated_rows": rows, "exact_json_sha256": checksum,
        "cpu_s": cpu, "wall_s": wall, "median_cpu_s": {arm: statistics.median(values) for arm, values in cpu.items()},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic", type=Path, required=True, help="Closed synthetic Saved SQLite only")
    for option in ("sha256", "run-id", "branch-id", "saved-head", "saved-root", "baseline-source-sha256"):
        parser.add_argument(f"--{option}", required=True)
    parser.add_argument("--baseline-module", type=Path, required=True, help="A trusted local authored Python module")
    parser.add_argument("--quartets", type=int, default=4, choices=range(1, 6))
    args = parser.parse_args()
    if (any(not ID.fullmatch(key) for key in (args.run_id, args.branch_id, args.saved_head))
            or any(not SHA256.fullmatch(key) for key in (args.sha256, args.saved_root, args.baseline_source_sha256))):
        parser.error("Provide exact Saved and baseline content identifiers")
    check_source(args.synthetic, args.sha256)
    control = load_reviewed_model(args.baseline_module, args.baseline_source_sha256)
    with TemporaryDirectory(prefix="gen2-ranking-validate-synthetic-") as work:
        copy = Path(work) / "copy.sqlite"
        shutil.copyfile(args.synthetic, copy)
        check_source(copy, args.sha256)
        revisions = exact_checkpoint(copy, args.run_id, args.branch_id, args.saved_head, args.saved_root)
        raw = ranking_archive(copy, args.run_id, args.branch_id, args.saved_head, args.saved_root)
        if not raw:
            raise ValueError("No archived ranking snapshots in the exact synthetic Saved revision")
        result = measure(raw, (args.run_id, args.branch_id), control, quartets=args.quartets)
        check_source(copy, args.sha256)
    check_source(args.synthetic, args.sha256)
    print(json.dumps({**result, "sqlite_sha256": args.sha256, "revisions": revisions,
                      "baseline_source_sha256": args.baseline_source_sha256}, indent=2))


if __name__ == "__main__":
    main()
