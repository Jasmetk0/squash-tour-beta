"""Challenge archive consistency after recomputing the outer report digests."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from edition_archive import HERE, check, digest, encoded, parse

A = "arms ledger "
C = "source_and_replay replay ledger "
MUTATIONS = [
    ("signed_history", A + "persisted_completed 0", False),
    ("projection", A + "reported_completed s2-week-2", [0]),
    ("negative_removed", "record controls ledger rejected 7", "unknown"),
    ("save_kind", "record receipt_audit ledger kind", "other"),
    ("same_count_score", A + "matches s2-a:final score rallies", 300),
    ("point_kind", A + "rank_points 0 1", True),
    ("point_value", A + "rank_points 0 2", 0),
    ("slot_source", A + "checkpoint_before_each_slot_and_week 0", "x"),
    ("start_head", A + "first_played_head", "wrong"),
    ("wrong_count", C + "steps", 22),
    ("wrong_head", C + "head", "wrong"),
    ("audit_anchor", C + "anchor", "used"),
    ("control_replaced", "arms control final_checkpoint", "0" * 64),
    ("completed_players", A + "completed_players", "0" * 64),
    ("target_roll", "versus_stock ledger development_differences 0 3 1", 200),
    ("wrong_target", "fields target_attribute_maps_sha256 ledger", "x"),
    ("wrong_bool", "fields profiles players P-2030-GER-0002 0", True),
    (
        "ranking_source",
        "fields changed_leaf_counts_vs_stock ledger publication input_fingerprint",
        0,
    ),
    ("projection_start", A + "start_reported_completed", [0]),
    ("step_commands", A + "http play commands 0 command", "wrong"),
    ("unknown_source", C + "started_at", "other"),
    ("wrong_algorithm", "record receipt_audit ledger algorithm", "legacy"),
    ("rank_corruption_control", "arms control rank_points 0 2", 0),
    ("wrong_saved_head", A + "http play heads 2", "stale-unbound-head"),
]


def main():
    campaign = parse((HERE / "campaign.json").read_bytes())
    observed = campaign["observations"]["base"]
    base = parse((HERE / "base.json").read_bytes())
    profiles = parse((HERE / "base-fields.json").read_bytes())
    check("base", observed)
    rejected = []
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        for name, path, value in MUTATIONS:
            record, report, fields = deepcopy([observed, base, profiles])
            obj, route = report, path.split()
            if route[0] in ("record", "fields"):
                obj = {"record": record, "fields": fields}[route.pop(0)]
            for key in route[:-1]:
                obj = obj[int(key) if isinstance(obj, list) else key]
            leaf = int(route[-1]) if isinstance(obj, list) else route[-1]
            assert encoded(obj[leaf]) != encoded(value)
            obj[leaf] = value
            for filename, body, key in (
                ("base.json", report, "report_sha256"),
                ("base-fields.json", fields, "fields_sha256"),
            ):
                data = encoded(body) + b"\n"
                (work / filename).write_bytes(data)
                record[key] = sha256(data).hexdigest()
            record["terminal_outcomes"]["terminal_marker"] = (
                f"EDITION_PARITY {digest(report)} mismatch True"
            )
            try:
                check("base", record, work)
            except AssertionError:
                rejected.append(name)
            else:
                raise AssertionError(f"Accepted changed evidence for {name}")
    assert len(set(rejected)) == len(MUTATIONS)
    print("EDITION_OFFLINE_REJECTED", len(rejected), digest(rejected))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    main()
