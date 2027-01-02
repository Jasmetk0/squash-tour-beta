"""Run the tests of the Branch change with one profile and name every failure and skip.

    python tools/gen2_phase2/switch_acceptance_tests.py TREE REPORT off|fast|fast-verify|python [--workers 2]

``python`` is ``fast`` in a tree without the compiled module; remove the module first.
It passes only when exactly the known tests fail or are skipped. Those fail on ``buuk`` too:
they expect the finished tournaments on the page, which ``fast`` reads when they are opened.
Every file runs in its own pytest. Nothing is run a second time.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ElementTree
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FILES = """tests/experiment_gen2/test_gen2_strict_events.py
tests/api/test_gen2_managed_branch_switch.py
tests/api/test_gen2_saved_reader.py
tests/api/test_gen2_page_read_scope.py
tests/api/test_gen2_closed_seasons.py
tests/api/test_gen2_managed_fork.py
tests/api/test_gen2_viewer_entry_integrity.py
tests/api/test_gen2_managed_released_career.py
tests/api/test_gen2_admin_failed_start.py
tests/api/test_gen2_saved_seasons.py
tests/api/test_gen2_saved_entries_lookup_reuse.py
tests/experiment_gen2/test_native_module.py""".split()
CLOSED = "tests.api.test_gen2_closed_seasons::"
ON_PAGE = {CLOSED + "test_closed_editions_are_read_when_opened_and_equal_the_full_history",
           CLOSED + "test_matches_held_in_the_active_window_do_not_read_the_whole_career"}
FAILING = {"off": set(), "fast": ON_PAGE, "fast-verify": ON_PAGE, "python": ON_PAGE}


def run(tree, folder, file, environment):
    report = folder / (Path(file).stem + ".xml")
    started = time.perf_counter()
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-o", "addopts=", "-q", "-rs", "-p", "no:cacheprovider", "--tb=short",
         f"--basetemp={folder / Path(file).stem}", f"--junitxml={report}", file],
        cwd=tree, env=environment, check=False, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        encoding="utf-8", errors="replace")
    shutil.rmtree(folder / Path(file).stem, ignore_errors=True)
    seconds = round(time.perf_counter() - started)
    rows = {"passed": [], "failed": [], "skipped": []}
    if report.exists():
        for case in ElementTree.parse(report).iter("testcase"):
            name = f"{case.get('classname')}::{case.get('name')}"
            kinds = {child.tag for child in case}
            rows["failed" if kinds & {"failure", "error"} else "skipped" if "skipped" in kinds else "passed"].append(name)
    if done.returncode not in (0, 1) or not any(rows.values()):
        rows["failed"].append(f"{file}: pytest ended with {done.returncode}")
    print(f"{seconds:4d} s  {len(rows['passed'])} passed, {len(rows['failed'])} failed, {len(rows['skipped'])} skipped  {file}",
          flush=True)
    return {"file": file, "seconds": seconds, **rows, "text": done.stdout}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("tree", type=lambda text: Path(text).resolve())
    parser.add_argument("report", type=lambda text: Path(text).resolve())
    parser.add_argument("profile", choices=tuple(FAILING))
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    environment = {name: value for name, value in os.environ.items() if not name.startswith(("SQUASH_GEN2_", "G2_"))}
    environment |= {"PYTHONPATH": os.pathsep.join((str(args.tree / "src"), str(args.tree))), "PYTHONUTF8": "1"}
    if args.profile != "off":
        environment["SQUASH_GEN2_PROFILE"] = "fast" if args.profile == "python" else args.profile
    built = list((args.tree / "src/beta_engine/experiment_gen2").glob("_g2_canonical*.[ps][yo]*"))
    if bool(built) is (args.profile == "python"):
        parser.error(f"compiled module: {[path.name for path in built]}")
    with tempfile.TemporaryDirectory(prefix="g2acc", ignore_cleanup_errors=True) as folder:
        with ThreadPoolExecutor(args.workers) as pool:
            results = list(pool.map(lambda file: run(args.tree, Path(folder), file, environment), FILES))
    found = {kind: {name for row in results for name in row[kind]} for kind in ("passed", "failed", "skipped")}
    new, gone = found["failed"] - FAILING[args.profile], FAILING[args.profile] - found["failed"]
    for row in results:
        if new & set(row["failed"]) or "pytest ended" in str(row["failed"]):
            print(f"\n==== {row['file']}\n{row['text'][-12000:]}")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({"profile": args.profile, **{kind: sorted(names) for kind, names in found.items()},
                                       "seconds": {row["file"]: row["seconds"] for row in results}}, indent=1),
                           encoding="utf-8")
    print(f"\n{args.profile}: {len(found['passed'])} passed, known failures {len(FAILING[args.profile]) - len(gone)}, "
          f"new failures {sorted(new)}, known ones that passed {sorted(gone)}")
    print("skipped:", *sorted(found["skipped"]), sep="\n  ")
    # With the module every test of lent events has to run. Without it only tests that need the module may be skipped.
    if new or gone or (found["skipped"] and args.profile != "python"):
        raise SystemExit("NOT ACCEPTED")
    print("ACCEPTED")


if __name__ == "__main__":
    main()
