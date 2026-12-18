"""Opt-in real W3 journal witness. Requires the reviewed generated publication."""

import argparse
import time
from pathlib import Path

from beta_engine.api.gen2_managed_admin import SNAPSHOT
from beta_engine.experiment_gen2.fax_admin_review import FaxW3AdminReview
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.api.gen2_managed_reviewed_fax_acceptance import serve
from tests.support.gen2_http import save_request
from tests.support.gen2_managed import call, route
from tools.audit_gen2_fax_saved_pilot import _closed_digest


def witness(root, review_path, name, source, digest):
    assert not root.exists() and _closed_digest(source) == digest
    review = FaxW3AdminReview.model_validate_json(review_path.read_bytes())
    owner = {"run_id": review.run_id, "branch_id": review.branch_id}
    url = route(owner, "calendar-tour")

    started = time.monotonic()
    with serve(root, review_path, name, source=source, sha256=digest) as client:
        saved = call(client, "GET", url, 200)
        pos = saved.headers[SNAPSHOT]
        state = saved.json()
        assert "fax_w3_draft_review" not in state
        command = {
            "command_id": "w3-independently-pinned-unsaved-slot",
            "action": "next-slot",
            "expected_saved_head": state["saved_head_revision_id"],
            "expected_checkpoint_fingerprint": state["checkpoint_fingerprint"],
            "expected_tour_fingerprint": state["tour_fingerprint"],
            "operator_label": "Isolated acceptance",
            "audit_reason": "Verify a single explicitly reviewed journal recovery without automatic Save",
        }
        preview = call(client, "POST", url + "/preview", 200, data=command, snapshot=pos).json()
        commit = {
            "command": preview["command"],
            "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True,
        }
        receipt = call(client, "POST", url + "/execute", 201, data=commit, snapshot=pos).json()
        assert receipt["slot"] == 1 and receipt["match_ids"]
        before = call(client, "GET", url, 200).json()
        pin = before["fax_w3_draft_review"]["fingerprint"]
        assert not before["saved"] and before["saved_head_revision_id"] == review.publication_revision
        assert "draft_recovery" not in before

    (primary,) = root.glob("runs/*/career.sqlite")
    for wrong in (None, "0" * 64):
        try:
            review.inspect(primary, draft_review=wrong)
        except G2IntegrityError:
            pass
        else:
            raise AssertionError("Cold admission accepted an unreviewed Draft")
    assert review.inspect(primary, draft_review=pin) == (review.publication_revision, review.publication_root)

    with serve(root, review_path, name, draft_review=pin) as client:
        current = call(client, "GET", url, 200)
        view = current.json()
        assert view["draft_recovery"]["status"] == "verified_working_draft"
        assert view["draft_recovery"]["entries"] == 1
        assert view["fax_w3_draft_review"]["fingerprint"] == pin
        assert not view["saved"] and view["saved_head_revision_id"] == review.publication_revision
        assert (view["checkpoint_fingerprint"], view["tour_fingerprint"]) == (
            before["checkpoint_fingerprint"], before["tour_fingerprint"],
        )
        saved = call(
            client, "POST", url + "/save", 201, data=save_request(view), snapshot=current.headers[SNAPSHOT],
        ).json()["saved_revision"]
        assert saved["revision_id"] != review.publication_revision
        closed = call(client, "GET", url, 200).json()
        assert closed["saved"] and "fax_w3_draft_review" not in closed

    with serve(root, review_path, name) as client:
        after = call(client, "GET", url, 200).json()
        assert after["saved"] and after["saved_head_revision_id"] == saved["revision_id"]
        assert after["checkpoint_fingerprint"] == view["checkpoint_fingerprint"]
        assert after["tour_fingerprint"] == view["tour_fingerprint"]
        assert "draft_recovery" not in after
    assert _closed_digest(source) == digest
    return {"match_ids": receipt["match_ids"], "revision": saved["revision_id"],
            "input_sha256": digest, "wall_s": round(time.monotonic()-started, 3)}


if __name__ == "__main__":
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    print(json.dumps(witness(args.root, args.review, args.name, args.source, args.sha256), sort_keys=True))
