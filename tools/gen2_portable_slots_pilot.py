"""Paired portable-slot benchmark on a real, identically prepared Saved source."""

from __future__ import annotations

import argparse
import hashlib
import json
from multiprocessing import get_context
from pathlib import Path
import statistics
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from beta_engine.experiment_gen2.internal import migrate
from tests.api.test_calendar_global_slots import copy_database, ready
from tests.api.test_calendar_tour_flow import command, inspect
from tests.api.test_gen2_internal import TOUR, call, serve
from tests.api.test_saved_revision_history_api import ApiServer


def measure_request(metrics, label, *request):
    started = perf_counter()
    result = call(*request)
    metrics[label] = perf_counter() - started
    return result


def sporting_view(view):
    return {
        key: view[key]
        for key in ("checkpoint_fingerprint", "next_slot", "edition_evidence")
    }


def apply_and_save(metrics, url, before, preview_input, receipts):
    name = preview_input["command_id"]
    preview = measure_request(metrics, f"{name}_preview", "POST", url + "/preview", 200, preview_input)
    execute_input = {
        "command": preview_input, "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    }
    measure_request(metrics, f"{name}_stale", "POST", url + "/execute", 409,
                    {**execute_input, "expected_preview_fingerprint": "0" * 64})
    assert call("GET", url, 200) == before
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
    receipts.append((execute_input, result))
    return view, result


def verify_cold_receipts(database, options, receipts, previous):
    metrics = {}
    started = perf_counter()
    with serve(database, *options) as (base, _):
        url = base + TOUR
        before = call("GET", url, 200)
        assert before["saved"] and before["saved_head_revision_id"] == previous["saved_head_revision_id"]
        assert sporting_view(before) == sporting_view(previous)
        assert before["state"]["rankings"] == previous["state"]["rankings"]
        assert len(receipts) == len({row[0]["command"]["command_id"] for row in receipts}) == 7
        for request, receipt in receipts:
            name = request["command"]["command_id"]
            assert measure_request(metrics, name + "_cold_receipt", "POST", url + "/execute", 201, request) == receipt
            changed = {**request, "command": {**request["command"], "seed": request["command"]["seed"] + 1}}
            measure_request(metrics, name + "_collision", "POST", url + "/execute", 409, changed)
        assert call("GET", url, 200) == before
    metrics["cold_replay_seconds"] = perf_counter() - started
    return metrics


def complete_ranked_week(database, options, receipts):
    metrics = {}
    started = perf_counter()
    with serve(database, *options) as (base, _):
        url = base + TOUR
        view = measure_request(metrics, "ranking_initial_inspect", "GET", url, 200)
        assert view["saved"] and view["next_slot"] is None
        for edition_id in ("parallel-a", "parallel-b"):
            request = command(view, "confirm-result", name=f"{edition_id}:confirm", edition_id=edition_id)
            view, _ = apply_and_save(metrics, url, view, request, receipts)
        signed_editions = view["edition_evidence"]
        request = command(view, "transition", name="publish-points")
        view, _ = apply_and_save(metrics, url, view, request, receipts)
        ranking = view["state"]["rankings"][-1]
        assert sorted(row["points"] for row in ranking["rows"]) == [30, 30, 30, 30, 60, 60, 100, 100]
        proof = {"checkpoint": view["checkpoint_fingerprint"], "ranking": ranking}
    with serve(database, *options) as (base, _):
        reopened = measure_request(metrics, "ranking_reopen_inspect", "GET", base + TOUR, 200)
        assert reopened["saved"]
        assert reopened["checkpoint_fingerprint"] == proof["checkpoint"]
        assert reopened["state"]["rankings"][-1] == ranking
        prior_week = reopened["state"]["week"]["week"]
        request = command(reopened, "transition", name="retain-published-points")
        final, _ = apply_and_save(metrics, base + TOUR, reopened, request, receipts)
        assert final["state"]["week"]["week"] == prior_week + 1
        assert final["state"]["rankings"][-2] == ranking
        assert final["edition_evidence"] == reopened["edition_evidence"]
        proof["second_week"] = {"ranking": final["state"]["rankings"][-1], **sporting_view(final)}
    metrics["ranking_section_seconds"] = perf_counter() - started
    metrics.update(verify_cold_receipts(database, options, receipts, final))
    # Retain the failed HTTP equality as an explicit, independently checked boundary.
    snapshot = proof["second_week"].pop("edition_evidence")
    if options[0] == "--engine":
        assert snapshot == signed_editions and len(snapshot) == 2
        proof["post_publication_ledger"] = snapshot
    else:
        assert snapshot == {} and view["edition_evidence"] == {}
        completed = subprocess.run(
            [sys.executable, "-m", "tools.phase2_check_closed", str(database)], text=True,
            check=True, stdout=subprocess.PIPE, timeout=100,
        )
        line, = [line for line in completed.stdout.splitlines() if line.startswith("CLOSED_EVIDENCE ")]
        closed = json.loads(line.split(" ", 1)[1])
        assert closed["head"] == final["saved_head_revision_id"]
        assert closed["checkpoint"] == final["checkpoint_fingerprint"]
        assert closed["rankings"] == [ranking, final["state"]["rankings"][-1]]
        assert closed["editions"] == signed_editions
        proof["post_publication_ledger"] = closed["editions"]
        print("COLD_ARCHIVE", json.dumps({
            "missing_live_editions": sorted(closed["editions"]),
            "ledger_matches": 6, "ledger_results": 8, "rankings": 2, "replay": 7,
        }), flush=True)
    return metrics, proof


def run_sequence(database, engine):
    options = ("--engine", "gen1") if engine == "gen1" else ("--run", "run", "--branch", "branch")
    metrics = {}
    evidence = []
    receipts = []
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
                view, result = apply_and_save(metrics, url, view, preview_input, receipts)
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
    ranking_metrics, proof = complete_ranked_week(database, options, receipts)
    metrics.update(ranking_metrics)
    evidence.append(proof)
    metrics["end_to_end"] = perf_counter() - overall
    return metrics, evidence


def migrate_isolated(source, destination, expected_head):
    # The migration changes Gen II runtime flags. Keep the runner and Gen I
    # environment isolated without constructing a command from a receipt.
    process = get_context("spawn").Process(
        target=migrate,
        args=(source, destination),
        kwargs={"run_id": "run", "branch_id": "branch", "expected_head": expected_head},
    )
    process.start()
    try:
        process.join(timeout=120)
        if process.is_alive():
            raise TimeoutError("Gen II migration exceeded 120 seconds")
        if process.exitcode != 0:
            raise RuntimeError(f"Gen II migration failed (exit {process.exitcode})")
    finally:
        if process.is_alive():
            process.kill()
            process.join()
        process.close()


def run_sample(source, path, engine, expected_head):
    started = perf_counter()
    if engine == "gen1":
        copy_database(source, path)
    else:
        migrate_isolated(source, path, expected_head)
    materialize = perf_counter() - started
    metrics, evidence = run_sequence(path, engine)
    return {"engine": engine, "materialize_seconds": materialize, **metrics}, evidence


def database_digest(path):
    with path.open("rb") as database:
        return hashlib.file_digest(database, "sha256").hexdigest()


def differences(left, right, path="root"):
    if left == right:
        return
    if isinstance(left, dict) and isinstance(right, dict):
        for key in sorted(left.keys() | right.keys()):
            yield from differences(left.get(key, "<left missing>"), right.get(key, "<right missing>"), f"{path}.{key}")
    elif isinstance(left, list) and isinstance(right, list) and len(left) == len(right):
        for index, (a, b) in enumerate(zip(left, right)):
            yield from differences(a, b, f"{path}[{index}]")
    else:
        yield path, str(left)[:120], str(right)[:120]


def run_pair(source, expected_head, pair, source_digest):
    engines = ("gen1", "gen2") if pair % 2 == 0 else ("gen2", "gen1")
    rows, evidence = [], []
    for engine in engines:
        path = source.parent / f"{pair}-{engine}.sqlite"
        sample, sporting_evidence = run_sample(source, path, engine, expected_head)
        assert database_digest(source) == source_digest
        rows.append({"pair": pair, **sample})
        evidence.append(sporting_evidence)
    if evidence[0] != evidence[1]:
        delta = list(differences(*evidence))
        print('UNMATCHED', len(delta), json.dumps(delta[:25]), flush=True)
    assert evidence[0] == evidence[1]
    return rows, evidence[0]


def engine_medians(rows, engine):
    samples = [row for row in rows if row["engine"] == engine]
    return {
        "portable_sequence_seconds": statistics.median(row["end_to_end"] for row in samples),
        "cold_replay_seconds": statistics.median(row["cold_replay_seconds"] for row in samples),
        "ranking_section_seconds": statistics.median(row["ranking_section_seconds"] for row in samples),
        "including_materialization_seconds": statistics.median(
            row["end_to_end"] + row["materialize_seconds"] for row in samples
        ),
    }


def benchmark(root, pairs):
    source = root / "source.sqlite"
    prepare = perf_counter()
    with ApiServer(database_url=f"sqlite:///{source}") as admin:
        ready(admin)
        initial = inspect(admin)
        assert initial["saved"] and initial["next_slot"]["remaining"] == 4
    preparation = perf_counter() - prepare
    digest = database_digest(source)
    rows = []
    reference = None
    for pair in range(pairs):
        samples, evidence = run_pair(source, initial["saved_head_revision_id"], pair, digest)
        if reference is None:
            reference = evidence
        if evidence != reference:
            delta = list(differences(reference, evidence))
            print('PAIR_DRIFT', len(delta), json.dumps(delta[:25]), flush=True)
        assert evidence == reference
        rows.extend(samples)
    proof = json.dumps(reference, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    medians = {engine: engine_medians(rows, engine) for engine in ("gen1", "gen2")}
    return {
        "schema_version": 1, "pairs": pairs, "stock_source_preparation_seconds": preparation,
        "source_sha256": digest, "sporting_evidence_sha256": hashlib.sha256(proof).hexdigest(),
        "medians": medians, "samples": rows,
        "direct_ledger_matches_gen1": True, "admin_edition_evidence_equal": False, "source_unchanged": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, default=2)
    args = parser.parse_args()
    if args.pairs < 1:
        parser.error("--pairs must be positive")
    with TemporaryDirectory(prefix="gen2-portable-slots-") as directory:
        report = benchmark(Path(directory), args.pairs)
    print("GEN2_PORTABLE_SLOTS " + json.dumps(report, separators=(",", ":")))


if __name__ == "__main__":
    main()
