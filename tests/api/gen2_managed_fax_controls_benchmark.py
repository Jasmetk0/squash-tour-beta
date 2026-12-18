"""Fair paired warm control GET probe on one disposable authenticated catalogue."""

import argparse
import hashlib
import json
import resource
import shutil
import statistics
import time
from pathlib import Path
from threading import Event, Thread

from beta_engine.api.gen2_managed_admin import SNAPSHOT
from beta_engine.experiment_gen2.fax_admin_review import FaxW3AdminReview
from tests.api.gen2_managed_reviewed_fax_acceptance import serve
from tests.support.gen2_http import save_request
from tests.support.gen2_managed import call, route


def _sealed_primaries(root):
    output = {}
    for path in sorted(root.glob("**/*")):
        if path.is_symlink():
            raise ValueError(f"Unexpected symlink in dedicated test catalogue: {path.name}")
        if path.name.endswith("-journal") or (path.name.endswith("-wal") and path.stat().st_size != 0):
            raise ValueError("The chosen catalogue must be closed and fully checkpointed")
        if path.is_file() and not path.name.endswith(("-wal", "-shm")):
            with path.open("rb") as stream:
                output[str(path.relative_to(root))] = (
                    hashlib.file_digest(stream, "sha256").hexdigest(), path.stat().st_size,
                )
    return output


def _rss(pid):
    with Path(f"/proc/{pid}/status").open() as stream:
        return next(int(line.split()[1]) for line in stream if line.startswith("VmRSS:"))


def _sample(client, process, url):
    stopped = Event()
    rss = [_rss(process.pid)]

    def poll():
        while not stopped.wait(0.01):
            rss.append(_rss(process.pid))

    worker = Thread(target=poll, daemon=True)
    worker.start()
    try:
        started = time.monotonic()
        result = call(client, "GET", url, 200)
        elapsed = time.monotonic() - started
    finally:
        stopped.set()
        worker.join(timeout=5)
    return result, {
        "wall_s": round(elapsed, 6), "rss_peak_observed_kib": max(rss + [_rss(process.pid)]),
        "body_bytes": len(result.text.encode()),
    }


def _bench(root, review_path, name, expected_root):
    review = FaxW3AdminReview.model_validate_json(review_path.read_bytes())
    owner = {"run_id": review.run_id, "branch_id": review.branch_id}
    full = route(owner, "calendar-tour")
    thin = full + "/reviewed-controls"
    with serve(root, review_path, name, expose_process=True) as (client, process):
        historical = call(client, "GET", full + "/saved-revisions", 200).json()
        assert historical["head_root"] == expected_root
        profile = call(client, "GET", f"/admin/gen2/runs/{review.run_id}/existing-profile", 200).json()
        assert profile["controls"]["position_projection"] == "reviewed-controls"
        call(client, "GET", thin + "?include=history", 422)
        standard = call(client, "GET", full, 200)
        initial = call(client, "GET", thin, 200)
        expected = standard.json()
        assert initial.headers[SNAPSHOT] == standard.headers[SNAPSHOT]
        for key in ("run_id", "branch_id", "saved_head_revision_id", "checkpoint_fingerprint",
                    "tour_fingerprint", "draft_version", "saved"):
            assert initial.json()[key] == expected[key], key
        view = initial.json()
        assert (view["season_index"], view["week"], view["slot_cursor"]) == (
            expected["state"]["week"]["season_index"], expected["state"]["week"]["week"],
            expected["state"]["slot_cursor"],
        )
        samples = []
        for arm in "ABBABAAB":
            target = full if arm == "A" else thin
            result, sample = _sample(client, process, target)
            assert result.headers[SNAPSHOT] == initial.headers[SNAPSHOT]
            assert result.text == (standard.text if arm == "A" else initial.text)
            samples.append({"arm": arm, **sample})
        assert call(client, "GET", full + "/saved-revisions", 200).json()["head_root"] == expected_root
        ready_primaries = _sealed_primaries(root)

        command = {
            "command_id": "w3-slim-controls-real-next-slot",
            "action": "next-slot",
            "expected_saved_head": view["saved_head_revision_id"],
            "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
            "expected_tour_fingerprint": view["tour_fingerprint"],
            "operator_label": "Isolated acceptance",
            "audit_reason": "Use the same normal authority from the bounded controls projection",
        }
        token = initial.headers[SNAPSHOT]
        reviewed = call(client, "POST", full + "/preview", 200, data=command, snapshot=token).json()
        executed = call(client, "POST", full + "/execute", 201, snapshot=token, data={
            "command": reviewed["command"],
            "expected_preview_fingerprint": reviewed["preview_fingerprint"],
            "explicit_confirmation": True,
        }).json()
        assert executed["slot"] > view["slot_cursor"] and executed["match_ids"]
        pending = call(client, "GET", thin, 200)
        assert not pending.json()["saved"] and pending.headers[SNAPSHOT] != token
        call(client, "POST", full + "/save", 409, data=save_request(pending.json()), snapshot=token)
        saved = call(client, "POST", full + "/save", 201, data=save_request(pending.json()),
                     snapshot=pending.headers[SNAPSHOT]).json()["saved_revision"]
        assert call(client, "GET", thin, 200).json()["saved_head_revision_id"] == saved["revision_id"]
    return {
        "samples": samples,
        "medians": {key: {
            metric: statistics.median(sample[metric] for sample in samples if sample["arm"] == key)
            for metric in ("wall_s", "body_bytes", "rss_peak_observed_kib")
        } for key in "AB"},
        "ready_primaries": ready_primaries,
        "max_child_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        "next_matchups": len(executed["match_ids"]),
        "saved_revision": saved["revision_id"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-catalogue", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--expected-root", required=True)
    args = parser.parse_args()
    source = _sealed_primaries(args.source_catalogue)
    if not source or args.destination.exists():
        raise ValueError("Choose one owned closed fixture and a new destination")
    shutil.copytree(args.source_catalogue, args.destination, ignore=shutil.ignore_patterns("*-wal", "*-shm"))
    assert _sealed_primaries(args.destination) == source
    result = _bench(args.destination, args.review, args.name, args.expected_root)
    assert result.pop("ready_primaries") == source
    assert _sealed_primaries(args.source_catalogue) == source
    print(json.dumps({**result, "fixture_primary_bytes": sum(row[1] for row in source.values())}, sort_keys=True))
