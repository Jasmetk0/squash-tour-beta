"""Opt-in real shared Admin witness from an independently pin-verified Stage 9."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile

from beta_engine.experiment_gen2.fax_four_opening_review import FaxFourOpeningReview
from tests.api.gen2_reviewed_fax_w3_acceptance import _request, _slot
from tests.api.test_saved_revision_history_api import _free_port
from tests.support.gen2_http import save_request
from tools.audit_gen2_fax_saved_pilot import _closed_digest


@contextmanager
def serve(path, review):
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    for flag in (
        "SQUASH_GEN1_DATABASE_URL",
        "SQUASH_GEN2_READ_V2",
        "G2_FAULT",
        "G2_CRASH",
    ):
        env.pop(flag, None)
    with TemporaryFile() as logs:
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "tools.serve_gen2_reviewed_fax_opening",
                str(path),
                "--review",
                str(review),
                "--port",
                str(port),
            ],
            stdout=logs,
            stderr=logs,
            env=env,
        )
        try:
            until = time.monotonic() + 600
            while server.poll() is None and time.monotonic() < until:
                try:
                    _request(base, "GET", "/health", 200, timeout=1)
                    break
                except OSError:
                    time.sleep(0.2)
            else:
                logs.seek(0)
                raise RuntimeError(
                    "Shared opening Admin failed during startup:\n"
                    + logs.read().decode()[-4000:]
                )
            yield base
        finally:
            if server.poll() is None:
                server.terminate()
                server.wait(timeout=20)


def run(source, review_file, expected_sha):
    source = source.resolve(strict=True)
    if _closed_digest(source) != expected_sha:
        raise ValueError("Shared opening test requires the reviewed exact Stage 9 file")
    proof = FaxFourOpeningReview.model_validate_json(review_file.read_bytes())
    branch = f"/admin/runs/{proof.run_id}/branches/{proof.branch_id}"
    url = branch + "/calendar-tour"
    draw_url = branch + "/packages/fax-opening/adoptions"
    restore = url + "/saved-revisions/" + proof.frame_revision + "/restore-preflight"
    started = time.monotonic()
    with TemporaryDirectory(prefix="verified-fax-w1-admin-") as work:
        path = Path(work) / "copy.sqlite"
        shutil.copyfile(source, path)
        assert _closed_digest(path) == expected_sha
        with serve(path, review_file) as base:
            view = _request(base, "GET", url, 200)
            assert (
                view["saved"] and view["saved_head_revision_id"] == proof.frame_revision
            )
            assert view["state"]["week"]["week"] == 1 and len(view["players"]) == 1000
            assert not view["state"]["editions"] and not view["edition_evidence"]
            _request(base, "GET", restore, 409)
            _request(
                base, "GET", draw_url + "?expected_revision_id=not-the-source", 409
            )
            ids = [f"FAX-ACCEPT-WT-{i:03d}" for i in range(1, 4)]
            for i, edition_id in enumerate(ids):
                adoptions = _request(
                    base,
                    "GET",
                    draw_url
                    + "?expected_revision_id="
                    + view["saved_head_revision_id"],
                    200,
                )
                option = next(row for row in adoptions if row["event_id"] == edition_id)
                command = {
                    "command_id": f"shared-fax-w1-draw-{i + 1}",
                    "action": "adopt-saved-draw",
                    "data": option,
                    "expected_saved_head": view["saved_head_revision_id"],
                    "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
                    "expected_tour_fingerprint": view["tour_fingerprint"],
                    "operator_label": "Isolated acceptance",
                    "audit_reason": "Use the existing reviewed Draw only",
                }
                stale = {
                    **command,
                    "data": {**option, "source_plan_fingerprint": "0" * 64},
                }
                _request(base, "POST", url + "/preview", 409, stale)
                review = _request(base, "POST", url + "/preview", 200, command)
                _request(
                    base,
                    "POST",
                    url + "/execute",
                    201,
                    {
                        "command": review["command"],
                        "expected_preview_fingerprint": review["preview_fingerprint"],
                        "explicit_confirmation": True,
                    },
                )
                _request(
                    base,
                    "GET",
                    draw_url
                    + "?expected_revision_id="
                    + view["saved_head_revision_id"],
                    409,
                )
                draft = _request(base, "GET", url, 200)
                assert not draft["saved"]
                _request(base, "POST", url + "/save", 201, save_request(draft))
                view = _request(base, "GET", url, 200)
                assert view["saved"]
            assert (
                _request(
                    base,
                    "GET",
                    draw_url
                    + "?expected_revision_id="
                    + view["saved_head_revision_id"],
                    200,
                )
                == []
            )
            result, saved = _slot(
                base, url, view, "shared-fax-w1-first-slot", expected_slot=1
            )
            assert len(result["match_ids"]) == 16

        with serve(path, review_file) as base:
            readback = _request(base, "GET", url, 200)
            assert (
                readback["saved"]
                and readback["saved_head_revision_id"] == saved["revision_id"]
            )
            assert (
                readback["state"]["week"]["week"] == 1
                and readback["state"]["slot_cursor"] == 1
            )
            owned_ids = {
                row["edition"]["edition_id"] for row in readback["state"]["editions"]
            }
            assert owned_ids == set(ids)
            assert not readback["edition_evidence"].get(ids[-1], {}).get("matches")
            _request(base, "GET", restore, 409)
    assert _closed_digest(source) == expected_sha
    return {
        "draws": 3,
        "matchups": len(result["match_ids"]),
        "head": saved["revision_id"],
        "root": saved["content_hash"],
        "seconds_including_both_startups": round(time.monotonic() - started, 3),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    print(
        json.dumps(run(args.db, args.review, args.sha256), sort_keys=True), flush=True
    )
