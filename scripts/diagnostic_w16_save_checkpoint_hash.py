"""Compare a real changed-checkpoint W16 Save on four SQLite copies."""

from __future__ import annotations

import argparse
import json
import os
import statistics
import time
from pathlib import Path
from unittest.mock import patch

from scripts import repro_w16_draw_save as repro


W16_FIXTURE_SHA = "41755a18d5b72fd0bf4c04b571c3dd5ba3f4f3d41100975e72d33797ca9baf36"
V13 = "calendar_sporting_checkpoint.v13"


def prepare(artifact, output):
    """Execute one real W16 match once on a disposable copy."""
    from tests.api import test_calendar_tour_flow as tour

    matches = [
        path for path in artifact.rglob("*") if path.is_file() and repro.sha256(path) == W16_FIXTURE_SHA
    ]
    if len(matches) != 1:
        raise ValueError(f"Expected one authentic W16 fixture, found {len(matches)}")
    output.mkdir()
    database = output / "setup.sqlite"
    repro.copy_input(matches[0], W16_FIXTURE_SHA, database)
    repro.install_request_log(setup_timeout=300)
    repro.deterministic_ids("w16-checkpoint-save-ab-prepare")
    with repro.start(database) as server:
        before = tour.inspect(server)
        week = before["state"]["week"]
        if (week["season_index"], week["week"]) != (0, 16) or not before["saved"]:
            raise ValueError("Expected the Saved W16 draw")
        match_id = before["next_slot"]["matches"][0]["match_id"]
        tour.execute(server, tour.command(before, "next-match", name="w16-hash-ab-match",
                                         data={"match_id": match_id}))
        after = tour.inspect(server)
    if (after["saved"] or before["saved_head_revision_id"] != after["saved_head_revision_id"]
            or after["checkpoint_fingerprint"] == before["checkpoint_fingerprint"]):
        raise ValueError("Setup did not create an unsaved change to the sporting checkpoint")
    info = repro.backup(database, output / "input.sqlite")
    info.update(frozen_draw_sha256=W16_FIXTURE_SHA, match_id=match_id,
                checkpoint_fingerprint=after["checkpoint_fingerprint"],
                before_save_history=repro.history(output / "input.sqlite"),
                requests=repro.REQUEST_LOG)
    database.unlink()
    (output / "fixture.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    print("W16_SAVE_FIXTURE", json.dumps(info, sort_keys=True), flush=True)


def capture_probe(samples):
    """Meter canonical v13 hashing only inside the real Save capture call."""
    from beta_engine.domain import run_packages
    from beta_engine.infrastructure.db import calendar_sporting_checkpoint as sporting

    original = sporting.capture_checkpoint
    canonical_hash = run_packages.canonical_hash

    def capture(session, payload, evidence, **kwargs):
        row = {"hash_calls": 0, "hash_s": 0.0}

        def measure_hash(value):
            if not isinstance(value, dict) or value.get("schema_version") != V13:
                return canonical_hash(value)
            started = time.perf_counter()
            result = canonical_hash(value)
            row["hash_calls"] += 1
            row["hash_s"] += time.perf_counter() - started
            return result

        started = time.perf_counter()
        with patch.object(run_packages, "canonical_hash", measure_hash):
            state = original(session, payload, evidence, **kwargs)
        row["capture_s"] = time.perf_counter() - started
        read = kwargs["_previous_read"]
        parent = kwargs["_signed_parent_component"]
        current = payload["content"][sporting.COMPONENT_KEY]
        row["eligible"] = (
            kwargs["_defer_full_verification"] and state is read.state
            and state.schema_version == V13 and current["fingerprint"] == read.fingerprint
            and parent["fingerprint"] != read.fingerprint
        )
        samples.append(row)
        return state

    return patch.object(sporting, "capture_checkpoint", capture)


def measure(fixture, output):
    output.mkdir()
    database = output / "work.sqlite"
    info = json.loads((fixture / "fixture.json").read_text(encoding="utf-8"))
    repro.copy_input(fixture / "input.sqlite", info["sha256"], database)
    repro.install_request_log(setup_timeout=300)
    repro.deterministic_ids("w16-checkpoint-save-ab-measure")
    captures = []
    recorder = repro.ServerSave("timing", output)
    with repro.start(database) as server, capture_probe(captures):
        metrics, _ = repro.do_save(server, database, recorder)
    record = {
        "sample": output.name, "input_sha256": info["sha256"],
        "environment": repro.environment_record(Path.cwd()), "save": metrics, "capture": captures,
        "history": repro.history(database), "before_save_history": info["before_save_history"],
        "requests": repro.REQUEST_LOG,
    }
    (output / "result.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print("W16_SAVE_SAMPLE", json.dumps(record, sort_keys=True), flush=True)
    database.unlink()


def summarize(results):
    samples = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(results.glob("*/result.json"))]
    labels = ("1-baseline", "2-candidate", "3-candidate", "4-baseline")
    if [s["sample"] for s in samples] != list(labels):
        raise ValueError("Incomplete ABBA sample set")
    ref = samples[0]
    for row, expected_hashes in zip(samples, (1, 0, 0, 1), strict=True):
        after, before, save, capture = row["history"], row["before_save_history"], row["save"], row["capture"]
        if row["input_sha256"] != ref["input_sha256"] or before != ref["before_save_history"]:
            raise ValueError("Inputs differ across the samples")
        if save["http_status"] != 201 or after["revision_count"] != before["revision_count"] + 1:
            raise ValueError(f"{row['sample']} did not finish exactly one Save on the standard transport")
        if after != ref["history"]:
            raise ValueError(f"Saved history differs on {row['sample']}")
        if len(capture) != 1 or not capture[0]["eligible"] or capture[0]["hash_calls"] != expected_hashes:
            raise ValueError(f"Unexpected capture path for {row['sample']}: {capture}")
    header = "| Sample | Save client s | Save server s | Capture s | v13 hash calls | Hash s | Save peak RSS MiB |"
    table = [header, "|---|---:|---:|---:|---:|---:|---:|"]
    for row in samples:
        save = row["save"]
        captured, = row["capture"]
        table.append(f"| {row['sample']} | {save['client_wall_s']:.3f} | {save['server']['service_wall_s']:.3f}"
                     f" | {captured['capture_s']:.3f} | {captured['hash_calls']} | {captured['hash_s']:.3f}"
                     f" | {save['peak_rss_kib'] / 1024:.1f} |")
    baseline, candidate = [statistics.median(
        s["save"]["client_wall_s"] for s in samples if s["sample"].endswith(label)
    ) for label in ("baseline", "candidate")]
    table.append("")
    table.append(f"Save wall s, mean of two per arm: {baseline:.3f} → {candidate:.3f}.")
    table.append(f"Saved history SHA-256: `{ref['history']['history_sha256']}`.")
    report = "\n".join(table) + "\n"
    print(report, flush=True)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        summary.write(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "measure", "report"))
    parser.add_argument("source", type=Path)
    parser.add_argument("output", nargs="?", type=Path)
    args = parser.parse_args()
    if args.command == "report":
        summarize(args.source)
        return
    if args.output is None:
        parser.error("output is required for prepare and measure")
    command = prepare if args.command == "prepare" else measure
    command(args.source, args.output)


if __name__ == "__main__":
    main()
