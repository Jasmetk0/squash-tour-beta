"""Measure full and compact worker inputs on identical copies of one Gen II-L5 store."""

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path

DRIVER = Path(__file__).with_name("experiment_gen2_season.py")
PLAYERS = 1040
EDITIONS = 16
DRAW_SIZE = 8
BOOTSTRAP_WEEKS = 6
MEASURED_WEEKS = 3
WORKERS = 4
L5_ENV = {"G2_L5": "1", "G2_SHARE": "1", "G2_INCR": "1"}


def drive(*args, env, timeout):
    print("GEN2_ABBA_STAGE", *args, flush=True)
    subprocess.run([sys.executable, str(DRIVER), *map(str, args)], env=env, timeout=timeout, check=True)


def records(log):
    with log.open(encoding="utf-8") as report:
        rows = [json.loads(line) for line in report]
    if not rows or rows[-1].get("op") != "done" or any(row.get("op") == "stop" for row in rows):
        raise ValueError(f"Incomplete or blocked run in {log.name}")
    return rows


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def build_fixture(out, env):
    reference = out / "reference.sqlite"
    replay = out / "reference.l2"
    source = out / "source.l5"
    fixture = out / "fixture.l5"
    ref_log = out / "reference.jsonl"
    import_log = out / "import.jsonl"
    bootstrap_log = out / "bootstrap.jsonl"
    drive(
        "ref-build", reference, "--log", ref_log, "--population", PLAYERS,
        "--weeks", 0, env=env, timeout=1200,
    )
    seed_rows = records(ref_log)
    if seed_rows[0]["op"] != "ready" or seed_rows[-1]["weeks"] != 0:
        raise ValueError("Reference did not reach the saved native draw")
    with closing(sqlite3.connect(reference.as_uri() + "?mode=ro", uri=True)) as db:
        sequence, = db.execute(
            "SELECT max(sequence) FROM branch_saved_revisions WHERE run_id=? AND branch_id=?", ("run", "branch"),
        ).fetchone()
    if sequence is None or sequence <= 0:
        raise ValueError("Reference produced no native saved checkpoint")

    drive("l2-replay", reference, replay, "--log", import_log,
          "--start-seq", sequence, "--until-seq", sequence, env=env, timeout=900)
    records(import_log)
    drive("l5-migrate", replay, source, env={**env, **L5_ENV}, timeout=900)
    # Use the production-created draw as the common seed and build ranking
    # history through the planned bootstrap workload before copying the store.
    drive("l2-drive", source, "--log", bootstrap_log, "--weeks", BOOTSTRAP_WEEKS,
          "--editions", EDITIONS, "--size", DRAW_SIZE, env={**env, **L5_ENV}, timeout=1800)
    if len(transitions(records(bootstrap_log))) != BOOTSTRAP_WEEKS:
        raise ValueError("Bootstrap did not complete its planned weeks")
    # No runner or writer is live. Back up the complete SQLite database once,
    # then copy the same immutable pages to each fresh measurement process.
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db, closing(
        sqlite3.connect(fixture)
    ) as backup:
        db.backup(backup)
        if backup.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
            raise ValueError("Could not close the fixture without a WAL")
        if backup.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise ValueError("Copied L5 fixture failed SQLite quick_check")
    return fixture, sequence


def transitions(rows):
    return [row for row in rows if row.get("action") in ("transition", "season-transition")]


def summarize(log, mode):
    rows = records(log)
    done = rows[-1]
    pool = done["parallel"]
    slots = [row for row in rows if row.get("action") == "next-slot"]
    slots_by_week = Counter(tuple(row["week"]) for row in slots)
    editions_by_week = Counter(tuple(row["week"]) for row in rows if row.get("action") == "confirm-result")
    if len(transitions(rows)) != MEASURED_WEEKS or len(slots_by_week) != MEASURED_WEEKS:
        raise ValueError(f"{log.name}: did not play all measured weeks")
    expected_editions = {week: EDITIONS for week in slots_by_week}
    if any(count < 2 for count in slots_by_week.values()) or dict(editions_by_week) != expected_editions:
        raise ValueError(f"{log.name}: measured weeks did not have the planned slot and edition counts")
    if (pool["workers"] != WORKERS or pool["worker_input"] != mode or pool["slots"] != len(slots)
            or pool["matches"] != EDITIONS * MEASURED_WEEKS * (DRAW_SIZE - 1)
            or pool["restarts"] or pool["parent_fallback"] or pool["checked"]
            or not pool["worker_hwm_mb"] or not pool["input_transfer_bytes"]):
        raise ValueError(f"{log.name}: worker pool did not complete the planned run: {pool}")
    # Compare semantic digest and full checkpoint fingerprint on every row
    # that the existing driver emits, then compare the final authenticated root.
    sporting = [
        (row["action"], row["name"], row["sport"], row["cp"])
        for row in rows if "action" in row
    ]
    if any(not sport or not cp for _, _, sport, cp in sporting) or not done["root"]:
        raise ValueError(f"{log.name}: missing correctness evidence")
    return {
        "mode": mode,
        "root": done["root"],
        "digest": hashlib.sha256(json.dumps(sporting, separators=(",", ":")).encode()).hexdigest(),
        "weeks": [list(week) for week in sorted(slots_by_week)],
        "slots": pool["slots"],
        "matches": pool["matches"],
        "input_bytes": pool["input_transfer_bytes"],
        "slot_preview_execute_s": round(sum(row["execute"] for row in slots), 4),
        "slot_save_s": round(sum(row["save"] for row in slots), 4),
        "slot_runtime_preview_s": round(sum(row["timers"].get("preview", 0) for row in slots), 4),
        "slot_runtime_apply_s": round(sum(row["timers"].get("apply", 0) for row in slots), 4),
        "worker_pool_compute_s": round(pool["seconds"], 4),
        "worker_hwm_sum_mib": pool["worker_hwm_mb"],
        "parent_hwm_kib": done["VmHWM"],
        "drive_wall_s": done["wall"],
    }


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    env = {key: value for key, value in os.environ.items() if not key.startswith("G2_")}
    fixture, sequence = build_fixture(out, env)
    fixture_sha256 = digest(fixture)
    print("GEN2_ABBA_FIXTURE", fixture_sha256, "reference sequence", sequence, flush=True)
    samples = []
    for trial, mode in enumerate(("full", "compact", "compact", "full"), start=1):
        store = out / f"{trial}-{mode}.l5"
        log = out / f"{trial}-{mode}.jsonl"
        shutil.copyfile(fixture, store)
        if digest(store) != fixture_sha256:
            raise ValueError(f"Fixture copy changed before {log.name}")
        drive("l2-drive", store, "--log", log, "--weeks", MEASURED_WEEKS,
              "--editions", EDITIONS, "--size", DRAW_SIZE, timeout=1800,
              env={**env, **L5_ENV, "G2_SPORT": "1",
                   "G2_PARALLEL": str(WORKERS), "G2_PARALLEL_TRANSFER": "json",
                   "G2_PARALLEL_INPUT": mode})
        sample = summarize(log, mode)
        print("GEN2_ABBA_SAMPLE", json.dumps(sample, sort_keys=True), flush=True)
        samples.append(sample)

    for key in ("root", "digest", "slots", "matches"):
        if len({sample[key] for sample in samples}) != 1:
            raise ValueError(f"Full and compact runs disagree on {key}")
    full_sizes = [sample["input_bytes"] for sample in samples if sample["mode"] == "full"]
    compact_sizes = [sample["input_bytes"] for sample in samples if sample["mode"] == "compact"]
    if max(compact_sizes) >= min(full_sizes):
        raise ValueError("Compact input did not reduce the total worker input")
    report = {"fixture_sha256": fixture_sha256, "reference_sequence": sequence, "players": PLAYERS,
              "editions_per_week": EDITIONS, "draw_size": DRAW_SIZE, "bootstrap_weeks": BOOTSTRAP_WEEKS,
              "measured_weeks": MEASURED_WEEKS,
              "workers": WORKERS, "samples": samples}
    body = json.dumps(report, sort_keys=True)
    (out / "report.json").write_text(body + "\n", encoding="utf-8")
    print("GEN2_ABBA_PASS", body, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence_dir", type=Path)
    run(parser.parse_args().evidence_dir.resolve())
