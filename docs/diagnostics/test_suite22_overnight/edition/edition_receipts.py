"""Bind the trace to revision kinds, content identities and published rankings."""

import argparse
import gzip
import json
import sqlite3
from contextlib import closing
from hashlib import sha256
from pathlib import Path

from edition_checks import PLAN, PLAY, digest, equal, receipts

FIELDS = (
    "run_id",
    "branch_id",
    "sequence",
    "parent_revision_id",
    "revision_id",
    "kind",
)
PROOF = (
    "expected_checkpoint_fingerprint",
    "expected_tour_fingerprint",
    "expected_saved_head",
)


def stock_envelope(db, rid):
    from beta_engine.domain.run_revisions import saved_revision_content_hash
    from beta_engine.infrastructure.db.saved_v2_store import read_payload

    row = db.execute(
        "SELECT * FROM branch_saved_revisions WHERE revision_id=?", (rid,)
    ).fetchone()
    revision = {key: row[key] for key in FIELDS}
    payload = json.loads(read_payload(db, "run", row["payload_json"]))
    calculated = saved_revision_content_hash(
        **revision,
        payload_schema_version=row["payload_schema_version"],
        change_summary=json.loads(row["change_summary_json"]),
        payload=payload,
    )
    equal([row["content_hash"], row["content_hash_algorithm"]], [calculated, "sha256"])
    return (
        revision,
        calculated,
        payload["content"]["calendar_player_sporting_checkpoint"]["fingerprint"],
    )


def l5_header(db, rid):
    row = db.execute(
        "SELECT * FROM l5_revisions WHERE revision_id=?", (rid,)
    ).fetchone()
    header = json.loads(row["header"])
    calculated = sha256(row["header"]).hexdigest()
    equal(calculated, row["root"])
    equal(
        [row["sequence"], row["branch_id"]], [header["sequence"], header["branch_id"]]
    )
    (parent,) = db.execute(
        "SELECT root FROM l5_revisions WHERE revision_id=?",
        (header["parent_revision_id"],),
    ).fetchone()
    equal(header["parent_root"], parent)
    return (
        {key: header[key] for key in FIELDS},
        calculated,
        header["checkpoint_fingerprint"],
    )


def bind(saved, db_info, algorithm, view):
    actual, calculated, checkpoint = db_info
    equal(actual["kind"], "calendar_tour_authority")
    equal({k: saved[k] for k in FIELDS}, actual)
    equal(
        [saved["content_hash"], saved["content_hash_algorithm"]],
        [calculated, algorithm],
    )
    equal(view["checkpoint_fingerprint"], checkpoint)


def ranking_order(previous, current):
    """At equal points every counted profile and result age is the same here."""
    prior = {p["player_id"]: p["rank"] for p in previous}
    points = {p["player_id"]: p["points"] for p in current}
    assert len(points) == len(prior) == 8 and points.keys() == prior.keys()
    equal(sorted(prior.values()), list(range(1, 9)))
    order = sorted(points, key=lambda pid: (-points[pid], prior[pid]))
    equal([p["player_id"] for p in current], order)
    return prior


def check(work, label, filename, arm):
    stock = label == "stock"
    read = stock_envelope if stock else l5_header
    algorithm = "sha256" if stock else "g2.l5"
    stages = ["play"] if label == "control" else ["plan", "play"]
    hashes, checked, negative = {}, [], 0
    with closing(
        sqlite3.connect((work / filename).resolve().as_uri() + "?mode=ro", uri=True)
    ) as db:
        db.row_factory = sqlite3.Row
        for stage in stages:
            with gzip.open(work / f"{stage}-{label}.json.gz", "rt") as f:
                rows = json.load(f)
            trace = receipts(stage, rows)
            equal(trace["decoded_sha256"], arm["http"][stage]["decoded_sha256"])
            intent = []
            for i, (_, route, _, request, response) in enumerate(rows):
                if route == "/preview":
                    intent.append({k: v for k, v in request.items() if k not in PROOF})
                if route == "/save":
                    view = rows[i + 1][4]
                    saved = response["saved_revision"]
                    info = read(db, saved["revision_id"])
                    bind(saved, info, algorithm, view)
                    checked.append(saved["content_hash"])
                    for wrong in (
                        dict(saved, kind="other"),
                        dict(saved, content_hash="x"),
                    ):
                        try:
                            bind(wrong, info, algorithm, view)
                        except AssertionError:
                            negative += 1
                        else:
                            raise AssertionError("Altered Save passed")
            equal(
                [row["command_id"] for row in intent], PLAY if stage == "play" else PLAN
            )
            hashes[stage] = digest(intent)
        before = trace["start"]["state"]["rankings"][-1]["rows"]
        final = trace["after"][PLAY[-1]]["state"]["rankings"][-1]["rows"]
        prior = ranking_order(before, final)
    expected = 5 if label == "control" else 12
    equal(
        [len(checked), len(set(checked)), negative], [expected, expected, 2 * expected]
    )
    return {
        "kind": "calendar_tour_authority",
        "algorithm": algorithm,
        "saves": expected,
        "save_digests_in_order_sha256": digest(checked),
        "rejected_kind_or_digest": negative,
        "command_inputs_sha256": hashes,
        "prior_rank": prior,
    }


def validate(work, report):
    captures = report["source_and_replay"]["databases"]
    result = {k: check(work, k, f, report["arms"][k]) for k, f in captures.items()}
    for key in ("ledger", "control"):
        if key not in result:
            continue
        for stage, checksum in result[key]["command_inputs_sha256"].items():
            equal(checksum, result["stock"]["command_inputs_sha256"][stage])
        equal(result[key]["prior_rank"], result["stock"]["prior_rank"])
    return result


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            validate(args.capture, json.loads(args.report.read_bytes())), indent=2
        )
    )
