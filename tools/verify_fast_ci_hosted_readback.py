"""Verify retained read-only GitHub REST evidence for a cheap Fast CI adoption drill."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

FINAL = "Fast CI Final"
FRONTEND = "Frontend build + critical tests"
DOCS = "Docs-only quick check"
SCOPE = "changes"
FRESHNESS = "Require this PR head and the live base before publishing"
BACKEND = (
    "World Package security / Python 3.12", "Backend preflight",
    "Focused backend preflight", "Backend PR critical",
)
SHARD = "Backend critical shard"
MAX_CAPTURE_BYTES = 8 * 1024 * 1024
CASES = ("docs-positive", "frontend-positive", "frontend-failure", "cancelled", "stale-base")


@dataclass(frozen=True)
class Pins:
    repo: str
    pr: int
    workflow: int
    app: int
    run: int
    attempt: int
    head: str
    base: str
    merge: str
    base_ref: str
    case: str


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def field(obj, name, key, reason):
    require(type(obj.get(name)) is type(key) and obj[name] == key, reason)


def object_(value, reason):
    require(isinstance(value, dict), reason)
    return value


def complete_list(envelope, key):
    rows = envelope.get(key)
    require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows)
            and type(envelope.get("total_count")) is int and envelope["total_count"] == len(rows),
            f"Incomplete {key} readback")
    return rows


def sha(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{40}", value) is not None


def positive(value):
    return type(value) is int and value > 0


def pin_check(pins):
    require(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", pins.repo) is not None,
            "Expected an exact GitHub repository")
    require(all(positive(getattr(pins, k)) for k in ("pr", "workflow", "app", "run", "attempt")),
            "Invalid immutable identity pins")
    require(all(sha(x) for x in (pins.head, pins.base, pins.merge))
            and len({pins.head, pins.base, pins.merge}) == 3, "Invalid commit pins")
    require(pins.case in CASES and bool(pins.base_ref), "Invalid drill or base ref")


def verify_commit(commit, pins):
    field(commit, "sha", pins.merge, "Wrong merge commit")
    parents = commit.get("parents")
    require(isinstance(parents, list) and all(isinstance(parent, dict) for parent in parents)
            and [parent.get("sha") for parent in parents] == [pins.base, pins.head],
            "Synthetic merge does not have the ordered base/head commits")


def verify_pr(pr, live_ref, pins):
    field(pr, "number", pins.pr, "Wrong live PR")
    field(pr, "state", "open", "PR is not live")
    head = object_(pr.get("head"), "Missing live PR head")
    base = object_(pr.get("base"), "Missing live PR base")
    for end in (head, base):
        field(object_(end.get("repo"), "Missing PR repository"), "full_name", pins.repo,
              "Cheap adoption drill requires a same-repository PR")
    field(head, "sha", pins.head, "PR head moved")
    field(base, "ref", pins.base_ref, "Wrong live base branch")
    field(live_ref, "ref", f"refs/heads/{pins.base_ref}", "Wrong provider branch ref")
    current = object_(live_ref.get("object"), "Missing live ref object").get("sha")
    require(sha(current) and base.get("sha") == current, "PR base and branch ref disagree")
    if pins.case == "stale-base":
        require(current != pins.base, "Stale-base drill did not actually move base")
    else:
        require(current == pins.base, "Current PR base changed")


def verify_run(run, pins):
    for name, value in {
        "id": pins.run, "run_attempt": pins.attempt, "workflow_id": pins.workflow,
        "head_sha": pins.head, "event": "pull_request", "path": ".github/workflows/ci.yml",
        "status": "completed", "name": "Fast CI",
    }.items():
        field(run, name, value, f"Wrong workflow run {name}")
    field(object_(run.get("repository"), "Missing workflow repository"), "full_name", pins.repo,
          "Wrong workflow repository")
    links = run.get("pull_requests")
    require(isinstance(links, list) and len(links) == 1 and isinstance(links[0], dict),
            "No unique same-repository run-to-PR link")
    field(links[0], "number", pins.pr, "Run linked to wrong PR")
    require(positive(run.get("check_suite_id")), "Missing workflow check suite")


def steps_prove(job, names):
    steps = job.get("steps")
    require(isinstance(steps, list) and all(isinstance(step, dict) for step in steps),
            f"Missing steps for {job['name']}")
    previous = 0
    for name in names:
        matching = [step for step in steps if step.get("name") == name]
        require(len(matching) == 1, f"Missing or ambiguous step: {name}")
        [step] = matching
        number = step.get("number")
        require(step.get("status") == "completed" and step.get("conclusion") == "success"
                and positive(number) and number > previous, f"Failed or misordered step: {name}")
        previous = number


def failed_step(job, name):
    steps = job.get("steps")
    if not isinstance(steps, list):
        return False
    matches = [step for step in steps if isinstance(step, dict) and step.get("name") == name]
    return (len(matches) == 1 and matches[0].get("status") == "completed"
            and matches[0].get("conclusion") == "failure")


def verify_jobs(envelope, pins):
    jobs = complete_list(envelope, "jobs")
    by_name, ids = {}, set()
    for job in jobs:
        field(job, "run_id", pins.run, "Job from wrong workflow run")
        field(job, "run_attempt", pins.attempt, "Job from wrong attempt")
        field(job, "head_sha", pins.head, "Job from wrong PR head")
        field(job, "status", "completed", "Job is not completed")
        name, ident = job.get("name"), job.get("id")
        require(isinstance(name, str) and bool(name) and positive(ident)
                and name not in by_name and ident not in ids, "Duplicate or invalid job identity")
        by_name[name] = job
        ids.add(ident)
    require(FINAL in by_name, "Fast CI Final job was not observed")
    return by_name


def expected_jobs(by_name, pins):
    final = by_name[FINAL]
    final_result = final.get("conclusion")
    if pins.case == "cancelled":
        require(final_result in ("failure", "cancelled"), "Cancellation did not leave a blocking Final check")
        return
    require(all(name in by_name for name in (SCOPE, DOCS, FRONTEND, *BACKEND)), "Incomplete Fast CI lanes")
    for name, job in by_name.items():
        conclusion = job.get("conclusion")
        if name in BACKEND or name.startswith(SHARD):
            require(conclusion == "skipped", f"Non-cheap backend job observed: {name}")
        elif name not in (SCOPE, DOCS, FRONTEND, FINAL):
            raise ValueError(f"Unknown job in cheap drill: {name}")

    if pins.case == "stale-base":
        require(final_result == "failure", "Moved base did not fail Final")
        require(any(failed_step(job, FRESHNESS) for job in (by_name[SCOPE], final)),
                "No observed live-base guard failure")
        return
    field(by_name[SCOPE], "conclusion", "success", "Scope did not succeed")
    steps_prove(by_name[SCOPE], (FRESHNESS, "Validate Fast CI change detection"))
    if pins.case == "docs-positive":
        field(by_name[DOCS], "conclusion", "success", "Docs quick check did not succeed")
        steps_prove(by_name[DOCS], ("Docs-only change detected",))
        field(by_name[FRONTEND], "conclusion", "skipped", "Frontend ran for a docs-only change")
    else:
        field(by_name[DOCS], "conclusion", "skipped", "Docs-only check ran for frontend change")
        if pins.case == "frontend-failure":
            field(by_name[FRONTEND], "conclusion", "failure", "Expected a failing frontend lane")
            require(failed_step(by_name[FRONTEND], "Run frontend tests changed by this PR"),
                    "No observed frontend test step failure")
            require(final_result == "failure", "Failed frontend did not fail Final")
            return
        field(by_name[FRONTEND], "conclusion", "success", "Frontend lane did not succeed")
        steps_prove(by_name[FRONTEND], ("Run frontend tests changed by this PR", "Run web build",
                                      "Reject stale frontend evidence", "Reject test writes to tracked files"))
    require(final_result == "success", "Positive scenario did not pass Final")
    steps_prove(final, ("Require each applicable Fast CI result", FRESHNESS))


def verify_check(envelope, run, final, pins):
    [check] = only_check(envelope)
    ident = check.get("id")
    require(positive(ident), "Invalid check ID")
    field(final, "check_run_url", f"https://api.github.com/repos/{pins.repo}/check-runs/{ident}",
          "Named check is not attached to this exact Actions job")
    field(check, "status", "completed", "Named check is not completed")
    field(check, "conclusion", final["conclusion"], "Named check disagrees with Actions job")
    field(object_(check.get("app"), "Missing check App"), "id", pins.app, "Untrusted check App")
    field(object_(check.get("check_suite"), "Missing check suite"), "id", run["check_suite_id"],
          "Named check is not in this workflow's check suite")
    require(check.get("head_sha") in (pins.head, pins.merge), "Named check on an unrelated commit")
    return check


def only_check(envelope):
    rows = complete_list(envelope, "check_runs")
    require(len(rows) == 1 and rows[0].get("name") == FINAL, "Missing or ambiguous exact-name Final check")
    return rows


def verify(capture, pins):
    pin_check(pins)
    require(set(capture) == {"run", "jobs", "merge_commit", "pr", "live_base_ref", "checks"},
            "Invalid evidence bundle shape")
    records = {key: object_(value, f"Invalid {key} envelope") for key, value in capture.items()}
    verify_commit(records["merge_commit"], pins)
    verify_pr(records["pr"], records["live_base_ref"], pins)
    run = records["run"]
    verify_run(run, pins)
    by_name = verify_jobs(records["jobs"], pins)
    expected_jobs(by_name, pins)
    check = verify_check(records["checks"], run, by_name[FINAL], pins)
    result = {"cancelled": "cancelled", "stale-base": "failure", "frontend-failure": "failure"}.get(
        pins.case, "success")
    field(run, "conclusion", result, "Workflow conclusion does not match the reviewed drill")
    return {"case": pins.case, "workflow_run_id": pins.run, "attempt": pins.attempt,
            "pr_head": pins.head, "event_base": pins.base, "merge_commit": pins.merge,
            "check_id": check["id"], "check_commit": check["head_sha"], "conclusion": check["conclusion"]}


def unique(pairs):
    record = dict(pairs)
    require(len(record) == len(pairs), "Duplicate JSON object key")
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    for name in ("repo", "head", "base", "merge", "base-ref", "case"):
        parser.add_argument(f"--{name}", required=True, choices=CASES if name == "case" else None)
    for name in ("pr", "workflow", "app", "run", "attempt"):
        parser.add_argument(f"--{name}", required=True, type=int)
    args = vars(parser.parse_args())
    path = args.pop("capture")
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_CAPTURE_BYTES + 1)
        require(len(raw) <= MAX_CAPTURE_BYTES, "Evidence bundle too large")
        records = object_(json.loads(raw, object_pairs_hook=unique), "Invalid top-level evidence")
        verdict = verify(records, Pins(**args))
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"Fast CI hosted readback not accepted: {error}\n")
    print(json.dumps({**verdict, "capture_sha256": sha256(raw).hexdigest()}, sort_keys=True))


if __name__ == "__main__":
    main()
