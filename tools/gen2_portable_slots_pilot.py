"""Paired portable-slot benchmark on a real, identically prepared Saved source."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter

from tests.api.test_calendar_global_slots import copy_database, ready
from tests.api.test_calendar_tour_flow import command, inspect
from tests.api.test_gen2_internal import TOUR, call, invoke, serve
from tests.api.test_saved_revision_history_api import ApiServer


def measure_request(metrics, label, method, url, expected, body=None):
    started = perf_counter()
    result = call(method, url, expected, body)
    metrics[label] = perf_counter() - started
    return result


def sporting_view(view):
    return {
        key: view[key]
        for key in ("checkpoint_fingerprint", "next_slot", "edition_evidence")
    }


def run_sequence(database, engine):
    options = ("--engine", "gen1") if engine == "gen1" else ("--run", "run", "--branch", "branch")
    metrics = {}
    evidence = []
    overall = perf_counter()
    for segment, commands in enumerate((("next-match",), ("next-slot", "next-slot")), start=1):
        boot = perf_counter()
        with serve(database, *options) as (base, _):
            metrics[f"segment_{segment}_startup"] = perf_counter() - boot
            url = base + TOUR
            view = measure_request(metrics, f"segment_{segment}_initial_inspect", "GET", url, 200)
            assert view["saved"]
            if segment == 2:
                assert sporting_view(view) == post_save
                assert view["next_slot"]["remaining"] == 3
            for index, action in enumerate(commands, start=1):
                name = f"segment_{segment}_command_{index}"
                preview_input = command(view, action, name=name)
                preview = measure_request(metrics, f"{name}_preview", "POST", url + "/preview", 200, preview_input)
                execute_input = {
                    "command": preview_input, "expected_preview_fingerprint": preview["preview_fingerprint"],
                    "explicit_confirmation": True,
                }
                measure_request(metrics, f"{name}_stale", "POST", url + "/execute", 409,
                                {**execute_input, "expected_preview_fingerprint": "0" * 64})
                assert call("GET", url, 200) == view
                result = measure_request(metrics, f"{name}_execute", "POST", url + "/execute", 201, execute_input)
                assert call("POST", url + "/execute", 201, execute_input) == result
                draft = measure_request(metrics, f"{name}_draft_inspect", "GET", url, 200)
                assert not draft["saved"]
                save_input = {
                    "expected_draft_version": draft["draft_version"],
                    "expected_calendar_tour_fingerprint": draft["tour_fingerprint"],
                }
                receipt = measure_request(metrics, f"{name}_save", "POST", url + "/save", 201, save_input)
                view = measure_request(metrics, f"{name}_saved_inspect", "GET", url, 200)
                assert view["saved"] and view["saved_head_revision_id"] == receipt["saved_revision"]["revision_id"]
                assert view["checkpoint_fingerprint"] == draft["checkpoint_fingerprint"]
                post_save = sporting_view(view)
                evidence.append({
                    "completed": result["completed"],
                    "remaining": result["remaining"],
                    "selected_match_ids": result["impact"]["selected_match_ids"],
                    "view": post_save,
                })
    assert view["next_slot"] is None
    assert {eid: len(row["matches"]) for eid, row in view["edition_evidence"].items()} == {
        "parallel-a": 3, "parallel-b": 3,
    }
    metrics["end_to_end"] = perf_counter() - overall
    return metrics, evidence


def benchmark(root, pairs):
    source = root / "source.sqlite"
    prepare = perf_counter()
    with ApiServer(database_url=f"sqlite:///{source}") as admin:
        ready(admin)
        initial = inspect(admin)
        assert initial["saved"] and initial["next_slot"]["remaining"] == 4
    preparation = perf_counter() - prepare
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    rows = []
    for pair in range(pairs):
        engines = ("gen1", "gen2") if pair % 2 == 0 else ("gen2", "gen1")
        portable_evidence = {}
        for engine in engines:
            path = root / f"{pair}-{engine}.sqlite"
            begin = perf_counter()
            if engine == "gen1":
                copy_database(source, path)
            else:
                subprocess.run(invoke(
                    "migrate", source, path, "--run", "run", "--branch", "branch",
                    "--saved-head", initial["saved_head_revision_id"],
                ), check=True, timeout=120)
            materialize = perf_counter() - begin
            metrics, evidence = run_sequence(path, engine)
            portable_evidence[engine] = evidence
            rows.append({"pair": pair, "engine": engine, "materialize_seconds": materialize, **metrics})
        assert portable_evidence["gen1"] == portable_evidence["gen2"]
        assert hashlib.sha256(source.read_bytes()).hexdigest() == digest
    medians = {
        engine: {
            "portable_sequence_seconds": statistics.median(
                row["end_to_end"] for row in rows if row["engine"] == engine
            ),
            "including_materialization_seconds": statistics.median(
                row["end_to_end"] + row["materialize_seconds"] for row in rows if row["engine"] == engine
            ),
        }
        for engine in ("gen1", "gen2")
    }
    return {
        "schema_version": 1, "pairs": pairs, "stock_source_preparation_seconds": preparation,
        "medians": medians, "samples": rows,
        "sporting_state_and_results_equal": True, "source_unchanged": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pairs", type=int, default=2)
    args = parser.parse_args()
    if args.pairs < 1:
        parser.error("--pairs must be positive")
    with TemporaryDirectory(prefix="gen2-portable-slots-") as directory:
        report = benchmark(Path(directory), args.pairs)
    payload = json.dumps(report, indent=2)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(payload + "\n", encoding="utf-8")
    print("GEN2_PORTABLE_SLOTS " + json.dumps(report, separators=(",", ":")))


if __name__ == "__main__":
    main()
