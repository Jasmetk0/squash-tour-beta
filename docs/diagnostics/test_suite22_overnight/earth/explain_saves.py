"""Describe rejected fixed-path FIFA trials without awarding performance credit.

Require the original strict comparison to fail. Verify every complete Save
against post-run reproductions, keep original digests and report every
within-checkout and cross-checkout difference. A diagnostic pass cannot
change the decision of the original comparator.
"""

from __future__ import annotations

import argparse
import tempfile
from copy import deepcopy
from functools import partial
from itertools import combinations
from pathlib import Path

import compare
import controls_pair
import save_clocks
import summarize

from scripts.profile_native_week_ab import (
    digest,
    exact_commit,
    file_sha,
    require,
    write,
)

REJECTED = "b1: changed HTTP exchange"


def validate_owner(proof, owner, run):
    require(
        proof["driver_sha256"] == file_sha(Path(save_clocks.__file__)),
        "Different Save observer",
    )
    require(
        proof["owner"] == owner and proof["commit"] == run["sha"], "Wrong owner SHA"
    )
    require(proof["seed_sha256"] == run["seed_sha256"], "Different seed")
    require(not proof["accepted_for_paired_comparison"], "Claim on rejected comparison")
    require(len(proof["history_clocks"]) == 12, "Lost history clocks")
    require(
        [row["index"] for row in proof["saves"]] == list(save_clocks.SAVES),
        "Missing Save",
    )
    for item in proof["saves"]:
        observation = item["observations"][owner]
        require(
            item["observed_in_sqlite"] == observation["unique_match"],
            "Wrong physical clocks",
        )
        require(
            set(observation["unique_match"]) == set(save_clocks.PATHS), "Missing clock"
        )
        require(item["kind"] == save_clocks.SAVES[item["index"]], "Wrong kind")


def cross_check(first, second):
    for a, b in zip(first["saves"], second["saves"], strict=True):
        for key in ("index", "kind", "content_hash", "path", "segments"):
            require(a[key] == b[key], f"Different Save {key}")
        for arm, previous in a["observations"].items():
            require(
                previous == b["observations"][arm],
                f"Different reconstruction for {arm}",
            )


def signatures(reference, proof, arm):
    expected = deepcopy(reference)
    for item in proof["saves"]:
        index = item["index"]
        reference_row = expected[index]
        row = item["observations"][arm]
        require(reference_row["path"] == item["path"], "Wrong Save route")
        require(reference_row["bytes"] == row["bytes"], "Changed length")
        reference_row["response_sha256"] = row["wire_sha256"]
    return expected


def rejection(directory, baseline, candidate):
    try:
        compare.compare(directory, baseline, candidate)
    except ValueError as exc:
        require(str(exc) == REJECTED, "Unexpected strict failure")
        return str(exc)
    raise ValueError("Unexpected strict success")


def compare_bodies(runs):
    observed = {}
    for first, second in combinations(compare.ARMS, 2):
        a, b = (runs[key]["responses_in_order"] for key in (first, second))
        changes = [
            i
            for i, (x, y) in enumerate(zip(a, b, strict=True))
            if x["wire_sha256"] != y["wire_sha256"]
        ]
        require(changes == [*save_clocks.SAVES, 55], "Unexpected response differences")
        observed[f"{first}_vs_{second}"] = changes
    return observed


def examine(directory, baseline, candidate, *, backups):
    trials = compare.load_reports(directory)
    ref = trials["a1"]
    report = compare.reference(ref, baseline, candidate)
    for arm, run in trials.items():
        pin = baseline if arm.startswith("a") else candidate
        compare.verify_process(run, arm, pin, report)
        expected = signatures(report["requests"], backups["a2"], arm)
        compare.verify_facts(run, arm, ref, dict(report, requests=expected))
        report["runs"][arm] = compare.run_summary(run)
    for key in ("b2", "a2"):
        validate_owner(backups[key], key, report["runs"][key])
    cross_check(backups["b2"], backups["a2"])
    report.update(
        accepted_for_paired_comparison=False,
        strict_rejection=rejection(directory, baseline, candidate),
        raw_body_mismatch_indices=compare_bodies(report["runs"]),
        immutable_save_replays=backups,
    )
    return report


def classify(root, baseline, candidate, output, controls):
    backups = {key: summarize.load(root / f"clocks-{key}.json") for key in ("a2", "b2")}
    check = partial(examine, backups=backups)
    original = check(root, baseline, candidate)
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for arm in compare.ARMS:
            copy = Path(f"fifa-{arm}") / "report.json"
            (work / copy).parent.mkdir()
            (work / copy).write_bytes((root / copy).read_bytes())
        rejected = controls_pair.rejections(work, baseline, candidate, comparator=check)
        require(check(work, baseline, candidate) == original, "Changed retry")
    require(check(root, baseline, candidate) == original, "Changed originals")
    write(output, original)
    write(
        controls,
        {
            "baseline": baseline,
            "candidate": candidate,
            "observations_before_http_grouping_sha256": digest(original),
            "rejected_report_changes": rejected,
            "positive_retry": True,
            "unchanged_sources": True,
            "accepted_for_paired_comparison": False,
        },
    )


def sample_reference(report, sample):
    validate_owner(sample, "a2", report["runs"]["a2"])
    cross_check(report["immutable_save_replays"]["a2"], sample)
    exchanges = signatures(report["requests"], sample, "sample")
    return dict(report, requests=exchanges)


def diagnostics(root, output):
    report = summarize.load(root / "aligned-rejection.json")
    sample = summarize.load(root / "clocks-sample.json")
    specific = sample_reference(report, sample)
    output.mkdir()
    cases = summarize.reports_for(root, output, specific)
    same = summarize.atp_start(cases["atp_preview"]) == summarize.atp_start(
        cases["atp_adopt"]
    )
    write(
        output / "profiles.json",
        {"same_atp_input": same, "reports": cases, "sample_save_replay": sample},
    )
    write(output / "cold.json", summarize.matching_cold(root, report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    pair = sub.add_parser("classify")
    pair.add_argument("root", type=Path)
    pair.add_argument("baseline", type=exact_commit)
    pair.add_argument("candidate", type=exact_commit)
    pair.add_argument("output", type=Path)
    pair.add_argument("controls", type=Path)
    samples = sub.add_parser("summarize")
    samples.add_argument("root", type=Path)
    samples.add_argument("output", type=Path)
    args = vars(parser.parse_args())
    operation = args.pop("operation")
    {"classify": classify, "summarize": diagnostics}[operation](**args)
