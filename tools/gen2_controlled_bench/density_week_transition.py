"""Profile one native Admin W24→W25 Save on each exact generated density fixture.

This measures one retained 128-player 8-Edition history and one 16-Edition
history separately. Their sporting outputs do not have to match each other,
and this is not a matched implementation A/B or a repeat of the season run.
"""

import argparse
import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.gen2_controlled_bench.cold_saved_inspect import (
    check_source,
    exact_checkpoint,
)
from tools.gen2_controlled_bench.native_scale import (
    Measurement,
    Tour,
    json_sha,
    require,
)
from tools.gen2_controlled_bench.native_worker_abba import log_profile


@dataclass(frozen=True)
class Case:
    suffix: str
    head: str
    root: str
    sha: str
    revisions: int
    editions: int
    matches: int
    rallies: int
    award_rows: int

    @property
    def run(self):
        return "run-" + self.suffix

    @property
    def branch(self):
        return "branch-" + self.suffix

    @property
    def owner(self):
        return ("--run", self.run, "--branch", self.branch)

    @property
    def route(self):
        return f"/admin/runs/{self.run}/branches/{self.branch}/calendar-tour"


EIGHT = Case(
    "54d9708d85bcdd21fd0fbe45a57e45b6", "gen2-saved-fa91cef2bf9c423090ecddf401268567",
    "a3e3811791681c14cc91013ae6dea557203d4bcb515e1b4bc15e246ea1907105",
    "4b8639925c48ace244f1e43facbf0e2a29e5e48fea34d5534a86d79a8422f92a",
    105, 8, 60, 3319, 68,
)
SIXTEEN = Case(
    "38ef4174c84c9a72a780fe135639f833", "gen2-saved-b0bd78d22b654e4c92ae17ba7e813da8",
    "c3c41ba3502301203c3cf13ba66c9231a22fdea8bbeef77c893fd39d10bdc8cc",
    "ef2e95e7ea3b310c46b670923d438aac4aa9fadd1a77cc9b576a0c1782a0acb2",
    157, 16, 120, 6194, 136,
)


def check_position(view, case, week, head, *, draft_version):
    at = view["state"]["week"]
    require((view["run_id"], view["branch_id"]) == (case.run, case.branch)
            and view["saved_head_revision_id"] == head and len(view["players"]) == 128
            and view["saved"] and view["sporting_saved"] and view["draft_version"] == draft_version
            and (at["season_index"], at["week"], at["calendar"]["weeks_per_year"]) == (0, week, 52)
            and not view["saved_completed_seasons"] and not view["next_slot"],
            "Read did not establish the required exact clean S1 week")


def outcomes(view, case):
    evidence = view["edition_evidence"]
    matches = [match for result in evidence.values() for match in result["matches"]]
    awards = [award for result in evidence.values() for award in result["results"]]
    require((len(evidence), len(matches), sum(match["rally_count"] for match in matches), len(awards)) ==
            (case.editions, case.matches, case.rallies, case.award_rows), "Closed sporting projection differs")
    # Age, rank movement and new pros may legitimately change between weeks.
    # Preserve the physical results/awards, not the week-derived display status.
    contributions = {
        pid: [{key: value for key, value in item.items() if key != "status"} for item in rows]
        for pid, rows in view["contributions"].items()
    }
    return evidence, contributions


def import_fixture(path, case, destination):
    check_source(path, case.sha)
    # All source access is read-only. Only the newly owned copy is opened
    # by the server, so the existing generated fixture needs no chmod/copy.
    require(exact_checkpoint(path, case.run, case.branch, case.head, case.root) == case.revisions,
            "Unexpected Saved lineage in the synthetic source")
    shutil.copyfile(path, destination)
    check_source(destination, case.sha)


def episode(original, case, *, profile, parent):
    with TemporaryDirectory(prefix="gen2-native-scale-density-transition-", dir=parent) as scratch:
        path = Path(scratch) / "synthetic.sqlite"
        import_fixture(original, case, path)
        bench = Measurement(path, profile_ledger=profile)
        bench.files("w24-input")
        ledger = path.parent / "ledger-profile.jsonl"
        # Measurement's existing 'restart' launch mode uses the optional
        # counter-only profiler instrumentation; both launches are new servers.
        with bench.server(case.owner, "restart") as (base, pid):
            tour = Tour(bench, base + case.route, pid)
            check_position(tour.view, case, 24, case.head, draft_version=0)
            before = outcomes(tour.view, case)
            header_path = "/saved-revisions/" + case.head
            prior = tour.request("old_head_retained", "GET", header_path, 200, phase="before_transition")
            require(prior["root"] == case.root and prior["is_branch_head"],
                    "Input revision did not own the original HEAD")
            tour.advance("transition", "synthetic-density-w24-w25")
            require(not tour.view["saved"] and tour.view["draft_version"] == 1
                    and tour.view["saved_head_revision_id"] == case.head
                    and tour.view["state"]["week"]["week"] == 25,
                    "Advance did not create an authentic W25 Working Draft")
            tour.save("w25-saved")
            saved = tour.view
            head = saved["saved_head_revision_id"]
            check_position(saved, case, 25, head, draft_version=1)
            require(outcomes(saved, case) == before, "W25 changed old match, award or contribution rows")
            saved_header = tour.request("old_head_retained", "GET", "/saved-revisions/" + head, 200,
                                        phase="verify_new_head")
            require(saved_header["parent_revision_id"] == case.head and saved_header["parent_root"] == case.root,
                    "Saved W25 does not descend from exact W24")
            root = saved_header["root"]
        counters = {}
        if profile:
            counters["transition"] = log_profile(ledger)
            ledger.unlink()  # Owned measurement file; the cold subprocess opens a fresh one.
        require(exact_checkpoint(path, case.run, case.branch, head, root) == case.revisions + 1,
                "Expected one new Save after the clean W24 bookmark")
        with bench.server(case.owner, "restart") as (base, pid):
            tour = Tour(bench, base + case.route, pid)
            cold = tour.view
            check_position(cold, case, 25, head, draft_version=0)
            require(cold == {**saved, "draft_version": 0} and outcomes(cold, case) == before,
                    "W25 cold restart changed the exact Saved projection")
            require(tour.request("old_head_retained", "GET", header_path, 200, phase="verify_earlier_head") ==
                    {**prior, "is_branch_head": False}, "The original W24 Saved revision is no longer exact")
        if profile:
            counters["cold"] = log_profile(ledger)
            require(
                [item["operation"] for item in counters["transition"]] ==
                ["server_startup", "inspect", "old_head_retained", "preview", "execute", "inspect",
                 "save", "inspect", "old_head_retained"]
                and [item["operation"] for item in counters["cold"]] == ["server_startup", "inspect", "old_head_retained"],
                "Unexpected profiler request sequence",
            )
        bench.files("w25-cold-and-closed")
        return {
            "editions": case.editions, "played_matches": case.matches, "rallies": case.rallies,
            "old_projection_sha256": json_sha(before), "cold_saved_projection_sha256": json_sha(cold),
            "w24_sha256": case.sha, "w24_head": case.head, "w24_root": case.root,
            "w25_head": head, "w25_root": root, "w25_revisions": case.revisions + 1,
            "operations": bench.operations, "servers": bench.servers, "storage": bench.storage,
            "parent_ledger_instrumentation": counters,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eight", required=True, type=Path, help="Exact persisted W24 8-Edition synthetic checkpoint")
    parser.add_argument("--sixteen", required=True, type=Path, help="Exact persisted W24 16-Edition synthetic checkpoint")
    parser.add_argument("--tmp-dir", type=Path, help="Parent for the sole owned temporary copy per arm")
    parser.add_argument("--profile-ledger", action="store_true", help="Opt in to additional parent ledger counters")
    args = parser.parse_args()
    require(__debug__, "Use a non-optimized Python interpreter for existing benchmark checks")
    for path, case in ((args.eight, EIGHT), (args.sixteen, SIXTEEN)):
        original = path.absolute()
        try:
            result = episode(original, case, profile=args.profile_ledger, parent=args.tmp_dir)
        finally:
            check_source(original, case.sha)
        print(json.dumps({
            "schema": "gen2.density-week-transition.v1",
            "source_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
            "profiler_enabled": args.profile_ledger, "source_unchanged": True, **result,
        }, sort_keys=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
