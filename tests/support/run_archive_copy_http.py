"""Real HTTP helpers for the independently confirmed archive-copy operation."""

from __future__ import annotations

import json
from urllib.parse import urlencode

from tests.api.test_run_branch_archive_api import archive_root, raw_request

CREATED_AT = "2026-12-11 12:00:00"


def copy_request(server, raw, operation, **query):
    status, body = raw_request(
        archive_root(server) + "/import/copy/" + operation + "?" + urlencode(query),
        raw,
    )
    return status, json.loads(body)


def copy_preview(server, raw, *, command_id="reviewed-copy", **options):
    status, result = copy_request(
        server, raw, "preview", command_id=command_id, **options,
    )
    assert status == 200, result
    return result


def copy_confirm(server, raw, preview, **changes):
    query = {
        "command_id": preview["command_id"],
        "target_display_name": preview["target_display_name"],
        "created_at": preview["created_at"],
        "expected_source_archive_digest": preview["source"]["archive_digest"],
        "expected_candidate_archive_digest": preview["candidate"]["archive_digest"],
        "expected_plan_fingerprint": preview["plan"]["plan_fingerprint"],
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": "true",
        "operator_label": "Copy API acceptance",
        "audit_reason": "Reviewed independent copy from the original file",
        **changes,
    }
    return copy_request(server, raw, "confirm", **query)
