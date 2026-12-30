"""Freeze and independently rebuild a private W52 review proposal. No Run writes or approvals."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from beta_engine.domain.canonical_records import canonical_bytes
from scripts import atp_earth_w52_pinned_review as planner
from scripts import check_atp_earth_w52_acceptance as reference


HISTORICAL = "2000-01"
SOURCES = (HISTORICAL, "mixed", "ordinary", "two-seasons")


def _prepare(source, workspace):
    """Use the original inputs, never the saved proposal, to establish the roster."""
    bundle = workspace / "review"
    if source == HISTORICAL:
        calendar = planner.local_slam(workspace, reference.SLAM_SHA)
        reference.preflight(calendar, private_bundle=bundle)
    else:
        from tests.support.atp_template_review_artifacts import prepare, write_private

        write_private(bundle, *prepare(source))
    for module, digest in planner.MODULES.items():
        name = f"{module}.mjs"
        body = planner._local_blob(planner.REVIEW_COMMIT, f"docs/coordination/packages/{name}", digest)
        planner._write(workspace, name, body)
    raw_plan = planner._node(workspace, "plan", "review/reference.json")
    audit = planner._node(workspace, "verify-artifacts", "review/reference.json", "review/artifacts")
    if source == HISTORICAL:
        planner.check_review(raw_plan, audit)
    plan = json.loads(raw_plan)
    if source != HISTORICAL and (plan["unresolved"] or not plan["template_packets"]):
        raise ValueError("Incomplete native roster")
    return {
        "schema": "w52-review-proposal.v1", "source": source, "planner_commit": planner.REVIEW_COMMIT,
        "reference_sha256": sha256((bundle / "reference.json").read_bytes()).hexdigest(),
        "status": "BLOCKED" if source == HISTORICAL else "SYNTHETIC_PROPOSAL",
        "historical_edition_credit": 0, "plan": plan, "artifact_check": json.loads(audit),
    }


def _private_location(path):
    reference._outside_checkout(path)
    resolved = path.resolve()
    if any((folder / ".git").exists() for folder in (resolved, *resolved.parents)):
        raise ValueError("Keep proposals outside Git worktrees")


def _regular_file(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Unexpected proposal content")


def _private_files(bundle):
    """Refuse additional, missing or linked content, even outside the referenced set."""
    if bundle.is_symlink() or (bundle / "artifacts").is_symlink():
        raise ValueError("Linked bundle")
    files = {path for path in bundle.iterdir() if path.name != "artifacts"}
    files.update((bundle / "artifacts").iterdir())
    for path in files:
        _regular_file(path)
    return {path.relative_to(bundle) for path in files}


def _store_or_verify(expected, target, *, freeze):
    _private_location(target)
    files = _private_files(expected)
    if freeze:
        target.mkdir(mode=0o700, exist_ok=False)
        (target / "artifacts").mkdir(mode=0o700)
        # Write the proposal last. A failed transfer cannot look complete.
        for name in sorted(files, key=lambda path: path.name == "proposal.json"):
            planner._write(target, name, (expected / name).read_bytes())
    if _private_files(target) != files:
        raise ValueError("Different proposal file set")
    for name in files:
        copy, original = target / name, expected / name
        if copy.stat().st_size != original.stat().st_size or copy.read_bytes() != original.read_bytes():
            raise ValueError("Different proposal bytes")


def _compare(workspace, plan, references):
    # The upstream comparator also matches an empty list on a blocked roster.
    # Such a match cannot represent an actual review.
    if plan["unresolved"] or not plan["template_packets"]:
        raise ValueError("No complete reviewable roster")
    _private_location(references)
    _regular_file(references)
    planner._write(workspace, "references.json", references.read_bytes())
    result = json.loads(planner._node(workspace, "compare", "review/reference.json", "references.json"))
    return result["status"]


def review(source, target, *, freeze=False, references=None):
    if source not in SOURCES or (freeze and references is not None):
        raise ValueError("Invalid proposal request")
    with TemporaryDirectory(prefix="w52-review-") as work:
        workspace = Path(work)
        _private_location(workspace)
        proposal = _prepare(source, workspace)
        raw = canonical_bytes(proposal)
        planner._write(workspace / "review", "proposal.json", raw)
        _store_or_verify(workspace / "review", target, freeze=freeze)
        plan = proposal["plan"]
        return {
            "status": proposal["status"], "proposal_sha256": sha256(raw).hexdigest(),
            "coverage": plan["coverage"], "templates": len(plan["template_packets"]),
            "exceptions": len(plan["exception_packets"]), "historical_edition_credit": 0,
            "approval_authority": False, "runtime_verified": False, "rights_verified": False,
            "comparison": _compare(workspace, plan, references) if references is not None else "NOT_REQUESTED",
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "check"))
    parser.add_argument("source", choices=SOURCES)
    parser.add_argument("private_directory", type=Path)
    parser.add_argument("--references", type=Path, help="Check separate packet references, no approval authority")
    args = parser.parse_args(argv)
    try:
        report = review(args.source, args.private_directory, freeze=args.action == "freeze",
                        references=args.references)
    except (OSError, ValueError, KeyError, TypeError):
        parser.exit(2, "W52 proposal verification failed. Check source, private bundle and references.\n")
    print(json.dumps(report, sort_keys=True))
    return int(report["status"] == "BLOCKED")


if __name__ == "__main__":
    raise SystemExit(main())
