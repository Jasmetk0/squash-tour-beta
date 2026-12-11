"""Paired native Save benchmark for reusing an existing ASCII proof encoding."""

import argparse
import json
import os
import statistics
import sys
import time
from pathlib import Path
from unittest.mock import patch

from scripts import repro_w16_draw_save as repro


def run(fixture_dir, out, arm):
    from beta_engine.infrastructure.db import repositories

    fixture = json.loads((fixture_dir / "fixture.json").read_text(encoding="utf-8"))
    out.mkdir()
    work = out / "work.sqlite"
    repro.copy_input(fixture_dir / "input.sqlite", fixture["sha256"], work)
    repro.install_request_log(setup_timeout=300)
    repro.deterministic_ids("working-save-encoding-ab-512")
    timings = []
    eligible = []
    original = repositories._to_json

    def track_writer(value):
        if (sys._getframe(1).f_code.co_name == "save_viewer_branch_selection_atomically"
                and isinstance(value, dict) and {"content", "run", "branch"} <= value.keys()):
            started = time.perf_counter()
            result = original(value)
            timings.append(time.perf_counter() - started)
            return result
        return original(value)

    def track_candidate(head, value):
        key, text = candidate_proof(head, value)
        eligible.append(text is not None)
        return key, text

    candidate_proof = getattr(repositories, "_working_proof_and_saved_json", None)
    if (arm == "candidate") != (candidate_proof is not None):
        raise ValueError("Wrong production code checked out")
    recorder = repro.ServerSave("timing", out)
    with repro.start(work) as server, patch.object(repositories, "_to_json", track_writer):
        if candidate_proof is None:
            save, _ = repro.do_save(server, work, recorder)
        else:
            with patch.object(repositories, "_working_proof_and_saved_json", track_candidate):
                save, _ = repro.do_save(server, work, recorder)
    history = repro.history(work)
    if save["http_status"] != 201 or history["revision_count"] != fixture["before"]["revision_count"] + 1:
        raise ValueError("The live Save did not publish exactly one new revision")
    expected_counts = (0, 1) if arm == "candidate" and eligible == [True] else (1,)
    if len(timings) not in expected_counts:
        raise ValueError(f"Unexpected number of complete writer encodings: {timings}")
    if arm == "candidate" and len(eligible) != 1:
        raise ValueError(f"Expected one live proof candidate: {eligible}")
    result = {"arm": arm, "head": repro.environment_record(Path.cwd())["head"],
              "sample": out.name, "fixture_sha256": fixture["sha256"], "eligible": eligible,
              "history": history, "save": save, "writer_encodings_s": timings}
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("SAVE_ENCODING_SAMPLE", json.dumps(result, sort_keys=True), flush=True)
    work.unlink()


def report(out):
    rows = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(out.glob("*/result.json"))]
    if [row["arm"] for row in rows] != ["baseline", "candidate", "candidate", "baseline"]:
        raise ValueError("Missing or unordered paired samples")
    if any(row["head"] != {"baseline": "048a4f50b0675b8a787eb81ef106f70e6cc9b389", "candidate": "5245330e7244fed68d7b5e4c2ea6e66834ed43e5"}[row["arm"]] for row in rows):
        raise ValueError("Unexpected checkout")
    if len({row["fixture_sha256"] for row in rows}) != 1 or any(row["history"] != rows[0]["history"] for row in rows):
        raise ValueError("The identical inputs did not generate identical Saved contents and audit")
    summary = {
        label: {
            "mean_save_s": statistics.mean(row["save"]["client_wall_s"] for row in rows if row["arm"] == label),
            "writer_encodings_s": [row["writer_encodings_s"] for row in rows if row["arm"] == label],
            "reusable_saved_json": [row["eligible"] for row in rows if row["arm"] == label],
        } for label in ("baseline", "candidate")
    }
    summary["history_sha256"] = rows[0]["history"]["history_sha256"]
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
        handle.write("```json\n" + json.dumps(summary, indent=2) + "\n```\n")
    print("SAVE_ENCODING_ABBA", json.dumps(summary, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "report"))
    parser.add_argument("source", type=Path)
    parser.add_argument("output", nargs="?", type=Path)
    parser.add_argument("arm", nargs="?", choices=("baseline", "candidate"))
    args = parser.parse_args()
    if args.command == "report":
        report(args.source)
    else:
        if args.output is None or args.arm is None:
            parser.error("output and arm are required for an individual run")
        run(args.source, args.output, args.arm)


if __name__ == "__main__":
    main()
