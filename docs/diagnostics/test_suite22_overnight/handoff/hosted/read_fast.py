"""Recheck the original downloadable Fast CI artifacts using Python 3.11+.

Pass a directory containing RUN_ID/ARTIFACT_NAME.zip for each backend run.
No extraction, uploads, credentials, acceptance claims or result reuse.
"""

import argparse
import gzip
import hashlib
import io
import json
import math
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCK = "4602ae214a9ad7a72dc975767e064e9a8034f8b5b28780cb7a843ca9bed38b4f"


def require(condition, label):
    if not condition:
        raise ValueError(label)


def mapping(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "Duplicate JSON fields")
    return result


def finite(s):
    v = float(s)
    require(math.isfinite(v), "Invalid JSON number")
    return v


def parse(data):
    return json.loads(data, parse_constant=finite, parse_float=finite, object_pairs_hook=mapping)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pack(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def contents(folder, record, names):
    artifact_id, name, wanted, size = record
    path = folder / (name + ".zip")
    require(type(artifact_id) is int and path.stat().st_size == size <= 32_000_000, name)
    raw = path.read_bytes()
    require("sha256:" + digest(raw) == wanted, name)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        require(sorted(archive.namelist()) == sorted(names), name)
        require(all(item.file_size <= 12_000_000 for item in archive.infolist()), name)
        return {key: archive.read(key) for key in names}


def skip_phase(node, roster):
    require(node in roster, "Unrecognized skip")
    if node == roster[3]:
        return "setup", "windows_junction"
    return "call", "bounded_tmpfs"


def check_phases(phases, roster, version):
    first = phases[0]
    node = first["node_id"]
    skipped = [row for row in phases if row["outcome"] == "skipped"]
    expected = [("setup", "passed"), ("call", "passed"), ("teardown", "passed")]
    reason = None
    if skipped:
        phase, wanted = skip_phase(node, roster)
        expected = [(phase, "skipped"), ("teardown", "passed")]
        if phase == "call":
            expected.insert(0, ("setup", "passed"))
        reason = skipped[0].get("skip_reason")
        require(reason == (wanted if version == 2 else None), node)
    require([(r["phase"], r["outcome"]) for r in phases] == expected, node)
    require(all(row["xfail"] is False for row in phases), node)
    require(all(type(row["seconds"]) in (int, float) and row["seconds"] >= 0 for row in phases), node)
    return {r["phase"]: r["seconds"] for r in phases}, reason, bool(skipped)


def check_meta(meta, proof, partition, raw):
    ci = meta["ci"]
    require(ci["sha"] == proof["checkout"][0] and meta["pr_head_sha"] == proof["pin"], "Source")
    require(ci["run_id"] == str(proof["run"]) and ci["run_attempt"] == "1", "Run")
    require(ci["workflow"] == "Fast CI" and ci["event_name"] == "pull_request", "Event")
    execution = partition is not None
    require(ci["job"] == ("backend-critical-shards" if execution else "backend-preflight"), "Job")
    require(meta["mode"] == ("execution" if execution else "collection"), "Unexpected mode")
    require(meta["partition"] == partition and meta["partitions"] == 13, "Partition")
    require(meta["exit_code"] == 0 and meta["schema_version"] in (1, 2), "Phase status")
    if meta["schema_version"] == 2:
        require(meta["events_sha256"] == digest(raw), "Event stream")
        ids = meta["identity"]
        require(ids["checkout_sha"] == ci["sha"] and ids["pr_base_sha"] == proof["parents"][0], "Parents")
        require(ids["lock_sha256"] == LOCK and ids["optimization"] == 0, "Lock")


def observe(folder, artifact, proof, index):
    raw = contents(folder, artifact, ("summary.json", "events.jsonl"))
    meta = parse(raw["summary.json"])
    check_meta(meta, proof, index, raw["events.jsonl"])
    events = [parse(line) for line in raw["events.jsonl"].splitlines()]
    selections = [row["node_ids"] for row in events if row["kind"] == "selection"]
    require(len(selections) == 1, "Selection count")
    ids = selections[0]
    require(len(ids) == len(set(ids)) == meta["selected_cases"] > 0, "Incomplete selection")
    require(all(isinstance(node, str) and "::" in node for node in ids), "Node ID")
    phases = defaultdict(list)
    subtests = []
    for row in events:
        require(row["kind"] in {"selection", "phase", "fixture_setup", "subtest"}, "Unexpected telemetry")
        if row["kind"] == "phase":
            phases[row["node_id"]].append(row)
        if row["kind"] == "subtest":
            require(row["node_id"] in ids and row["outcome"] == "passed", "Subtest")
            require(row.get("xfail", False) is False, "Unexpected subtest result")
            subtests.append([ids.index(row["node_id"]), row.get("reviewed_input")])
    if index is None:
        require(not phases, "Collection ran tests")
    else:
        require(list(phases) == ids and meta["cases_with_teardown_report"] == len(ids), "Order")
        counts = Counter((s["phase"] + ":" + s["outcome"]) for v in phases.values() for s in v)
        require(dict(counts) == meta["phase_outcomes"], "Outcome totals")
        for stage in ("setup", "call", "teardown"):
            total = sum(s["seconds"] for v in phases.values() for s in v if s["phase"] == stage)
            require(math.isclose(total, meta["phase_seconds"][stage], abs_tol=1e-8), stage)
    detail = {
        key: meta[key]
        for key in (
            "schema_version", "python", "pytest", "os", "arch", "runner_image", "partition",
            "selected_cases", "collection_seconds", "test_process_wall_seconds",
        )
    }
    detail.update(events_sha256=digest(raw["events.jsonl"]), artifact_id=artifact[0], subtests=subtests)
    if meta["schema_version"] == 2:
        detail["identity"] = meta["identity"]
    return ids, phases, detail


def partition_rows(folder, spec, proof, index, roster, names, expected, job):
    ids, phases, detail = observe(folder, spec, proof, index)
    detail["job"] = job
    results, rows, skips = {}, [], []
    for node in ids:
        require(node in names, node)
        durations, reason, skipped = check_phases(phases[node], roster, detail["schema_version"])
        rows.append([names[node], durations["setup"], durations.get("call"), durations["teardown"]])
        results[node] = "skipped" if skipped else "passed"
        if skipped:
            skips.append([roster.index(node), skip_phase(node, roster)[0], reason])
    witnessed = [x for x in expected if x["shard"] == index]
    require(len(witnessed) == int(bool(skips)), "Skip shard")
    if skips:
        require(sorted(s[0] for s in skips) == sorted(witnessed[0]["skipped_node_indexes"]), "Log skips")
        require(detail["job"] == witnessed[0]["job"], "Skip witness job")
    detail.update(cases=rows, skips=skips)
    return detail, results


def replay(root, candidate, independent, roster):
    proof = candidate["fast"]
    run = proof["run"]
    folder = root / str(run)
    require(run == independent["workflow_run"], "Log run")
    require(proof["checkout"] == [independent["checkout"]], "Log checkout")
    artifacts = {a[1]: a for a in proof["artifacts"]}
    require(len(artifacts) == len(proof["artifacts"]) == 15, "Artifact count")
    receipt = contents(folder, artifacts["critical-results-attempt-1"], ("results.json",))["results.json"]
    require(digest(receipt) == independent["node_outcome_sha256"], "Result checksum")
    outcomes = parse(receipt)
    ids, _, collection = observe(folder, artifacts["pytest-collection-attempt-1"], proof, None)
    names = {node: i for i, node in enumerate(ids)}
    require(set(ids) == set(outcomes) and len(ids) == independent["distinct"], "Canonical collection")
    detail = next(r for r in candidate["observations"] if r["run"] == run)
    jobs = {j[1]: j[0] for j in detail["jobs"] if j[2] == "success"}
    union, shards = {}, []
    for index in range(13):
        job = jobs[f"Backend critical shard {index}"]
        spec = artifacts[f"pytest-shard-{index}-attempt-1"]
        part, finished = partition_rows(
            folder, spec, proof, index, roster, names, independent["skip_witnesses"], job
        )
        require(not union.keys() & finished.keys(), "Overlap")
        require(part.get("identity") == collection.get("identity"), "Identity changed")
        for key in ("python", "pytest", "os", "arch", "schema_version"):
            require(part[key] == collection[key], key)
        union.update(finished)
        shards.append(part)
    require(union == outcomes, "Execution differs")
    require({n for n, value in union.items() if value == "skipped"} == set(roster), "Missing skip")
    require(len(outcomes) - len(roster) == independent["passed"], "Pass count")
    return {
        "pr": candidate["pr"],
        "run": run,
        "checkout": proof["checkout"][0],
        "pin": proof["pin"],
        "outcomes_sha256": digest(receipt),
        "collection": collection,
        "nodes": ids,
        "shards": shards,
    }


def all_runs(root):
    independent = parse((HERE / "independent.json").read_bytes())["fast"]
    roster = independent["skip_observations"]["nodes"]
    require(len(roster) == len(set(roster)) == 5, "Expected skip roster")
    witnesses = {row["pr"]: row for row in independent["runs"] if "skip_witnesses" in row}
    costs = [parse(row) for row in (HERE / "cost.jsonl").read_bytes().splitlines()]
    result = []
    for entry in costs:
        if not entry["fast"]["shards"]:
            continue
        row = replay(root, entry, witnesses.pop(entry["pr"]), roster)
        print(row["pr"], row["run"], len(row["nodes"]), flush=True)
        result.append(row)
    require(len(result) == 16 and not witnesses and result[0]["pr"] == 2192, "Incomplete replay")
    catalog = list(dict.fromkeys(n for row in result for n in row["nodes"]))
    index = {n: i for i, n in enumerate(catalog)}
    for row in result:
        row["nodes"] = [index[n] for n in row["nodes"]]
    return {
        "catalog": catalog,
        "skipped": roster,
        "case_columns": ["index_in_run_nodes", "setup_s", "call_s_or_null", "teardown_s"],
        "subtest_columns": ["index_in_shard_cases", "reviewed_input_or_null_in_v1"],
        "skip_columns": ["index_in_skipped", "phase", "reason_or_null_in_v1"],
        "runs": result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_directory", type=Path)
    parser.add_argument("--save", type=Path, help="Write an exclusive new compressed readback")
    args = parser.parse_args()
    result = all_runs(args.archive_directory)
    if args.save:
        with args.save.open("xb") as out:
            out.write(gzip.compress(pack(result).encode(), compresslevel=6, mtime=0))
    else:
        stored = parse(gzip.decompress((HERE / "fast-replay.json.gz").read_bytes()))
        require(pack(stored) == pack(result), "Readback mismatch")
    print("Validated 16 original collections and 208 disjoint shards from 240 ZIPs")


if __name__ == "__main__":
    main()
