"""List exact local pytest commands for #2481. No workflow or CI selection changes."""

import argparse
from collections import defaultdict
from pathlib import Path
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
LL = "tests/api/test_gen2_ordinary_lucky_losers.py"
REPAIR = "tests/api/test_gen2_l5_post_draw_repair_e2e.py"
VOLUME = "tests/api/test_gen2_ordinary_template_volume.py"
CAMPAIGN = "tests/api/test_gen2_ordinary_template_large_campaign.py"
GROUPS = {
    "draw": (
        "tests/domain/test_atp_fallback_occupancy.py",
        "tests/experiment_gen2/test_entry_draw_snapshot.py",
        LL,
        "tests/api/test_gen2_ordinary_template_l5_bulletin.py::test_opening_saved_record_cannot_be_substituted",
        "tests/api/test_gen2_native_entry_portfolio.py::test_simultaneous_conflicting_draws_do_not_choose_a_winner",
        "tests/application/test_lucky_loser_authoritative_close.py",
        "tests/domain/test_phase_lucky_loser_reference.py",
    ),
    "saved": (REPAIR, "tests/api/test_gen2_s_draw_replay.py"),
    "recovery": (
        "tests/experiment_gen2/test_s_recovery.py",
        "tests/experiment_gen2/test_recovery_career.py",
        "tests/experiment_gen2/test_load_readers.py",
        "tests/experiment_gen2/test_archive_workers.py",
    ),
    "idempotence": (
        "tests/experiment_gen2/test_calendar_tour_contracts.py",
        "tests/api/test_gen2_managed_recovery.py",
    ),
    "replay": (
        "tests/experiment_gen2/test_gen2_legacy_saved_rng.py",
        "tests/experiment_gen2/test_replay_segments.py",
        "tests/experiment_gen2/test_replay_cache_retention.py",
    ),
    "cross-run": (
        "tests/application/test_cross_run_compare_acceptance.py",
        "tests/api/test_gen2_ordinary_template_w1_play.py::test_valid_draw_cannot_cross_run_or_edition_review",
        "tests/application/test_saved_revision_branch_creation.py::test_cross_run_source_revision_is_rejected_without_mutation",
    ),
    "f": (
        "tests/experiment_gen2/test_reader_children.py",
        "tests/experiment_gen2/test_grouped_finals_match_history.py",
        "tests/experiment_gen2/test_admin_projection_career.py",
    ),
    "m": (
        "tests/domain/test_match_core_fast_paths.py",
        "tests/experiment_gen2/test_gen2_match_rng.py",
        "tests/experiment_gen2/test_gen2_sport_rng_v3.py",
    ),
    "math": (
        "tests/experiment_gen2/test_gen2_native_sport_math.py",
        "tests/experiment_gen2/test_gen2_match_rounding.py",
    ),
    # Keep both consumers of each expensive module fixture in ONE invocation.
    "volume": (VOLUME,),
    "large": (CAMPAIGN,),
}


# Product paths in the reviewed S, F and M slices. Unknown production changes
# require triage instead of silently reporting an empty test selection.
IMPACT = {
    "experiment_gen2/math_fast.hpp": ("math", "replay"),
    "domain/tournaments/draw_input_authority.py": ("draw", "saved", "idempotence", "replay", "cross-run"),
    **{f"experiment_gen2/{module}.py": ("f", "recovery", "saved", "replay") for module in (
        "active_read", "archive_workers", "closed_seasons", "edition_inspection", "finals_ahead",
        "history_lookup", "inspection_budget", "inspection_workers", "load_readers", "match_rng", "snapshot_scan",
    )},
    **{f"domain/matches/{module}.py": ("m", "saved", "replay") for module in (
        "canonical_text", "content_hash", "match_engine", "rally_segments", "stamina",
    )},
}


def changed_groups(base):
    paths = subprocess.check_output(
        ["git", "diff", "--no-renames", "--name-only", "-z", "--end-of-options", base, "HEAD", "--", "src", "tests"],
        text=True, cwd=ROOT,
    ).split("\0")
    selected = []
    tests = defaultdict(list)
    for group, nodes in GROUPS.items():
        for node in nodes:
            tests[node.partition("::")[0]].append(group)
    for path in filter(None, paths):
        groups = tests.get(path) or IMPACT.get(path.removeprefix("src/beta_engine/"))
        if not groups:
            raise ValueError(f"Unmapped change: {path}. Review the test plan.")
        selected.extend(groups)
    return selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("groups", nargs="*", help=", ".join(GROUPS))
    parser.add_argument("--since", metavar="BASE", help="add groups for committed changes between BASE and HEAD")
    parser.add_argument("--run", action="store_true", help="execute sequentially, including any requested long scenarios")
    args = parser.parse_args()
    try:
        groups = args.groups + (changed_groups(args.since) if args.since else [])
    except ValueError as error:
        parser.error(str(error))
    if not groups or set(groups) - GROUPS.keys():
        parser.error("choose one or more groups from " + ", ".join(GROUPS))
    rc = 0
    for group in dict.fromkeys(groups):
        command = [sys.executable, "-m", "pytest", "-o", "addopts=", "-q", "-ra", "--durations=10", *GROUPS[group]]
        print(shlex.join(command), flush=True)
        if args.run:
            status = subprocess.run(command, cwd=ROOT).returncode
            if status < 0:
                return 128 - status
            if status == 2:
                return status
            rc = rc or status
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
