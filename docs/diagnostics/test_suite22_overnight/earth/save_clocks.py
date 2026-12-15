"""Explain differing Save digests on sealed synthetic FIFA backups, outside pytest.

Every original byte and digest stays in the evidence. Use the two immutable
SQLite backups to reproduce full response bytes. For another process whose
temporary database is gone, record whether exactly one pair of SQLite
CURRENT_TIMESTAMP values inside its own observed time bounds reproduces
its full original response. Inference cannot turn a rejected ABBA run into
an accepted benchmark.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sqlite3
from contextlib import closing
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from branch_draws import private_seed
from compare import ARMS, calls
from starlette.responses import JSONResponse

from beta_engine.infrastructure.db.repositories import (
    BranchRevisionAuditEventRecord,
    BranchSavedRevisionRecord,
    ViewerBranchSaveResult,
    ViewerBranchWorkingDraftRecord,
)
from scripts.profile_native_week_ab import digest, file_sha, git, require, write

SAVES = {
    15: "initial_world",
    19: "ranking_preparation",
    24: "authoritative_simulation",
    28: "ranking_preparation",
    33: "ranking_preparation",
    44: "authoritative_simulation",
    48: "ranking_preparation",
    53: "ranking_preparation",
}
PATHS = ("/saved_revision/created_at", "/audit_event/created_at")
MARKERS = ("__OBSERVED_REVISION_CLOCK__", "__OBSERVED_AUDIT_CLOCK__")
STUB = {"__SEALED_DATABASE_JSON__": True}
SQL_TIME = "%Y-%m-%d %H:%M:%S"


def save_result(saved, event):
    """Use the repository response types, replaying the post-Save clean draft."""
    render = json.loads(event["payload_json"])
    require(
        render["base_saved_revision_id"] == saved["parent_revision_id"],
        "Wrong audit parent",
    )
    require(event["saved_revision_id"] == saved["revision_id"], "Wrong audit target")
    require(
        event["run_id"] == saved["run_id"] and event["branch_id"] == saved["branch_id"],
        "Mixed owners",
    )
    viewer = render["viewer_branch_id"]
    revision = BranchSavedRevisionRecord(
        **{
            k: saved[k]
            for k in (
                "revision_id",
                "run_id",
                "branch_id",
                "sequence",
                "parent_revision_id",
                "kind",
                "payload_schema_version",
                "content_hash_algorithm",
                "content_hash",
            )
        },
        payload=STUB,
        change_summary=json.loads(saved["change_summary_json"]),
        created_at=MARKERS[0],
    )
    audit = BranchRevisionAuditEventRecord(
        **{
            k: event[k]
            for k in (
                "audit_event_id",
                "run_id",
                "branch_id",
                "saved_revision_id",
                "event_kind",
            )
        },
        payload=render,
        created_at=MARKERS[1],
    )
    draft = ViewerBranchWorkingDraftRecord(
        run_id=saved["run_id"],
        branch_id=saved["branch_id"],
        draft_id=render["draft_id"],
        base_saved_revision_id=saved["revision_id"],
        saved_viewer_branch_id=viewer,
        proposed_viewer_branch_id=viewer,
        current_viewer_branch_id=viewer,
        status="clean",
        change_count=0,
        draft_version=render["saved_draft_version"] + 1,
    )
    return ViewerBranchSaveResult(
        run_id=saved["run_id"],
        branch_id=saved["branch_id"],
        previous_viewer_branch_id=render["previous_viewer_branch_id"],
        viewer_branch_id=viewer,
        saved_revision=revision,
        working_draft=draft,
        audit_event=audit,
    )


def render_template(saved, event):
    response = JSONResponse(asdict(save_result(saved, event))).body
    prefix, end = response.split(MARKERS[0].encode())
    middle, suffix = end.split(MARKERS[1].encode())
    start, before_clock = prefix.split(JSONResponse(STUB).body)
    # JSON-native payloads can be rendered once without duplicating a 66 MB
    # object tree inside dataclasses.asdict. Exact wire SHA-256 is compulsory.
    payload = JSONResponse(json.loads(saved["payload_json"])).body
    first = hashlib.sha256(start)
    first.update(payload)
    first.update(before_clock)
    length = len(start) + len(payload) + len(before_clock)
    return first, length, middle, suffix


def body(template, revision_time, audit_time):
    prefix, length, middle, suffix = template
    output = prefix.copy()
    tail = revision_time.encode() + middle + audit_time.encode() + suffix
    output.update(tail)
    return output.hexdigest(), length + len(tail)


def bounds(report, entry):
    """Use sequential HTTP durations only. All other work widens the interval."""
    rows = report["requests"]
    index = next(i for i, row in enumerate(rows) if row is entry)
    started = datetime.fromisoformat(report["telemetry"]["started_at"]).timestamp()
    low = started + sum(row["wall_s"] for row in rows[:index])
    high = started + report["wall_s"] - sum(row["wall_s"] for row in rows[index + 1 :])
    require(0 < high - low < 300, "Out-of-range request")
    return [
        datetime.fromtimestamp(t, UTC).strftime(SQL_TIME)
        for t in range(math.floor(low), math.floor(high) + 1)
    ]


def clocks(template, report, index):
    row = calls(report)[index]
    seconds = bounds(report, row)
    matches = [
        [a, b]
        for a in seconds
        for b in seconds
        if body(template, a, b) == (row["wire_sha256"], row["bytes"])
    ]
    require(len(matches) == 1, f"No unique full response for {index}")
    return {
        "utc_bounds_seconds": [seconds[0], seconds[-1]],
        "checked_pairs": len(seconds) ** 2,
        "unique_match": dict(zip(PATHS, matches[0], strict=True)),
        "wire_sha256": row["wire_sha256"],
        "bytes": row["bytes"],
    }


def item(saved, event, owner, arms, index):
    require(saved["kind"] == SAVES[index], "Unexpected kind")
    template = render_template(saved, event)
    expected = body(template, saved["created_at"], event["created_at"])
    raw = calls(arms[owner])[index]
    require(
        expected == (raw["wire_sha256"], raw["bytes"]),
        f"Physical clock replay differs at {index}",
    )
    prefix, length, middle, suffix = template
    observations = {key: clocks(template, r, index) for key, r in arms.items()}
    direct = dict(zip(PATHS, (saved["created_at"], event["created_at"]), strict=True))
    require(
        observations[owner]["unique_match"] == direct, "Inconsistent clock inference"
    )
    return {
        "index": index,
        "path": raw["path"],
        "kind": saved["kind"],
        "content_hash": saved["content_hash"],
        "segments": [
            {"bytes": length, "sha256": prefix.hexdigest()},
            *[
                {"bytes": len(v), "sha256": hashlib.sha256(v).hexdigest()}
                for v in (middle, suffix)
            ],
        ],
        "observations": observations,
        "observed_in_sqlite": direct,
    }


def check_database(db, owner, arms):
    db.execute("PRAGMA query_only=ON")
    db.row_factory = sqlite3.Row
    rows = db.execute(
        "SELECT s.* FROM branch_saved_revisions AS s JOIN run_branches AS b "
        "ON s.run_id=b.run_id AND s.branch_id=b.branch_id "
        "WHERE s.kind IN ('initial_world','ranking_preparation','authoritative_simulation') "
        "ORDER BY b.forked_from_branch_id IS NOT NULL,s.sequence"
    )
    items = []
    for index, saved in zip(SAVES, rows, strict=True):
        (audit,) = db.execute(
            "SELECT * FROM branch_revision_audit_events WHERE saved_revision_id=?",
            (saved["revision_id"],),
        )
        items.append(item(saved, audit, owner, arms, index))
        print(
            "Reproduced full Save", index, saved["kind"], len(arms), "runs", flush=True
        )
    return items


def history(db, report):
    rows = db.execute(
        "SELECT s.revision_id,s.branch_id,s.sequence,s.parent_revision_id,s.kind,"
        "s.content_hash,s.created_at FROM branch_saved_revisions AS s "
        "JOIN run_branches AS b ON b.branch_id=s.branch_id AND b.run_id=s.run_id "
        "ORDER BY b.forked_from_branch_id IS NOT NULL,s.sequence"
    )
    facts = [tuple(row) for row in rows]
    capture = calls(report)[55]
    require(len(facts) == capture["saved_count"] == 12, "Wrong history length")
    require(digest(sorted(facts)) == capture["saved_rows_sha256"], "Wrong history")
    return [
        {"revision_id_sha256": digest(row[0]), "created_at": row[-1]} for row in facts
    ]


def inspect(root, owner, output, include_sample=False):
    keys = ARMS[: ARMS.index(owner) + 1]
    if include_sample:
        require(owner == "a2", "Use the A2 backup for the separate sample")
        keys = (*keys, "sample")
    arms = {
        k: json.loads((root / f"fifa-{k}/report.json").read_text(encoding="utf-8"))
        for k in keys
    }
    source = arms[owner]
    pin = source["metadata"]["commit"]
    require(
        git("rev-parse", "HEAD") == pin and not git("status", "--porcelain"),
        "Wrong checkout",
    )
    require(
        all(r["passed"] and r["tables"] == source["tables"] for r in arms.values()),
        "Different table inputs",
    )
    sha = source["seed_sha256"]
    backup = root / f"fifa-{owner}"
    path = private_seed(backup, sha)
    with closing(
        sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
    ) as db:
        items = check_database(db, owner, arms)
        known_history = history(db, source)
    private_seed(backup, sha)
    write(
        output,
        {
            "accepted_for_paired_comparison": False,
            "owner": owner,
            "commit": pin,
            "driver_sha256": file_sha(Path(__file__)),
            "seed_sha256": sha,
            "history_clocks": known_history,
            "saves": items,
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("owner", choices=("b2", "a2"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--include-sample", action="store_true")
    args = parser.parse_args()
    inspect(args.root, args.owner, args.output, args.include_sample)
