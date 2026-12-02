"""Diagnostic-only wrapper around the pinned #1921 real HTTP harness.

Identical instrumentation for both engines. Physical Saved v2 evidence includes
every revision envelope and node body; only explicit row creation times are
excluded. These checks complement the harness's production restart/replay gate.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import statistics
import sys
from pathlib import Path


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()


def exact_saved_tables(path):
    queries = {
        "revisions": "SELECT revision_id, run_id, branch_id, sequence, parent_revision_id, kind, payload_schema_version, content_hash_algorithm, content_hash, payload_json, change_summary_json FROM branch_saved_revisions ORDER BY revision_id",
        "audit": "SELECT audit_event_id, run_id, branch_id, saved_revision_id, event_kind, payload_json FROM branch_revision_audit_events ORDER BY audit_event_id",
        "nodes": "SELECT run_id, digest, body FROM saved_revision_nodes ORDER BY run_id, digest",
        "storage": "SELECT run_id, storage_format FROM run_saved_storage_formats ORDER BY run_id",
    }
    out = {}
    with sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True) as db:
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        for label, query in queries.items():
            h = hashlib.sha256()
            count = 0
            row_digests = []
            for row in db.execute(query):
                item = digest(row)
                h.update(bytes.fromhex(item))
                count += 1
                if label in ("revisions", "audit"):
                    row_digests.append([row[0], item])
            out[label] = {"count": count, "sha256": h.hexdigest(), "row_digests": row_digests}
    return out


def patch(source, target):
    text = Path(source).read_text(encoding="utf-8")

    def change(old, new):
        nonlocal text
        if text.count(old) != 1:
            raise RuntimeError(f"Pinned harness drift: {old[:120]!r}")
        text = text.replace(old, new)

    change(
        'print(json.dumps({k: record[k] for k in ("stage", "kind", "label", "status", "wall", "response_bytes")}),\n              flush=True)',
        'print("REQUEST " + json.dumps(record), flush=True)',
    )
    change(
        "value = json.loads(raw) if raw else {}\n        if code >= 300:",
        """value = json.loads(raw) if raw else {}
        record["complete_json_sha256"] = hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()
        record["over_120s"] = seconds > 120
        if kind == "POST save":
            record["save_receipt"] = value
        repo = self._diagnostic_server.app.state.runtime.repository
        with repo._revision_validation_lock:
            entries = getattr(repo, "_origin_projection_values", {})
            compact = [v for k, v in entries.items() if len(k) == 6 and k[0] == "played-origin-json"]
            record["retained_origin_json_bytes"] = sum(v[0] for v in entries.values())
            record["retained_origin_entries"] = len(entries)
            record["retained_compact_json_bytes"] = sum(v[0] for v in compact)
            record["retained_compact_entries"] = len(compact)
        print("RESPONSE " + json.dumps(record), flush=True)
        if code >= 300:""",
    )
    change(
        "    targets = [\n        (tour.CalendarTourService,",
        """    from beta_engine.infrastructure.db import calendar_tour as origin_db
    targets = [
        (origin_db, "_origin_inputs", "origin.full_projection"),
        (origin_db, "_played_origin_authority", "origin.played_authority"),
        (origin_db, "row_text_sha256", "origin.actual_text_sha"),
        (tour.CalendarTourService,""",
    )
    change(
        '    return server, Client(server.base_url, log, stage=stage, profiler=profiler,\n                          phases=args.mode == "phases"), log',
        '''    client = Client(server.base_url, log, stage=stage, profiler=profiler,
                    phases=args.mode == "phases")
    client._diagnostic_server = server
    return server, client, log''',
    )
    change(
        '            tour.inspect("repeat-after-draft-change")\n            client.stage = "save"',
        '''            for i in range(3):
                repeated = tour.inspect("repeat-after-draft-change-" + str(i + 1))
                assert repeated == changed
            client.stage = "save"''',
    )
    change(
        '    result["history"] = history_digest(database, args.run_id, args.branch_id)',
        '''    result["history"] = history_digest(database, args.run_id, args.branch_id)
    from diagnose_tour_inspect_origin_ab import exact_saved_tables
    result["exact_saved_tables"] = exact_saved_tables(database)''',
    )
    compile(text, str(target), "exec")
    Path(target).write_text(text, encoding="utf-8")


def compare(directory, order):
    directory = Path(directory)
    rows = []
    failures = []
    for index, variant in enumerate(order, 1):
        path = directory / f"{index}-{variant}.json"
        if not path.is_file():
            failures.append(f"missing report {path.name}")
            continue
        row = json.loads(path.read_text())
        rows.append((variant, row))
    def request_evidence(row):
        return [(x["kind"], x["label"], x["status"], x["complete_json_sha256"])
                for x in row["requests"] if x["kind"] != "POST save"]
    def receipt_evidence(row):
        # The completed states A/B confirmed precisely these two Save receipt
        # fields are wall-clock metadata. Preserve everything else.
        result = []
        for x in row["requests"]:
            if x["kind"] != "POST save":
                continue
            value = json.loads(json.dumps(x["save_receipt"]))
            for field in ("audit_event", "saved_revision"):
                timestamp = value[field].pop("created_at")
                if not isinstance(timestamp, str) or not timestamp:
                    raise ValueError(f"Missing creation timestamp: {field}")
            result.append((x["label"], x["status"], digest(value)))
        return result

    if rows:
        first = rows[0][1]
        for variant, row in rows:
            for field in ("snapshot", "history", "exact_saved_tables", "final_view_digest"):
                if row[field] != first[field]:
                    failures.append(f"{variant} {field} differs")
            if request_evidence(row) != request_evidence(first):
                failures.append(f"{variant} complete non-Save JSON differs")
            if receipt_evidence(row) != receipt_evidence(first):
                failures.append(f"{variant} Save receipt differs beyond two creation timestamps")
            if not row.get("restart_view_equal"):
                failures.append(f"{variant} restart mismatch")
            if row["src_dirty"]:
                failures.append(f"{variant} production checkout dirty")
            if any(x["retained_origin_json_bytes"] > 32 * 1024 * 1024 or
                   x["retained_compact_json_bytes"] > 4 * 1024 * 1024 or
                   x["retained_origin_entries"] > 128 for x in row["requests"]):
                failures.append(f"{variant} retained JSON bound exceeded")
        if not any(x["retained_compact_entries"] > 0 for v, row in rows if v == "B" for x in row["requests"]):
            failures.append("B never retained a compact origin")
    labels = sorted({x["label"] for _, row in rows for x in row["requests"] if x["kind"] == "GET"})
    metrics = {}
    for label in labels:
        metrics[label] = {}
        for variant in "AB":
            requests = [x for v, row in rows if v == variant for x in row["requests"]
                        if x["kind"] == "GET" and x["label"] == label]
            if requests:
                metrics[label][variant] = {k: {"samples": [x[k] for x in requests],
                    "median": statistics.median(x[k] for x in requests)}
                    for k in ("wall", "process_cpu", "rss_mib_after", "peak_rss_mib",
                              "retained_origin_json_bytes", "retained_compact_entries")}
        if set(metrics[label]) == {"A", "B"}:
            a = metrics[label]["A"]["wall"]["median"]
            b = metrics[label]["B"]["wall"]["median"]
            metrics[label]["wall_delta_pct"] = 100 * (b / a - 1)
    sequences = []
    for arm, row in rows:
        # Distinguish potentially dirty Inspect requests using the successful
        # command sequence, not guessed per-Edition counts. A no-op Execute
        # can still be counted as potentially dirty, so it is only a proxy.
        dirty = None
        groups = {}
        for x in row["requests"]:
            if x["kind"] == "POST execute":
                dirty = True
            elif x["kind"] == "POST save":
                dirty = False
            if x.get("process") == "restart-child":
                group = "restart"
            elif x["kind"] == "GET":
                group = "GET_after_execute" if dirty else "GET_after_save" if dirty is False else "GET_initial"
            else:
                group = x["kind"]
            totals = groups.setdefault(group, {"calls": 0, "wall": 0.0, "cpu": 0.0})
            totals["calls"] += 1
            totals["wall"] += x["wall"]
            totals["cpu"] += x["process_cpu"]
        sequences.append({"arm": arm, "sequence_wall": row["sequence_wall"],
            "sequence_cpu": row["sequence_process_cpu"], "elapsed_total": row["elapsed_total"],
            "peak_parent_rss_mib": row["peak_rss_mib_parent"], "groups": groups,
            "week": row.get("week"), "saved_tables": {k: v["count"] for k, v in row["exact_saved_tables"].items()}})
    result = {"status": "equal" if not failures else "failed", "sequences": sequences,
              "failures": failures, "trials": [v for v, _ in rows],
              "metrics": metrics,
              "save_receipts": [x["save_receipt"] for _, row in rows for x in row["requests"] if x["kind"] == "POST save"],
              "save_receipt_note": "Complete receipts retained for explicit metadata-difference review; non-Save JSON and all Saved v2 nodes/revisions/audit compared without normalization other than SQL created_at columns.",
              "engine_commits": [row["repository_head"] for _, row in rows],
              "timeout_violations": [{ "arm": v, "label": x["label"], "wall": x["wall"] } for v, row in rows for x in row["requests"] if x["over_120s"]]}
    (directory / "comparison.json").write_text(json.dumps(result, indent=2))
    print(json.dumps({k: v for k, v in result.items() if k != "save_receipts"}, indent=2))
    return not failures


if __name__ == "__main__":
    if sys.argv[1] == "patch":
        patch(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "compare":
        raise SystemExit(0 if compare(sys.argv[2], sys.argv[3]) else 1)
    else:
        raise SystemExit("unknown command")
