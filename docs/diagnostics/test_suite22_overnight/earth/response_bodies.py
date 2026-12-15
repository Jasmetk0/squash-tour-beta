"""Capture real client reads without substituting a response or retaining a large body."""

from __future__ import annotations

import hashlib
import http.client
import sqlite3
import threading
import time
from contextlib import closing, contextmanager
from functools import wraps

import pytest
from measure import Calls

from scripts.profile_native_week_ab import digest, require

FIELDS = (
    "revision_id",
    "revision_branch_id",
    "sequence",
    "parent_revision_id",
    "kind",
    "content_hash",
    "created_at",
)


@contextmanager
def capture():
    """All three client helpers use one complete read on the calling thread."""
    reads = []
    owner = threading.get_ident()
    original = http.client.HTTPResponse.read

    @wraps(original)
    def track(response, *args, **kwargs):
        raw = original(response, *args, **kwargs)
        if threading.get_ident() == owner:
            start = time.thread_time_ns()
            checksum = hashlib.sha256(raw).hexdigest()
            reads.append(
                {
                    "bytes": len(raw),
                    "wire_sha256": checksum,
                    "hash_cpu_ns": time.thread_time_ns() - start,
                }
            )
        return raw

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(http.client.HTTPResponse, "read", track)
        yield reads


def history_facts(body):
    """Compare clocks to SQLite locally, excluding only those generated clocks across runs."""
    entries = body["saved_revisions"]
    require(
        entries and entries[-1]["revision_id"] == body["saved_head_revision_id"],
        "History HEAD missing",
    )
    require(entries[-1]["revision_branch_id"] == body["branch_id"], "Other branch")
    portable = []
    facts = []
    for entry in entries:
        require(entry["created_at"], "Missing Saved timestamp")
        facts.append([entry[k] for k in FIELDS])
        portable.append({k: v for k, v in entry.items() if k != "created_at"})
    require(len({r[0] for r in facts}) == len(facts), "Repeated revision")
    checksum = digest(dict(body, saved_revisions=portable))
    return checksum, digest(sorted(facts)), len(facts)


def verify_history(path, requests):
    (history,) = [r for r in requests if r["path"].endswith("/saved-revisions")]
    with closing(
        sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)
    ) as db:
        rows = db.execute(
            "SELECT revision_id, branch_id, sequence, parent_revision_id, kind, content_hash, "
            "created_at FROM branch_saved_revisions ORDER BY revision_id"
        ).fetchall()
    require(len(rows) == history["saved_count"] == 12, "Incomplete target history")
    require(digest(rows) == history["saved_rows_sha256"], "History differs from SQLite")


class BodyCalls(Calls):
    def observe(self, original):
        timed = super().observe(original)

        @wraps(original)
        def measured(*args, **kwargs):
            index = len(self.requests)
            with capture() as reads:
                result = timed(*args, **kwargs)
            require(len(self.requests) == index + 1, "Unexpected request nesting")
            (record,) = reads
            target = self.requests[index]
            target.update(record)
            if target["path"].endswith("/saved-revisions"):
                (
                    target["response_sha256"],
                    target["saved_rows_sha256"],
                    target["saved_count"],
                ) = history_facts(result[1])
            else:
                target["response_sha256"] = record["wire_sha256"]
            return result

        return measured
