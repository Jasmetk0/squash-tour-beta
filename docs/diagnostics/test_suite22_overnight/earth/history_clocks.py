"""Reproduce all 12 timestamps and full target history bytes outside pytest.

The temporary extraction contains synthetic metadata, never a career payload.
Only the final observation with hashes and clock values should be retained.
No original comparison is relaxed or accepted by this diagnostic.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sqlite3
from contextlib import closing
from copy import deepcopy
from pathlib import Path

from branch_draws import private_seed
from compare import ARMS, calls
from measure import FIFA
from response_bodies import FIELDS, history_facts
from save_clocks import PATHS, SAVES, bounds
from starlette.responses import JSONResponse

from beta_engine.api.schemas import SavedRevisionHistoryPageResponse
from scripts.profile_native_week_ab import digest, file_sha, git, require, write

OWNER = "a2"
PIN = "642e209574408af660c8c44713e6e6133812aad9"
TRIAL = "673ee8a950fe8da3b01de5cf6e1dff606ac16293"
# The initial Run, two package Saves and fork have no full direct Save response.
ADDITIONAL = {
    1: "initial_run_creation",
    5: "run_package_state",
    8: "run_package_state",
    39: "branch_fork_materialized",
}
ORDERED = sorted({**SAVES, **ADDITIONAL}.items())
MISSING = [i for i, (index, _) in enumerate(ORDERED) if index in ADDITIONAL]
SENTINEL = "__CLOCK_STUDY_{}__"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def history(backup):
    with closing(
        sqlite3.connect(backup.as_uri() + "?mode=ro&immutable=1", uri=True)
    ) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "SELECT s.run_id,s.revision_id,s.branch_id AS revision_branch_id,s.sequence,"
            "s.parent_revision_id,s.kind,s.payload_schema_version,s.content_hash_algorithm,"
            "s.content_hash,s.change_summary_json,s.created_at FROM branch_saved_revisions AS s "
            "JOIN run_branches AS b ON b.branch_id=s.branch_id AND b.run_id=s.run_id "
            "ORDER BY b.forked_from_branch_id IS NOT NULL,s.sequence"
        ).fetchall()
    (run_id,) = {r["run_id"] for r in rows}
    branch = rows[-1]["revision_branch_id"]
    head = rows[-1]["revision_id"]
    entries = []
    for row, (_, kind) in zip(rows, ORDERED, strict=True):
        fields = dict(row)
        require(
            fields.pop("run_id") == run_id and fields["kind"] == kind, "Wrong history"
        )
        fields.update(
            change_summary=json.loads(fields.pop("change_summary_json")),
            is_shared_revision=fields["revision_branch_id"] != branch,
            is_branch_head=fields["revision_id"] == head,
        )
        entries.append(fields)
    response = SavedRevisionHistoryPageResponse(
        run_id=run_id,
        branch_id=branch,
        saved_head_revision_id=head,
        saved_revisions=entries,
        total_count=len(entries),
        has_more_older=False,
        next_before_sequence=None,
    )
    return response.model_dump(mode="json")


def verify(body, request):
    stable, rows, length = history_facts(body)
    require(length == request["saved_count"] == 12, "Incomplete history")
    require(stable == request["response_sha256"], "Different non-clock fields")
    require(rows == request["saved_rows_sha256"], "Different observed row digest")
    wire = JSONResponse(body).body
    require(
        len(wire) == request["bytes"] and sha(wire) == request["wire_sha256"],
        "Different wire bytes",
    )


def extract(root, private):
    directory = root / "fifa-a2"
    run = read(directory / "report.json")
    require(
        git("rev-parse", "HEAD") == run["metadata"]["commit"] == PIN
        and not git("status", "--porcelain"),
        "Wrong checkout",
    )
    require(run["node"] == FIFA and run["passed"] and run["fixed_ids"], "Wrong source")
    require(
        private.parent.resolve(strict=True) == root.resolve(strict=True)
        and not root.stat().st_mode & 0o077,
        "Use the private root",
    )
    value = run["seed_sha256"]
    path = private_seed(directory, value)
    body = history(path)
    verify(body, calls(run)[55])
    private_seed(directory, value)
    write(private, {"seed_sha256": value, "history": body})


def with_times(body, values):
    changed = deepcopy(body)
    for entry, value in zip(changed["saved_revisions"], values, strict=True):
        entry["created_at"] = value
    return changed


def sequences(body, indexes):
    # The original capture hashed the sorted seven-column SQL tuples using
    # compact JSON. Timestamp markers partition the byte stream for prefix reuse.
    facts = []
    for i, entry in enumerate(body["saved_revisions"]):
        row = [entry[k] for k in FIELDS]
        if i in indexes:
            row[-1] = SENTINEL.format(i)
        facts.append(row)
    data = json.dumps(
        sorted(facts),
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()
    parts = re.split(rb"__CLOCK_STUDY_([0-9]+)__", data)
    order = list(map(int, parts[1::2]))
    require(sorted(order) == sorted(indexes), "Unexpected clock marker")
    return parts[0], list(zip(order, parts[2::2], strict=True))


def matching(prefix, choices, expected, path):
    """Enumerate timestamps in the observed bounds, preserving every other byte."""
    current, *rest = choices
    for moment, chunk in current:
        state = prefix.copy()
        state.update(chunk)
        if rest:
            yield from matching(state, rest, expected, (*path, moment))
        elif state.digest() == expected:
            yield (*path, moment)


def infer(body, intervals, observed):
    prefix, blocks = sequences(body, MISSING)
    choices = [[(t, t.encode() + tail) for t in intervals[i]] for i, tail in blocks]
    count = math.prod(map(len, choices))
    require(0 < count <= 100_000_000, "Clock search too large for this diagnostic")
    matches = list(
        matching(hashlib.sha256(prefix), choices, bytes.fromhex(observed), ())
    )
    require(len(matches) == 1, "Expected unique observed history clocks")
    return count, {row: t for (row, _), t in zip(blocks, matches[0], strict=True)}


def sql_times(proof, body):
    rows = proof["history_clocks"]
    require(
        [r["revision_id_sha256"] for r in rows]
        == [digest(e["revision_id"]) for e in body["saved_revisions"]],
        "Unrelated history",
    )
    return [r["created_at"] for r in rows]


def verify_early(direct, partial):
    for i, moment in enumerate(partial):
        if i not in MISSING:
            require(direct[i] == moment, "Direct Save timestamp differs from history")


def recover(run, body, arm, proof, known):
    requests = calls(run)
    request = requests[55]
    intervals = [bounds(run, requests[index]) for index, _ in ORDERED]
    direct = {
        r["index"]: r["observations"][arm]["unique_match"][PATHS[0]]
        for r in proof["saves"]
    }
    times = [direct.get(index) for index, _ in ORDERED]
    count = 0
    if known:
        sql = sql_times(known, body)
        verify_early(sql, times)
        times = sql
    else:
        count, estimates = infer(
            with_times(body, times), intervals, request["saved_rows_sha256"]
        )
        for i, t in estimates.items():
            times[i] = t
    require(
        all(moment in scope for moment, scope in zip(times, intervals, strict=True)),
        "Outside observed interval",
    )
    verify(with_times(body, times), request)
    return {
        "source": "direct_sql" if known else "inferred",
        "inferred_four_clock_combinations_examined": count,
        "utc_bounds": [[group[0], group[-1]] for group in intervals],
        "created_at": times,
        "bytes": request["bytes"],
        "wire_sha256": request["wire_sha256"],
        "saved_rows_sha256": request["saved_rows_sha256"],
        "stable_history_sha256": request["response_sha256"],
    }


def damages(body, entry):
    changes = {
        "timestamp": lambda b: b["saved_revisions"][1].update(
            created_at="2000-01-01 00:00:00"
        ),
        "page": lambda b: b.update(has_more_older=True),
        "head": lambda b: b["saved_revisions"][-1].update(is_branch_head=False),
        "summary": lambda b: b["saved_revisions"][0].update(
            change_summary={"other": "value"}
        ),
    }
    reasons = {}
    for name, change in changes.items():
        copy = deepcopy(body)
        change(copy)
        try:
            verify(copy, entry)
        except ValueError as exc:
            reasons[name] = str(exc)
        else:
            raise ValueError(f"Accepted changed {name}")
    return reasons


def verify_source(report, arm, owners):
    pin = TRIAL if arm.startswith("b") else PIN
    require(
        report["node"] == FIFA
        and report["passed"]
        and report["fixed_ids"]
        and report["sampling"] == (arm == "sample")
        and report["metadata"]["commit"] == pin,
        "Wrong test",
    )
    if arm in owners:
        owner = owners[arm]
        require(
            report["seed_sha256"] == owner["seed_sha256"]
            and owner["commit"] == pin
            and owner["owner"] == arm,
            "Wrong backup",
        )


def summarize(root, private, output, sample):
    require(
        git("rev-parse", "HEAD") == PIN and not git("status", "--porcelain"),
        "Wrong checkout",
    )
    data = read(private)
    body = data["history"]
    owners = {arm: read(root / f"clocks-{arm}.json") for arm in ("b2", "a2")}
    proof = read(root / "clocks-sample.json") if sample else owners[OWNER]
    require(
        proof["owner"] == OWNER and proof["seed_sha256"] == data["seed_sha256"],
        "Unexpected clock source",
    )
    labels = (*ARMS, "sample") if sample else ARMS
    result = {}
    for arm in labels:
        report = read(root / f"fifa-{arm}/report.json")
        verify_source(report, arm, owners)
        if arm == OWNER:
            require(
                data["seed_sha256"] == report["seed_sha256"], "Wrong private history"
            )
            verify(body, calls(report)[55])
            rejections = damages(body, calls(report)[55])
        result[arm] = recover(report, body, arm, proof, owners.get(arm))
        print(f"Reproduced 12 history clocks and raw bytes for {arm}", flush=True)
    write(
        output,
        {
            "driver_sha256": file_sha(Path(__file__)),
            "accepted_for_paired_comparison": False,
            "owner": OWNER,
            "seed_sha256": data["seed_sha256"],
            "response_index": 55,
            "source_request_indices": [i for i, _ in ORDERED],
            "additional_indices": list(ADDITIONAL),
            "runs": result,
            "rejected": rejections,
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("extract", "report"))
    parser.add_argument("root", type=Path)
    parser.add_argument("private", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--include-sample", action="store_true")
    args = parser.parse_args()
    if args.action == "extract":
        extract(args.root, args.private)
    else:
        require(args.output is not None, "Specify --output")
        summarize(args.root, args.private, args.output, args.include_sample)
