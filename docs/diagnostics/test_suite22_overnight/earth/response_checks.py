"""Audit body receipt capture on real HTTP/SQLite, including a changed timestamp."""

from __future__ import annotations

import argparse
import http.client
import tempfile
from copy import deepcopy
from pathlib import Path

from response_bodies import BodyCalls, history_facts, verify_history

from scripts.profile_native_week_ab import file_sha, git, require, write
from tests.api.test_saved_revision_history_api import ApiServer, _create_run, _request


def build(server, request):
    run, first, initial = _create_run(server, display_name="Private history capture")
    url = f"{server.base_url}/run-containers/{run}/branches"
    status, branch = request(
        "POST", url, {"source_branch_id": first, "source_saved_revision_id": initial}
    )
    require(status == 201, "Missing fork")
    other = branch["branch_id"]
    root = f"{url}/{other}/working-draft"
    version = 0
    for i in range(11):
        status, staged = request(
            "PUT",
            f"{root}/viewer-branch",
            {
                "viewer_branch_id": first if i % 2 else other,
                "expected_draft_version": version,
            },
        )
        require(status == 200, "Viewer choice rejected")
        status, saved = request(
            "POST", f"{root}/save", {"expected_draft_version": staged["draft_version"]}
        )
        require(status == 201, "Viewer Save rejected")
        version = saved["working_draft"]["draft_version"]
    status, observed = request("GET", f"{url}/{other}/saved-revisions")
    require(status == 200, "Missing history")
    return observed


def rejected(path, event, history, field, value):
    copied = deepcopy(history)
    copied["saved_revisions"][1][field] = value
    comparable, signature, count = history_facts(copied)
    altered = dict(
        event,
        response_sha256=comparable,
        saved_rows_sha256=signature,
        saved_count=count,
    )
    require(
        (comparable == event["response_sha256"]) == (field == "created_at"),
        "Unexpected exclusion",
    )
    try:
        verify_history(path, [altered])
    except ValueError as exc:
        require("History differs" in str(exc), "Unexpected failure")
        return str(exc)
    raise ValueError("Undetected modification")


def audit(path):
    calls = BodyCalls("fifa", False, False)
    before = http.client.HTTPResponse.read
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        body = build(server, calls.observe(_request))
    require(http.client.HTTPResponse.read is before, "Read hook leaked")
    verify_history(path, calls.requests)
    last = calls.requests[-1]
    result = {
        "commit": git("rev-parse", "HEAD"),
        "driver_sha256": file_sha(Path(__file__)),
        "capture_sha256": file_sha(Path(__file__).with_name("response_bodies.py")),
        "successful_reads": len(calls.requests),
        "total_bytes": sum(row["bytes"] for row in calls.requests),
        "captured_history": last,
        "rejected": {
            key: rejected(path, last, body, key, value)
            for key, value in (
                ("created_at", "1989-01-20 00:00:00"),
                ("content_hash", "f" * 64),
                ("revision_id", "other"),
            )
        },
    }
    verify_history(path, calls.requests)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    with tempfile.TemporaryDirectory() as temp:
        write(parser.parse_args().output, audit(Path(temp) / "capture.sqlite"))
