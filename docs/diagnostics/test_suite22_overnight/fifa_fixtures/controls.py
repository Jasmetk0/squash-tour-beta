"""Run FIFA fixture fault controls only in disposable exports of exact Git commits."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from series import workspace

from scripts.profile_native_week_ab import exact_commit, file_sha, require, write
from tools.check_fast_ci_python_lock import main as verify_lock

# The control mutations and reports belong to this reviewed pair only.
BASELINE = "642e209574408af660c8c44713e6e6133812aad9"
CANDIDATE = "4f3cdc29642c312c64b47eb37a04880184b11782"
RANKING = "tests/application/test_fifa_2023_ranking_outcome_validation.py"
RULES = [
    "test_competition_outcome_audit_keeps_review_and_heldout_separate",
    "test_heldout_ranking_outcomes_do_not_enter_model_component_provenance",
]
COUNTRY = "tests/application/test_fifa_country_calibration_signals.py"
SIGNALS = [
    "test_calibration_signals_cover_all_earth_countries_without_zero_filling",
    "test_big_count_signals_match_population_normalised_source_facts",
]


@contextmanager
def export(commit):
    require(commit in (BASELINE, CANDIDATE), "Unknown experiment commit")
    exact_commit(commit)
    with tempfile.TemporaryDirectory() as temp:
        dest = Path(temp).resolve()
        with subprocess.Popen(
            ["git", "archive", "--format=tar", commit, "--"], stdout=subprocess.PIPE
        ) as archive:
            with tarfile.open(fileobj=archive.stdout, mode="r|") as files:
                files.extractall(dest, filter="data")
            archive.communicate()
            require(archive.returncode == 0, "Incomplete export")
        yield dest


@contextmanager
def inject(root, relative, before, extra):
    path = root / relative
    original = path.read_text(encoding="utf-8")
    require(original.count(before) == 1, "Expected exactly one fault location")
    evidence = {"path": relative, "original": file_sha(path)}
    try:
        path.write_text(original.replace(before, extra + before), encoding="utf-8")
        evidence["injected"] = file_sha(path)
        yield evidence
    finally:
        path.write_text(original, encoding="utf-8")
        require(file_sha(path) == evidence["original"], "Incomplete rollback")


@dataclass(frozen=True)
class Expectation:
    failure: str | None = None
    message: str | None = None
    interrupted: bool = False


def verify_cases(path, tests, failure):
    cases = list(ET.parse(path).iter("testcase"))
    require([case.attrib["name"] for case in cases] == tests, "Missing cases")
    failures = [case.attrib["name"] for case in cases if case.find("failure") is not None]
    require(failures == ([failure] if failure else []), "Wrong failures")
    for case in cases:
        require(case.find("skipped") is None, "Skipped case")
        require(case.find("error") is None, "Setup failure")


SUCCESS = Expectation()


def exercise(root, module, tests, expectation=SUCCESS):
    nodes = [f"{module}::{test}" for test in tests]
    with tempfile.TemporaryDirectory(dir=root) as temp:
        junit = Path(temp) / "results.xml"
        args = [
            sys.executable,
            "-m",
            "pytest",
            "-vv",
            *nodes,
            "--junitxml",
            str(junit),
            "--basetemp",
            str(Path(temp) / "pytest"),
            "-o",
            f"cache_dir={temp}/cache",
        ]
        env = dict(os.environ, PYTHONPATH="src:.", PYTHONDONTWRITEBYTECODE="1")
        proc = subprocess.run(
            args,
            cwd=root,
            check=False,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        rc = 2 if expectation.interrupted else int(expectation.failure is not None)
        message = expectation.message
        require(
            proc.returncode == rc and (not message or message in proc.stdout),
            proc.stdout[-2500:],
        )
        if not expectation.interrupted:
            verify_cases(junit, tests, expectation.failure)
        return {
            "nodes": nodes,
            "pytest_exit": rc,
            "interrupted": expectation.interrupted,
            "failed": expectation.failure,
            "verified_message": message,
        }


def check_offline_proof(checkout, baseline):
    from fixtures import BUILDERS
    from proof import check_source

    from scripts.profile_native_week_ab import git

    before = git("show", f"{baseline}:{RANKING}")
    after = (checkout / RANKING).read_text(encoding="utf-8")
    check_source(RANKING, BUILDERS[RANKING], before, after)
    cases = {
        "hidden_test": ("def " + RULES[1], "def hidden_" + RULES[1], "tests differ"),
        "missing_assertion": (
            'assert ranking_id not in country["competition_component_observation_ids"]',
            "pass",
            "changed test body",
        ),
        "wrong_fixture": (
            "report_copies(build_audit())",
            "report_copies(build_index())",
            "unexpected module change",
        ),
        "changed_marker": (
            "pytest.mark.pr_critical",
            "pytest.mark.smoke",
            "unexpected module change",
        ),
    }
    rejected = {}
    for name, (pattern, changed, expected) in cases.items():
        require(after.count(pattern) == 1, "Unexpected case pattern")
        try:
            check_source(
                RANKING, BUILDERS[RANKING], before, after.replace(pattern, changed)
            )
        except ValueError as exc:
            require(expected in str(exc), f"{name}: wrong rejection")
            rejected[name] = str(exc)
        else:
            raise ValueError(f"{name}: lost regression guard")
    return rejected


def review(commit, candidate, baseline):
    evidence = {}
    with export(commit) as checkout:
        with inject(
            checkout,
            "scripts/audit_fifa_competition_against_2023_ranking.py",
            '    return {\n        "schema_version": "fifa_competition_outcome_validation.v1",',
            '    row = groups["held_out_validation"]["countries"][0]\n'
            '    row["competition_component_observation_ids"].append(row["ranking_observation_id"])\n',
        ) as fault:
            evidence["heldout_leakage"] = {
                **fault,
                **exercise(
                    checkout,
                    RANKING,
                    RULES,
                    Expectation(RULES[1], "assert ranking_id not in"),
                ),
            }
        with inject(
            checkout,
            COUNTRY,
            "def test_big_count_signals_match_population_normalised_source_facts(",
            '    result["countries"]["CZE"]["participation_intensity_2006"]["signal_value"] = -1\n'
            '    raise RuntimeError("consumer stopped after mutation")\n\n\n',
        ) as fault:
            evidence["failed_consumer"] = {
                **fault,
                **exercise(
                    checkout,
                    COUNTRY,
                    SIGNALS,
                    Expectation(SIGNALS[0], "consumer stopped after mutation"),
                ),
            }
        if candidate:
            evidence["offline_guard"] = check_offline_proof(checkout, baseline)
            with inject(
                checkout,
                "scripts/build_fifa_country_calibration_signals.py",
                '    return {\n        "schema_version": "fifa_country_calibration_signals.v2",',
                '    raise KeyboardInterrupt("preparation interrupted")\n',
            ) as fault:
                evidence["interrupted"] = {
                    **fault,
                    **exercise(
                        checkout,
                        COUNTRY,
                        [SIGNALS[1]],
                        Expectation(message="preparation interrupted", interrupted=True),
                    ),
                }
            with ThreadPoolExecutor(max_workers=2) as pool:
                tasks = [
                    pool.submit(exercise, checkout, COUNTRY, [SIGNALS[1]])
                    for _ in range(2)
                ]
                evidence["parallel_retry"] = [task.result() for task in tasks]
    return evidence


def standalone(baseline, candidate, directory):
    from fixtures import BUILDERS
    from proof import contracts

    rows = []
    with export(candidate) as checkout:
        for path, builder in BUILDERS.items():
            cases = contracts(path, builder, baseline, candidate)["using_copy"]
            for node in cases:
                rows.append(exercise(checkout, path, [node]))
                print(f"{len(rows)} checked, {node}", flush=True)
    require(len(rows) == 27, "Expected every consumer of a report copy")
    write(directory / "standalone.json", {"candidate": candidate, "cases": rows})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--standalone",
        action="store_true",
        help="one fresh process per consumer instead of faults",
    )
    args = parser.parse_args()
    verify_lock()
    require(sys.flags.optimize == 0, "Assertions required")
    output = workspace() / ("singles" if args.standalone else "controls")
    output.mkdir(mode=0o700)
    if args.standalone:
        standalone(BASELINE, CANDIDATE, output)
        sys.exit(0)
    for commit in (BASELINE, CANDIDATE):
        print(f"Testing {commit}", flush=True)
        write(
            output / f"{commit}.json",
            review(commit, commit == CANDIDATE, BASELINE),
        )
