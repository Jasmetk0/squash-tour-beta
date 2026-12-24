"""Opt-in acceptance on an independently reviewed, sealed synthetic W3 publication."""

import argparse
import os
import resource
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryFile
from urllib.error import URLError

from beta_engine.api.gen2_managed_admin import SNAPSHOT
from beta_engine.experiment_gen2.fax_admin_review import FaxW3AdminReview
from beta_engine.experiment_gen2.reviewed_fax_managed import PROFILE
from tests.api.test_saved_revision_history_api import _free_port
from tests.support.gen2_http import save_request
from tests.support.gen2_managed import (
    LoopbackClient,
    call,
    create,
    route,
    serve_managed,
)
from tools.audit_gen2_fax_saved_pilot import _closed_digest


@contextmanager
def serve(root, review, name, *, source=None, sha256=None):
    port = _free_port()
    client = LoopbackClient(f"http://127.0.0.1:{port}")
    args = [
        sys.executable,
        "-m",
        "tools.serve_gen2_managed_reviewed_fax",
        str(root),
        "--review",
        str(review),
        "--display-name",
        name,
        "--port",
        str(port),
    ]
    if source is not None:
        args += ["--source", str(source), "--source-sha256", sha256]
    env = os.environ.copy()
    for flag in (
        "SQUASH_GEN1_DATABASE_URL",
        "SQUASH_GEN2_READ_V2",
        "G2_FAULT",
        "G2_CRASH",
    ):
        env.pop(flag, None)
    with TemporaryFile() as logs:
        process = subprocess.Popen(args, env=env, stdout=logs, stderr=logs)
        try:
            until = time.monotonic() + 900
            while process.poll() is None and time.monotonic() < until:
                try:
                    health = client.get("/health")
                except URLError:
                    time.sleep(0.2)
                else:
                    assert (
                        health.status_code == 200
                        and health.json()["engine"] == "gen2-managed"
                    )
                    break
            else:
                logs.seek(0)
                raise RuntimeError(
                    "Managed test application did not start:\n"
                    + logs.read().decode()[-4000:]
                )
            yield client
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=20)


def _step(client, url, current, name, *, number, metrics, blocked_switch=None):
    view, token = current.json(), current.headers[SNAPSHOT]
    command = {
        "command_id": name,
        "action": "next-slot",
        "expected_saved_head": view["saved_head_revision_id"],
        "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
        "expected_tour_fingerprint": view["tour_fingerprint"],
        "operator_label": "Isolated acceptance",
        "audit_reason": "Verify reviewed W3 through Managed Admin",
    }
    call(client, "POST", url + "/preview", 409, data=command)
    started = time.monotonic()
    preview = call(
        client, "POST", url + "/preview", 200, data=command, snapshot=token
    ).json()
    metrics[name + "_preview_s"] = round(time.monotonic() - started, 3)
    commit = {
        "command": preview["command"],
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    }
    started = time.monotonic()
    result = call(
        client, "POST", url + "/execute", 201, data=commit, snapshot=token
    ).json()
    metrics[name + "_execute_s"] = round(time.monotonic() - started, 3)
    assert result["slot"] == number and result["match_ids"]
    assert (
        call(client, "POST", url + "/execute", 201, data=commit, snapshot=token).json()
        == result
    )
    draft = call(client, "GET", url, 200)
    assert not draft.json()["saved"]
    if blocked_switch is not None:
        switch = call(client, "GET", blocked_switch, 409)
        assert "Save the current reviewed FAX draft" in switch.json()["detail"]
        still_live = call(client, "GET", url, 200)
        assert still_live.headers[SNAPSHOT] == draft.headers[SNAPSHOT]

    call(
        client,
        "POST",
        url + "/save",
        409,
        data=save_request(draft.json()),
        snapshot=token,
    )
    started = time.monotonic()
    saved = call(
        client,
        "POST",
        url + "/save",
        201,
        data=save_request(draft.json()),
        snapshot=draft.headers[SNAPSHOT],
    )
    metrics[name + "_save_s"] = round(time.monotonic() - started, 3)
    return result, saved.json()["saved_revision"]


def run(root, review_file, name, source, sha256):
    assert not root.exists() and _closed_digest(source) == sha256
    review = FaxW3AdminReview.model_validate_json(review_file.read_bytes())
    registered = {
        "display_name": name,
        "run_id": review.run_id,
        "branch_id": review.branch_id,
        "profile_id": PROFILE,
    }
    url = route(registered, "calendar-tour")
    restore = url + "/saved-revisions/" + review.publication_revision
    start = time.monotonic()
    metrics = {}
    with serve(root, review_file, name, source=source, sha256=sha256) as client:
        metrics["initial_register_and_startup_s"] = round(time.monotonic() - start, 3)
        assert call(client, "GET", "/admin/gen2/runs", 200).json()["runs"] == [
            registered
        ]
        branches = call(
            client, "GET", f"/admin/gen2/runs/{review.run_id}/branches", 200
        ).json()
        assert [branch["branch_id"] for branch in branches["branches"]] == [
            review.branch_id
        ]
        call(client, "GET", f"/viewer/gen2/runs/{review.run_id}/ranking", 404)
        # The coordinator added Players after this FAX pilot: it must fail closed too.
        call(client, "GET", f"/viewer/gen2/runs/{review.run_id}/players", 404)
        initial = call(client, "GET", url, 200)
        assert initial.json()["saved_head_revision_id"] == review.publication_revision
        call(
            client,
            "POST",
            url + "/fork/preview",
            404,
            data={},
            snapshot=initial.headers[SNAPSHOT],
        )
        call(
            client,
            "GET",
            route({**registered, "branch_id": "foreign"}, "calendar-tour"),
            404,
        )
        empty = create(
            client, "Independent empty career", "manual-v1", "managed-fax-unrelated"
        )
        other = route(empty, "standalone-match")
        first, future = _step(
            client,
            url,
            initial,
            "managed-fax-first",
            number=1,
            metrics=metrics,
            blocked_switch=other,
        )

    cold_started = time.monotonic()
    with serve(root, review_file, name) as client:
        metrics["second_startup_s"] = round(time.monotonic() - cold_started, 3)
        cold = call(client, "GET", url, 200)
        assert cold.json()["saved_head_revision_id"] == future["revision_id"]
        preflight = call(client, "GET", restore + "/restore-preflight", 200)
        started = time.monotonic()
        receipt = call(
            client,
            "POST",
            restore + "/restore",
            201,
            data={**preflight.json()["review"], "explicit_confirmation": True},
            snapshot=preflight.headers[SNAPSHOT],
        ).json()
        metrics["restore_s"] = round(time.monotonic() - started, 3)
        assert receipt["saved_revision"]["parent_root"] == future["content_hash"]
        rewound = call(client, "GET", url, 200)
        assert (
            rewound.json()["checkpoint_fingerprint"]
            == initial.json()["checkpoint_fingerprint"]
        )
        second, redo = _step(
            client, url, rewound, "managed-fax-redo", number=1, metrics=metrics
        )
        assert set(second["match_ids"]) == set(first["match_ids"])
        alternative = call(
            client, "GET", url + "/saved-revisions/" + future["revision_id"], 200
        ).json()
        assert (
            alternative["root"] == future["content_hash"]
            and not alternative["is_branch_head"]
        )

    cold_started = time.monotonic()
    with serve(root, review_file, name) as client:
        metrics["third_startup_s"] = round(time.monotonic() - cold_started, 3)
        cold = call(client, "GET", url, 200)
        assert cold.json()["saved_head_revision_id"] == redo["revision_id"]
        extra, last = _step(
            client, url, cold, "managed-fax-next", number=2, metrics=metrics
        )
        assert not set(extra["match_ids"]) & set(second["match_ids"])
        assert last["parent_revision_id"] == redo["revision_id"]
        call(client, "GET", restore + "/restore-preflight", 409)
    with serve_managed(root) as (client, _, __):
        assert call(client, "GET", "/admin/gen2/runs", 200).json()["runs"] == [empty]
        call(client, "GET", url, 404)
        call(client, "GET", f"/viewer/gen2/runs/{review.run_id}/players", 404)
        call(client, "GET", other, 200)
    assert _closed_digest(source) == sha256
    return {
        "seconds": round(time.monotonic() - start, 3),
        "largest_child_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        "catalogue_total_bytes": sum(
            file.stat().st_size for file in root.rglob("*") if file.is_file()
        ),
        "timings": metrics,
        "first_slot_matchups": len(first["match_ids"]),
        "next_slot_matchups": len(extra["match_ids"]),
        "saved_head": last["revision_id"],
        "saved_root": last["content_hash"],
    }


if __name__ == "__main__":
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            run(args.root.resolve(), args.review, args.name, args.source, args.sha256)
        ),
        flush=True,
    )
