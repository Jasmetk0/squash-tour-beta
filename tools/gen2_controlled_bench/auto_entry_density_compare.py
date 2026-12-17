"""Paired local native Q/Main density witness through S1 W24 (8 and 16 editions)."""

from __future__ import annotations

import argparse
import json
import resource
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

from tests.support.gen2_native_qmain import same_sporting_state

from .auto_entry_full_season import ConcreteCutoffProof, full_season_projection
from .auto_entry_portfolio_fixture import EditionCase
from .auto_entry_portfolio_scale import create_portfolio
from .auto_entry_resources import observe
from .auto_entry_scale import checkpoint, replay

TARGET_WEEK = 24
WEEKS = {8: (9, 13, 17, 21), 16: tuple(range(9, 24, 2))}


def cases(edition_count):
    return tuple(
        EditionCase(f"synthetic-density-w{week:02d}-{side}", main, week,
                    seed=1039 + (week - 9) + side, first_slot=1 + side * 4,
                    main_open=week - 6 + side, draw_week=week - 2 + side)
        for week in WEEKS[edition_count]
        for side, main in enumerate((8, 4) if (week // 2) % 2 == 0 else (4, 8))
    )


def verify(directory, count, emit):
    plans = cases(count)
    career = create_portfolio(directory, 128, plans, availability_policy="concrete-same-venue-slots.v1")
    emit("created", players=128, editions=count, **checkpoint(career))
    proof = ConcreteCutoffProof(plans, reuse_saved_view=True)
    for target in (5, 12, TARGET_WEEK):
        with career.serve() as tour:
            saved = proof.drive(tour, target)
        emit("week_saved", season=1, week=target, actions=dict(proof.actions), **checkpoint(career))
    started = time.monotonic()
    with career.serve() as tour:
        cold = tour.view()
        assert cold["saved"] and cold["saved_head_revision_id"] == saved["saved_head_revision_id"]
        assert cold["saved_completed_seasons"] == []
        same_sporting_state(cold, saved)
        evidence = full_season_projection(cold, proof, plans)
    assert len(evidence["editions"]) == count
    sporting = {key: sum(int(edition[key]) for edition in evidence["editions"].values())
                for key in ("matches", "rallies", "qualifiers", "awards")}
    assert (sporting["matches"], sporting["qualifiers"], sporting["awards"]) == (count // 2 * 15,
                                                                                 count // 2 * 3,
                                                                                 count // 2 * 17)
    current = checkpoint(career)
    emit("w24_exact_cold", sporting=sporting, cold_wall_s=round(time.monotonic() - started, 3),
         **current, **evidence, **proof.verify_complete())
    emit("anchor_free_replay", **replay(career, current))


def arm(edition_count, output_path):
    with output_path.open("x", encoding="utf-8") as output:
        directory = Path(tempfile.mkdtemp(prefix=f"generated-entry-density-{edition_count}-"))
        print(directory, flush=True)
        started = time.monotonic()

        def emit(stage, **fields):
            print(json.dumps({"stage": stage, "elapsed_s": round(time.monotonic() - started, 3),
                              **fields}, sort_keys=True), file=output, flush=True)

        emit("workspace_generated", source=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip())
        with observe(directory / "career.sqlite") as peaks:
            verify(directory, edition_count, emit)
        child = resource.getrusage(resource.RUSAGE_CHILDREN)
        emit("finished", child_cpu_s=round(child.ru_utime + child.ru_stime, 3),
             child_peak_rss_kib=child.ru_maxrss, **asdict(peaks))


def compare(directory, order):
    directory.mkdir(mode=0o700, parents=False, exist_ok=False)
    arms = {}
    for count in order:
        destination = directory / f"editions-{count}.jsonl"
        with (directory / f"editions-{count}.log").open("xb") as log:
            subprocess.run([sys.executable, "-u", "-m", "tools.gen2_controlled_bench.auto_entry_density_compare", "--editions", str(count),
                            "--progress", str(destination)],
                           check=True, stdout=log, stderr=subprocess.STDOUT)
        records = {d["stage"]: d for line in destination.read_text().splitlines() if (d := json.loads(line))}
        cold, audit, resources = (records[k] for k in ("w24_exact_cold", "anchor_free_replay", "finished"))
        assert audit["audit"]["head"] == cold["head"] and audit["audit"]["anchor"] == "not-used"
        arms[count] = {"source": records["workspace_generated"]["source"], "cold": cold, "replay": audit,
                       "resources": resources}
    assert arms[8]["source"] == arms[16]["source"]
    fields = ("elapsed_s", "child_cpu_s", "sampled_tree_peak_rss_kib", "sampled_peak_sqlite_bytes",
              "sampled_peak_wal_bytes")
    report = {"order": order, "arms": arms, "dense_divided_by_control": {
        k: round(arms[16]["resources"][k] / arms[8]["resources"][k], 4)
        for k in fields if arms[8]["resources"][k]
    }, "scope": "workload scaling only; generated paired single execution"}
    (directory / "comparison.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--editions", type=int, choices=tuple(WEEKS))
    mode.add_argument("--pair-dir", type=Path)
    parser.add_argument("--progress", type=Path)
    parser.add_argument("--dense-first", action="store_true")
    args = parser.parse_args()
    if not __debug__ or (args.progress is None) == (args.pair_dir is None) or args.dense_first and args.editions:
        parser.error("Use --editions N --progress NEW or --pair-dir NEW [--dense-first], with assertions enabled")
    if args.editions:
        arm(args.editions, args.progress)
    else:
        compare(args.pair_dir, (16, 8) if args.dense_first else (8, 16))


if __name__ == "__main__":
    main()
