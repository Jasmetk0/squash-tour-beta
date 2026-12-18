"""Opt-in real W3 Admin acceptance; never used by routine test collection.

Provide an already reviewed immutable publication file and its independent SHA.
The temporary career is disposable and only match counts leave the process.
"""

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import closing, contextmanager
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from beta_engine.experiment_gen2.fax_admin_review import FaxW3AdminReview
from tests.support.gen2_http import save_request
from tools.audit_gen2_fax_saved_pilot import _closed_digest, audit_local_saved_pilot


@contextmanager
def _serve(path, review_path, startup_seconds):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    with tempfile.TemporaryFile() as logs:
        command = [
            sys.executable, "-m", "beta_engine.experiment_gen2.internal",
            "serve-reviewed-fax-w3", str(path), "--review", str(review_path),
            "--port", str(port),
        ]
        started = time.monotonic()
        server = subprocess.Popen(command, stdout=logs, stderr=logs)
        try:
            until = time.monotonic() + 600
            while server.poll() is None and time.monotonic() < until:
                try:
                    _request(base, "GET", "/health", 200, timeout=1)
                    break
                except OSError:
                    time.sleep(.2)
            else:
                raise RuntimeError("Reviewed W3 server failed to start")
            startup_seconds.append(round(time.monotonic() - started, 3))
            yield base
        except BaseException as exc:
            # Stay local: application diagnostics are not returned in reports.
            logs.seek(0, 2)
            logs.seek(max(0, logs.tell() - 8192))
            exc.add_note(logs.read().decode(errors="replace"))
            raise
        finally:
            if server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()


def _request(base, method, path, status, payload=None, *, timeout=180):
    request = Request(
        base + path, method=method,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={"content-type": "application/json"},
    )
    try:
        response = urlopen(request, timeout=timeout)
    except HTTPError as exc:
        response = exc
    with response:
        if response.status != status:
            raise RuntimeError(f"Expected HTTP {status}, got {response.status} for {method}")
        return json.load(response)


def _history_detail(base, url, revision_id):
    return _request(base, "GET", url + "/saved-revisions/" + revision_id, 200)


def _stable_detail(detail):
    return {key: value for key, value in detail.items() if key != "is_branch_head"}


def _played_match_ids(result):
    return set(result["match_ids"]) - set(result["impact"].get("walkover_match_ids", ()))


def _slot(base, url, view, name, *, expected_slot=1):
    command = {
        "command_id": name, "action": "next-slot",
        "expected_saved_head": view["saved_head_revision_id"],
        "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
        "expected_tour_fingerprint": view["tour_fingerprint"],
        "operator_label": "Private acceptance",
        "audit_reason": "Verify a bounded reviewed W3 continuation through shared Admin",
    }
    preview = _request(base, "POST", url + "/preview", 200, command)
    packed = {
        "command": preview["command"],
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    }
    result = _request(base, "POST", url + "/execute", 201, packed)
    assert _played_match_ids(result) and result["slot"] == expected_slot
    draft = _request(base, "GET", url, 200)
    receipt = _request(base, "POST", url + "/save", 201, save_request(draft))
    return result, receipt["saved_revision"]


def _sporting_outcomes(path, review, saved, selected):
    from beta_engine.experiment_gen2.l2 import CP_KEY
    from beta_engine.experiment_gen2.l5store import L5Store

    stat = path.stat()
    with closing(L5Store.inspection_reader(path, review.run_id, (stat.st_dev, stat.st_ino))) as store:
        store.db.execute("PRAGMA query_only=ON")
        header = store.read_header(review.run_id, saved["revision_id"], saved["content_hash"])
        part = store.get_json(header["components"][CP_KEY])["seqs"]["cp.events"]
        slot = store.get_json(part["window"][-1])
        outcomes = {
            match["match_id"]: (
                match["result"]["winner_player_id"],
                match["result"]["sets"],
                len(match["result"]["rally_log"]["events"]),
            )
            for match in slot["accepted"] if match["match_id"] in selected
        }
        assert set(outcomes) == selected
        return outcomes


def run(source, expected_sha256, review_path, *, sealed_output=None):
    reviewed_bytes = review_path.read_bytes()
    review = FaxW3AdminReview.model_validate_json(reviewed_bytes)
    source = source.resolve(strict=True)
    identity = source.stat()
    if _closed_digest(source) != expected_sha256:
        raise ValueError("Source does not match the reviewed primary hash")
    url = f"/admin/runs/{review.run_id}/branches/{review.branch_id}/calendar-tour"
    with tempfile.TemporaryDirectory(prefix="gen2-w3-admin-witness-") as dirname:
        private = Path(dirname) / "copy.sqlite"
        private_review = Path(dirname) / "review.json"
        private_review.write_bytes(reviewed_bytes)
        shutil.copyfile(source, private)
        if _closed_digest(private) != expected_sha256:
            raise ValueError("Disposable copy does not match reviewed primary")
        started = time.monotonic()
        startup_seconds = []
        with _serve(private, private_review, startup_seconds) as base:
            initial = _request(base, "GET", url, 200)
            assert initial["saved_head_revision_id"] == review.publication_revision
            history = _request(base, "GET", url + "/saved-revisions", 200)
            opening = history["saved_revisions"][0]
            assert history["native_root_revision_id"] == opening["revision_id"]
            assert opening["sequence"] == 1 and opening["parent_revision_id"] is None
            assert "migration_base_revision_id" not in history
            first, future = _slot(base, url, initial, "w3-witness-first-branch")
        with _serve(private, private_review, startup_seconds) as base:
            cold = _request(base, "GET", url, 200)
            assert cold["saved_head_revision_id"] == future["revision_id"]
            old = _stable_detail(_history_detail(base, url, future["revision_id"]))
            restore_path = url + "/saved-revisions/" + review.publication_revision
            reviewed = _request(base, "GET", restore_path + "/restore-preflight", 200)
            receipt = _request(base, "POST", restore_path + "/restore", 201,
                               {**reviewed["review"], "explicit_confirmation": True})
            assert receipt["saved_revision"]["parent_revision_id"] == future["revision_id"]
            assert receipt["saved_revision"]["parent_root"] == future["content_hash"]
            restored = _request(base, "GET", url, 200)
            assert restored["checkpoint_fingerprint"] == initial["checkpoint_fingerprint"]
            assert _stable_detail(_history_detail(base, url, future["revision_id"])) == old
            second, resumed = _slot(base, url, restored, "w3-witness-restored-branch")
            assert _played_match_ids(second) == _played_match_ids(first)
            assert resumed["content_hash"] != future["content_hash"]
        with _serve(private, private_review, startup_seconds) as base:
            cold = _request(base, "GET", url, 200)
            assert cold["saved_head_revision_id"] == resumed["revision_id"]
            assert _stable_detail(_history_detail(base, url, future["revision_id"])) == old
            _request(base, "GET", restore_path + "/restore-preflight", 409)
            later, final = _slot(base, url, cold, "w3-witness-next-after-restart", expected_slot=2)
            assert not _played_match_ids(later) & _played_match_ids(second)
            assert final["parent_revision_id"] == resumed["revision_id"]
            assert _stable_detail(_history_detail(base, url, future["revision_id"])) == old
        digest = _closed_digest(private)
        if sealed_output is not None:
            stat = os.open(sealed_output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(stat, "wb") as target, private.open("rb") as origin:
                shutil.copyfileobj(origin, target)
            if _closed_digest(sealed_output) != digest:
                raise ValueError("Sealed local output differs from the disposable Saved proof")
        print(
            "W3 HTTP phases complete; start independent 27-command replay",
            file=sys.stderr, flush=True,
        )
        audit_started = time.monotonic()
        proof = audit_local_saved_pilot(
            private, expected_sha256=digest, run_id=review.run_id, branch_id=review.branch_id,
            expected_head=(final["revision_id"], final["content_hash"]), mode="four-w3-resumed",
        )["audit"]
        assert proof["restore_revisions"] == 1 and proof["anchor"] == "not-used"
        assert proof["steps"] == 27 and proof["setup_revisions"] == 9
        assert final["sequence"] == 37
        audit_seconds = round(time.monotonic() - audit_started, 3)
        # Read-only SQLite outcome inspection can create WAL-index sidecars.
        # Run it only after the strict closed-file audit and sealed copy.
        first_outcomes = _sporting_outcomes(private, review, future, _played_match_ids(first))
        repeated = _sporting_outcomes(private, review, resumed, _played_match_ids(second))
        identical_sporting_outcomes = first_outcomes == repeated
    if _closed_digest(source) != expected_sha256 or (
        source.stat().st_dev, source.stat().st_ino
    ) != (identity.st_dev, identity.st_ino):
        raise ValueError("Original source changed")
    return {"matches_each_first_slot": len(_played_match_ids(first)), "new_slot_matches": len(_played_match_ids(later)),
            "same_winners_sets_and_rally_counts": identical_sporting_outcomes,
            "independent_commands": proof["steps"],
            "restores": 1, "saved_head": proof["head"], "saved_root": proof["root"],
            "disposable_sha256": digest, "cold_start_seconds": startup_seconds, "audit_seconds": audit_seconds,
            "seconds": round(time.monotonic() - started, 3)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--sealed-output", type=Path, help="Optional new private local witness copy")
    options = parser.parse_args()
    proof = run(options.db, options.sha256, options.review, sealed_output=options.sealed_output)
    print(json.dumps(proof, sort_keys=True))


if __name__ == "__main__":
    main()
