"""Experiment 04C: complete HTTP Save A/B, identical dirty SQLite input.

A selects the original generic post-commit handoff; B uses the actual private
writer path. No timing hooks inside production operations. The two variants
share every other line of source and all validation gates.
"""
import argparse
from contextlib import nullcontext
import hashlib
from itertools import count
import json
from pathlib import Path
import resource
import shutil
import sqlite3
import sys
import time
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def stable_receipt(value):
    # Only wall-clock metadata of the newly generated revision/audit/draft
    # can differ. Keep all other fields including every content fingerprint.
    value = json.loads(json.dumps(value))
    for section in ("saved_revision", "working_draft", "audit_event"):
        for key in ("created_at", "updated_at"):
            if isinstance(value.get(section), dict):
                value[section].pop(key, None)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--input-sha256", required=True)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--variant", choices=("a", "b"), required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / "src"), str(root)]
    from beta_engine.api import deps
    from beta_engine.infrastructure.db import native_fork_source_projection as projection
    from tests.api.test_calendar_tour_flow import inspect, tour_url
    from tests.api.test_saved_revision_history_api import ApiServer, _request

    def file_digest(path):
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()

    assert file_digest(args.input) == args.input_sha256
    assert not args.db.exists()
    assert not any(Path(str(args.input) + suffix).exists() for suffix in ("-wal", "-shm"))
    shutil.copyfile(args.input, args.db)
    assert file_digest(args.db) == args.input_sha256
    def old_handoff(repository, source, captured, *, canonical_payload_text):
        return projection.remember_committed_global_sources(
            repository, source, captured, _take_ownership=True,
            _payload_text=canonical_payload_text,
        )
    context = (patch.object(projection, "_remember_committed_global_sources_from_written_row", old_handoff)
               if args.variant == "a" else nullcontext())
    ids = count()
    # Existing benchmark convention: generate identical new revision/audit IDs.
    deterministic_id = lambda: uuid5(NAMESPACE_URL, f"experiment04c:{args.input_sha256}:{next(ids)}")
    with context, patch.object(deps, "uuid4", deterministic_id):
        with ApiServer(database_url=f"sqlite:///{args.db}") as server:
            pending = inspect(server)
            assert not pending["saved"]
            request = {
                "expected_draft_version": pending["draft_version"],
                "expected_calendar_tour_fingerprint": pending["tour_fingerprint"],
            }
            rss_before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            w, c = time.perf_counter(), time.process_time()
            code, receipt = _request("POST", tour_url(server) + "/save", request)
            wall, cpu = time.perf_counter()-w, time.process_time()-c
            rss_after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            assert code == 201, receipt
            assert receipt["schema_version"] == "calendar_tour_save_receipt.v1"
            view = inspect(server)
            revision = receipt["saved_revision"]
            assert view["saved"] and view["saved_head_revision_id"] == revision["revision_id"]
            repo = server.app.state.runtime.repository
            record = repo.get_branch_saved_revision(revision_id=revision["revision_id"])
            assert record.content_hash == revision["content_hash"]
            payload_digest = digest(record.payload)
        with ApiServer(database_url=f"sqlite:///{args.db}") as reopened:
            assert inspect(reopened) == view
    with sqlite3.connect(args.db) as con:
        assert con.execute("PRAGMA quick_check").fetchall() == [("ok",)]
    assert file_digest(args.input) == args.input_sha256
    print(json.dumps({
        "variant": args.variant, "input_sha256": args.input_sha256,
        "request_sha256": digest(request), "pending_sha256": digest(pending),
        "payload_sha256": payload_digest, "receipt_sha256": digest(stable_receipt(receipt)),
        "inspection_sha256": digest(view), "content_hash": record.content_hash,
        "wall_s": wall, "cpu_s": cpu, "peak_before_save_kib": rss_before,
        "peak_after_save_kib": rss_after, "reopen_equal": True,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
