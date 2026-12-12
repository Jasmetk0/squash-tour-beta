"""Read-only, table-level comparison of a verified native backup and cold archive.

Physical differences are evidence for adapter design, never permission to
replace a Run. Do not normalize away unrecognized or local-only state.
"""

from __future__ import annotations

import json

from tests.api.test_run_restore_preparation_api import _inventory
from tests.api.test_saved_revision_history_api import _request


def _evidence_index(rows, *, separate_projections):
    result = {}
    for row in rows:
        key = (row["table"], row["ownership"], tuple(row["columns"]) if separate_projections else ())
        if key in result:
            raise AssertionError(f"Duplicate inventory evidence: {key!r}")
        result[key] = row
    return result


def compare_evidence(source_rows, cold_rows, *, separate_projections=False):
    """Missing scope is unknown, not a silently empty table."""
    source = _evidence_index(source_rows, separate_projections=separate_projections)
    cold = _evidence_index(cold_rows, separate_projections=separate_projections)
    result = []
    for key in sorted(source.keys() | cold.keys()):
        left, right = source.get(key), cold.get(key)
        if left is None or right is None:
            status = "scope_unavailable"
        elif not left["row_count"] and not right["row_count"]:
            if left == right:
                continue
            status = "different"
        elif left == right:
            status = "identical_physical_evidence"
        else:
            status = "different"
        result.append({
            "table": key[0], "ownership": key[1],
            "projection_columns": list(key[2]),
            "status": status, "backup": left, "archive_install": right,
        })
    return result


def write_native_coverage(path, backup_database, cold_database, run_id, raw_archive_digest):
    backup = _inventory(backup_database, run_id).to_dict()
    cold = _inventory(cold_database, run_id).to_dict()
    assert backup["target_exists"] and cold["target_exists"]
    report = {
        "schema_version": "native_archive_coverage_diagnostic.v1",
        "run_id": run_id,
        "archive_digest": raw_archive_digest,
        "comparison_only": True,
        "replacement_authorized": False,
        "backup_inventory": backup,
        "archive_install_inventory": cold,
        "tables": compare_evidence(backup["tables"], cold["tables"]),
        "dependency_evidence": compare_evidence(
            backup["dependencies"], cold["dependencies"], separate_projections=True,
        ),
    }
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def branch_history(server, run_id, branch_id):
    path = f"/run-containers/{run_id}/branches/{branch_id}/saved-revisions"
    status, history = _request("GET", server.base_url + path)
    assert status == 200, history
    return history


def stored_replay(server, run_id, branch_id, match_id):
    path = (
        f"/admin/runs/{run_id}/branches/{branch_id}/authoritative-simulation"
        f"/calendar-continuation/{match_id}/replay"
    )
    status, replay = _request("GET", server.base_url + path)
    assert status == 200 and replay["exact_replay"], replay
    return replay


def stable_tour_view(view):
    # A cold archive install creates a new clean Draft. Its version and the
    # review fingerprint derived from it are not original sporting evidence.
    return {key: value for key, value in view.items()
            if key not in {"draft_version", "tour_fingerprint"}}
