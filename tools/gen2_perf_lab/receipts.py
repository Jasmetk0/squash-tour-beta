"""Cross-check a generated FAX tour's archived and active replies against its Saved steps.

Use only an offline, single-branch native FAX benchmark with one command
per Save. No payloads are exported. This is supplementary evidence alongside
the full v3 acceptance, not a substitute for Replay or match log inspection.
"""

import argparse
import json
from pathlib import Path

from tools.bench_fax_v03_full_season import canonical_hash
from tools.compare_gen2_saved import _snapshot
from tools.phase6_checkpoint_verify import Scope, check_boundary


def _receipt_digests(store, header):
    from beta_engine.experiment_gen2.l2 import TOUR_KEY
    from beta_engine.experiment_gen2.l5store import ClosedSeq
    from beta_engine.experiment_gen2.runtime_l5 import GENESIS, acc_fold

    name = "tour.receipts"
    closed = store.get_json(header["summary"])["closed"][name]
    seq = ClosedSeq(name, closed["base"], closed["pages"], closed["tail"])
    part = store.get_json(header["components"][TOUR_KEY])["seqs"][name]
    prefix = list(seq.element_digests(store))
    if (
        len(prefix) != seq.base
        or seq.base != part["base"]
        or seq.root != part["closed_root"]
        or acc_fold(GENESIS, prefix) != part["closed_acc"]
        or acc_fold(part["closed_acc"], part["window"]) != part["acc"]
        or seq.base + len(part["window"]) != part["count"]
    ):
        raise ValueError("Invalid closed or active Tour receipt sequence")
    return prefix, part["window"]


def _witnesses(store, revisions, receipts):
    from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt

    seen = set()
    rows = []
    for i, ((rid, root, header), digest) in enumerate(zip(revisions, receipts, strict=True), 1):
        if (
            rid != f"rev-{i:06d}"
            or header["sequence"] != i + 1
            or len(header["steps"]) != 1
            or header["kind"] != "calendar_tour_authority"
        ):
            raise ValueError("Expected one step in every ordered FAX revision")
        request = store.get_json(header["steps"][0])
        command = request["command"]
        parent = header["parent_revision_id"]
        if not parent or command.get("expected_saved_head") != parent:
            raise ValueError(f"Command does not name its Saved parent {rid}")
        receipt = CalendarTourReceipt.model_validate_json(store.get_utf8_bytes(digest))
        if (
            receipt.command_id != command["command_id"]
            or receipt.command_id in seen
            or canonical_hash(receipt.request) != canonical_hash(request)
        ):
            raise ValueError(f"Receipt is inconsistent with Saved request {rid}")
        seen.add(receipt.command_id)
        rows.append([rid, command["action"], root, canonical_hash(receipt.result)])
        del receipt
    return rows


def run(database):
    with _snapshot(database.resolve(strict=True)) as (store, digest):
        [(branch, head, root)] = store.db.execute("SELECT * FROM l5_branches")
        scope = Scope(store.run_id, branch, head, root, native=False)
        check_boundary(store.db, scope)
        lineage = store.authenticated_lineage(store.run_id, branch, expected_head=(head, root))
        if len(lineage) != store.revision_count() or len(lineage) < 2:
            raise ValueError("Expected one non-empty Saved lineage")
        origin = lineage[-1][2]
        if (
            origin["kind"] != "g2_l5_creation"
            or origin["steps"]
            or origin["sequence"] != 1
            or any(header["branch_id"] != branch for _, _, header in lineage)
        ):
            raise ValueError("Expected the generated FAX origin and one branch")
        prefix, active = _receipt_digests(store, lineage[0][2])
        rows = _witnesses(store, reversed(lineage[:-1]), prefix + active)
    return {
        "schema": "gen2.lab.fax_receipts.v1",
        "source_sha256": digest,
        "closed": len(prefix),
        "active": len(active),
        "command_digest": canonical_hash(rows),
        "reply_digest": canonical_hash([[action, reply] for _, action, _, reply in rows]),
        "witnesses": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    print(json.dumps(run(parser.parse_args().database), sort_keys=True))
