"""Run the original, byte-pinned 2000–01 reference checker from local Git objects."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

CHECKOUT = Path(__file__).resolve().parents[1]
SLAM_COMMIT = "4174cc9993f155c5f30178fb9b1e6f4de219004c"
REVIEW_COMMIT = "178ea2b410c5fdf4beeca47bdd0f081ba36c1035"
PLAN_SHA = "2443029234c58303724dc9d7ee3055ee9f82e00b972433de63c1e2e38cb639c1"
ARTIFACT_REPORT_SHA = "6b3ce2bc8c83bb8bdb721c494753672a31e13cec8392d139c2c462f7491ecbbe"
# Verify every module before invoking the checker, including its transitive imports.
MODULES = {
    "atp_parent_roster_evidence": "3ef5cbfa3141df5878367c3ba8997cfb160c14369a8d9c86736e67c4556ca670",
    "opening_geometry_evidence": "7d11df66724803710a6787a429fabca2360fce7e61564b3ae937f4aec96e5612",
    "opening_source_evidence": "7470810a8b00aeb6f68d0cae753eb25f43d22c0f8c903c07c045b7f698403686",
    "slam_source_components": "b40f2d929146e5ef7b2566ecd6b85216735b876bcf0763d82fc645a04c31801b",
    "sport_template_review": "c95343850c1f20ddf76b293424aab49687d40dc7f15582955b5053e4f589397d",
    "w52_reference_review": "1f159689de711d13afd5d9fe9b3d57b755106b6fddab0e81718ed0091cd56b6a",
}


def _git_blob(commit, name):
    result = subprocess.run(
        ["git", "--no-lazy-fetch", "--no-replace-objects", "cat-file", "blob", f"{commit}:{name}"],
        cwd=CHECKOUT, capture_output=True, env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"},
    )
    if result.returncode:
        source = "private research source" if name.startswith("docs/data/tennis_research/") else name
        raise ValueError(f"Local Git object unavailable at {commit} for {source}")
    return result.stdout


def _local_blob(commit, name, digest):
    data = _git_blob(commit, name)
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected bytes in {name}")
    return data


def _write(directory, name, data):
    path = directory / name
    with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
        stream.write(data)
    return path


def local_slam(directory, digest):
    data = _local_blob(SLAM_COMMIT, "config/reference_packages/grand_slams_1990_2026/calendar_evidence_v1.json", digest)
    return _write(directory, "slams.json", data)


def _node(directory, *arguments):
    result = subprocess.run(
        ["node", "sport_template_review.mjs", *arguments], cwd=directory, capture_output=True,
        env={k: v for k, v in os.environ.items() if k != "NODE_OPTIONS"},
    )
    if result.returncode:
        raise ValueError(f"Independent W52 review failed in {arguments[0]}")
    return result.stdout


def check_review(plan, evidence):
    if sha256(plan).hexdigest() != PLAN_SHA:
        raise ValueError("The W52 plan differs from the original blocked handoff")
    # Bind the original count, role, status and false authority flags byte for byte.
    if sha256(evidence).hexdigest() != ARTIFACT_REPORT_SHA:
        raise ValueError("Unexpected scope or authority in W52 artifact verification")
    return {"planner_commit": REVIEW_COMMIT, "slam_commit": SLAM_COMMIT,
            "plan_sha256": PLAN_SHA, "artifact_check": json.loads(evidence)}


def verify(directory):
    for stem, digest in MODULES.items():
        name = f"{stem}.mjs"
        data = _local_blob(REVIEW_COMMIT, f"docs/coordination/packages/{name}", digest)
        _write(directory, name, data)
    plan = _node(directory, "plan", "review/reference.json")
    evidence = _node(directory, "verify-artifacts", "review/reference.json", "review/artifacts")
    return check_review(plan, evidence)
