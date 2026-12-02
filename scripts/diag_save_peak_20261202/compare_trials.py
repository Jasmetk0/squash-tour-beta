"""Compare complete HTTP/SQLite evidence of finished trials (diagnostic only).

Usage: compare_trials.py OUT_DIR:LABEL [OUT_DIR:LABEL ...]
The first trial is the reference. Normalization: only the two Save receipt
``created_at`` fields and the Working Draft ``updated_at`` column (not selected).
"""
import json
import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from diagnose_tour_inspect_origin_ab import digest  # noqa: E402


def evidence(out, label):
    out = Path(out)
    report = json.loads((out / f"{label}-result.json").read_text())
    status = (out / "trial-status.txt").read_text().splitlines()
    root, = [line.split("root=")[1] for line in status if line.startswith(f"{label} rc=0 ")]
    assert report["scenario"] == "states" and report["mode"] == "timing"
    assert report["restart_view_equal"] is True
    requests = report["requests"]
    assert len(requests) >= 10 and requests[-1]["process"] == "restart-child"
    assert all(200 <= r["status"] < 300 for r in requests)
    over = [(r["label"], r["wall"]) for r in requests if r["over_120s"]]
    if over:
        # Reported, never waived: the transport bound was raised for diagnosis only.
        print(f"PERFORMANCE VIOLATION {label}: requests over 120 s: {over}")
        assert os.environ.get("REPORT_OVER_120S") == "1", over
    saves = [r for r in requests if r["kind"] == "POST save"]
    save = saves[-1]  # the probed Save; earlier ones are scenario preparation
    receipts, stamps = {}, {}
    for row in saves:
        receipt = json.loads(json.dumps(row["save_receipt"]))
        for field in ("audit_event", "saved_revision"):
            stamp = receipt[field].pop("created_at")
            assert isinstance(stamp, str) and stamp
            stamps.setdefault(field, []).append(stamp)
        receipts[id(row)] = digest(receipt)
    ev = {k: report[k] for k in ("snapshot", "history", "exact_saved_tables", "final_view_digest", "states")}
    with sqlite3.connect(Path(root, "run.db").resolve().as_uri() + "?mode=ro", uri=True) as db:
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        ev["working_draft"] = digest(db.execute(
            "SELECT draft_id, run_id, branch_id, base_revision_id, status, change_count, "
            "draft_version, draft_schema_version, changes_json FROM branch_working_drafts ORDER BY draft_id").fetchall())
        ev["branch"] = digest(db.execute("SELECT * FROM run_branches ORDER BY branch_id").fetchall())
        ev["run"] = digest(db.execute("SELECT run_id, official_branch_id FROM runs ORDER BY run_id").fetchall())
    ev["http"] = [(r["kind"], r["label"], r["status"], receipts[id(r)] if id(r) in receipts else r["complete_json_sha256"])
                  for r in requests]
    metrics = {"save_wall": save["wall"], "save_cpu": save["process_cpu"],
               "requests_wall": [(r["label"], r["wall"]) for r in requests],
               "head": report["repository_head"], "python": report["python"], "stamps": stamps}
    return ev, metrics


def main(args):
    ref_ev, ref_m = evidence(*args[0].split(":"))
    print("reference", args[0], json.dumps({"saved": {k: v["count"] for k, v in ref_ev["exact_saved_tables"].items()},
                                             "save_wall": ref_m["save_wall"]}))
    ok = True
    for item in args[1:]:
        ev, m = evidence(*item.split(":"))
        diff = [k for k in ref_ev if ev[k] != ref_ev[k]]
        ok &= not diff
        print(item, "EQUAL" if not diff else f"DIFFERS {diff}", f"save_wall={m['save_wall']}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
