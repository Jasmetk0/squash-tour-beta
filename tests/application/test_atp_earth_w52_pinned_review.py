"""The offline W52 handoff verifies bytes, never permission to play."""
import json
import os

import pytest

from scripts import atp_earth_w52_pinned_review as pinned
from scripts import check_atp_earth_w52_acceptance as check

pytestmark = pytest.mark.smoke
needs_git = pytest.mark.skipif(
    os.environ.get("SQUASH_W52_LOCAL_GIT") != "1", reason="Requires both original Git objects and Node",
)


@pytest.mark.parametrize("args", [[], ["--local-git", "--slam-calendar", "untrusted.json"]])
def test_review_needs_one_explicit_input_mode(args):
    with pytest.raises(SystemExit) as exc:
        check.main(args)
    assert exc.value.code == 2


@needs_git
def test_offline_review_uses_original_planner_and_refuses_historical_credit(tmp_path, capsys):
    target = tmp_path / "private"
    assert check.main(["--local-git", "--require-ready", "--private-bundle", str(target)]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "BLOCKED" and report["historical_edition_credit"] == 0
    assert report["approved_bindings_supplied"] == 0
    witness = report["independent_review"]
    assert witness["plan_sha256"] == pinned.PLAN_SHA
    assert witness["artifact_check"] == {
        "status": "ARTIFACT_BYTES_VERIFIED_ONLY", "artifact_count": 138, "reference_count": 138,
        "references_by_role": {"blocked:evidence": 138}, "approval_authority": False,
        "runtime_verified": False, "rights_verified": False,
    }
    assert len(list((target / "artifacts").iterdir())) == 138
    assert check.canonical_hash(json.loads((target / "reference.json").read_bytes())) == check.PRIVATE_REVIEW_SHA
    assert check.canonical_hash(json.loads((target / "slam-w52.json").read_bytes())) == check.SLAM_WINDOWS_SHA
    assert sorted(p.name for p in tmp_path.iterdir()) == ["private"]


@needs_git
def test_wrong_checker_or_false_authority_cannot_pass_even_on_zero_process_status(tmp_path):
    with pytest.raises(ValueError, match="Unexpected bytes"):
        pinned._local_blob(pinned.REVIEW_COMMIT, "docs/coordination/packages/sport_template_review.mjs", "a" * 64)
    with pytest.raises(ValueError, match="unavailable"):
        pinned._local_blob(pinned.REVIEW_COMMIT, "nonexistent.mjs", "a" * 64)
    slam = pinned.local_slam(tmp_path, check.SLAM_SHA)
    check.preflight(slam, private_bundle=tmp_path / "review")
    result = pinned.verify(tmp_path)
    assert result["artifact_check"]["approval_authority"] is False
    plan = pinned._node(tmp_path, "plan", "review/reference.json")
    evidence = pinned._node(tmp_path, "verify-artifacts", "review/reference.json", "review/artifacts")
    with pytest.raises(ValueError, match="blocked handoff"):
        pinned.check_review(plan + b" ", evidence)
    for replacement in (b"true", b"0", b'false, "approval_authority": false'):
        with pytest.raises(ValueError, match="authority"):
            pinned.check_review(plan, evidence.replace(b"false", replacement, 1))
    # A missing original object cannot be replaced with a successful metadata plan.
    next((tmp_path / "review" / "artifacts").iterdir()).rename(tmp_path / "held-aside")
    with pytest.raises(ValueError, match="verify-artifacts"):
        pinned._node(tmp_path, "verify-artifacts", "review/reference.json", "review/artifacts")
