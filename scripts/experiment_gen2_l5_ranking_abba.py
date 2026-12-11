"""Compare two L5 checkouts on the same initial SQLite bytes in A/B/B/A order."""

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

PLAYERS = 256
EDITIONS = 8
DRAW_SIZE = 8
BOOTSTRAP_WEEKS = 12
MEASURED_WEEKS = 8
L5_ENV = {"G2_L5": "1", "G2_SHARE": "1", "G2_INCR": "1", "G2_SPORT": "1"}


def drive(checkout, env, *args, timeout=3600):
    print("GEN2_RANKING_STAGE", checkout, *args, flush=True)
    subprocess.run(
        [sys.executable, str(checkout / "scripts/experiment_gen2_season.py"), *map(str, args)],
        cwd=checkout, env={**env, "PYTHONPATH": str(checkout / "src")},
        check=True, timeout=timeout,
    )


def records(log):
    with log.open(encoding="utf-8") as file:
        rows = [json.loads(line) for line in file]
    if not rows or rows[-1].get("op") != "done" or any(row.get("op") == "stop" for row in rows):
        raise ValueError(f"{log.name}: simulation did not finish")
    return rows


def weeks_played(rows):
    return sum(row.get("action") in ("transition", "season-transition") for row in rows)


def fixture_from_baseline(out, checkout, env):
    reference, replay, source, fixture = (out / name for name in (
        "reference.sqlite", "reference.l2", "source.l5", "fixture.l5",
    ))
    baseline_log = out / "reference.jsonl"
    import_log = out / "import.jsonl"
    bootstrap_log = out / "bootstrap.jsonl"
    drive(checkout, env, "ref-build", reference, "--log", baseline_log,
          "--population", PLAYERS, "--weeks", 0, timeout=900)
    records(baseline_log)
    with closing(sqlite3.connect(reference.as_uri() + "?mode=ro", uri=True)) as db:
        sequence, = db.execute(
            "SELECT max(sequence) FROM branch_saved_revisions WHERE run_id=? AND branch_id=?",
            ("run", "branch"),
        ).fetchone()
    if not sequence:
        raise ValueError("Reference did not produce the native saved checkpoint")
    drive(checkout, env, "l2-replay", reference, replay, "--log", import_log,
          "--start-seq", sequence, "--until-seq", sequence, timeout=900)
    records(import_log)
    drive(checkout, {**env, **L5_ENV}, "l5-migrate", replay, source, timeout=900)
    drive(checkout, {**env, **L5_ENV}, "l2-drive", source, "--log", bootstrap_log,
          "--weeks", BOOTSTRAP_WEEKS, "--editions", EDITIONS, "--size", DRAW_SIZE)
    if weeks_played(records(bootstrap_log)) != BOOTSTRAP_WEEKS:
        raise ValueError("Bootstrap did not finish every scheduled week")
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db, closing(
        sqlite3.connect(fixture)
    ) as backup:
        db.backup(backup)
        if backup.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
            raise ValueError("Could not close the fixture without a WAL")
        if backup.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise ValueError("The fixture failed SQLite quick_check")
    return fixture


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def measure(out, fixture, fixture_digest, number, variant, checkout, env):
    store = out / f"{number}-{variant}.l5"
    log = out / f"{number}-{variant}.jsonl"
    shutil.copyfile(fixture, store)
    if digest(store) != fixture_digest:
        raise ValueError(f"{log.name}: input copy differs from the common fixture")
    drive(checkout, {**env, **L5_ENV}, "l2-drive", store, "--log", log,
          "--weeks", MEASURED_WEEKS, "--editions", EDITIONS, "--size", DRAW_SIZE,
          "--reopen-every", MEASURED_WEEKS)
    rows = records(log)
    reopens = [row for row in rows if row.get("op") == "reopen"]
    if weeks_played(rows) != MEASURED_WEEKS or len(reopens) != 1:
        raise ValueError(f"{log.name}: missing a week or the final reopen")
    confirmations = sum(row.get("action") == "confirm-result" for row in rows)
    if confirmations != MEASURED_WEEKS * EDITIONS:
        raise ValueError(f"{log.name}: only {confirmations} Edition results were confirmed")
    evidence = [(row["action"], row["name"], row.get("sport"), row.get("cp"))
                for row in rows if "action" in row]
    final = rows[-1]
    if any(not sport or not checkpoint for _, _, sport, checkpoint in evidence) or not final.get("root"):
        raise ValueError(f"{log.name}: missing exact replay evidence")
    sample = {
        "variant": variant,
        "final_root": final["root"],
        "ordered_sport_and_checkpoint_sha256": hashlib.sha256(
            json.dumps(evidence, separators=(",", ":")).encode(),
        ).hexdigest(),
        "steps": len(evidence),
        "confirmed_editions": confirmations,
        "peak_rss_kib": final["VmHWM"],
        "drive_wall_seconds": final["wall"],
        "reopen_wall_seconds": reopens[0]["wall"],
        "store_bytes": final["store_bytes"],
    }
    print("GEN2_RANKING_SAMPLE", json.dumps(sample, sort_keys=True), flush=True)
    return sample


def run(baseline, candidate, out):
    out.mkdir(parents=True, exist_ok=False)
    env = {key: value for key, value in os.environ.items() if not key.startswith("G2_")}
    fixture = fixture_from_baseline(out, baseline, env)
    fixture_digest = digest(fixture)
    trials = (("A", baseline), ("B", candidate), ("B", candidate), ("A", baseline))
    samples = [measure(out, fixture, fixture_digest, number, variant, checkout, env)
               for number, (variant, checkout) in enumerate(trials, start=1)]
    for key in ("final_root", "ordered_sport_and_checkpoint_sha256", "steps", "confirmed_editions"):
        if len({sample[key] for sample in samples}) != 1:
            raise ValueError(f"A/B runs disagree on {key}")
    revisions = {
        variant: subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip()
        for variant, checkout in (("A", baseline), ("B", candidate))
    }
    report = {
        "revisions": revisions, "fixture_sha256": fixture_digest, "players": PLAYERS,
        "editions_per_week": EDITIONS, "draw_size": DRAW_SIZE, "bootstrap_weeks": BOOTSTRAP_WEEKS,
        "measured_weeks_per_trial": MEASURED_WEEKS, "samples": samples,
    }
    body = json.dumps(report, indent=2, sort_keys=True)
    (out / "report.json").write_text(body + "\n", encoding="utf-8")
    print("GEN2_RANKING_PASS", body, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("evidence_dir", type=Path)
    args = parser.parse_args()
    run(args.baseline.resolve(), args.candidate.resolve(), args.evidence_dir.resolve())
