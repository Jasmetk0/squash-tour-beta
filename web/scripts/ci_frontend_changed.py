"""Run changed frontend tests and broaden shared inputs to full Vitest."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections import Counter, deque
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

FULL = ("npm", "run", "test", "--", "--no-passWithNoTests")
STABLE = (
    "src/test/faxReferenceFixture.test.ts",
    "src/components/Layout.test.tsx",
    "src/pages/admin/AdminHomePage.test.tsx",
    "src/viewer/ViewerProductRunRouteContext.test.tsx",
    "src/pages/AdminRankingCandidatesPage.test.tsx",
    "src/pages/RankingPreparationPanel.test.tsx",
    "src/pages/RankingSavePanel.test.tsx",
    "src/api/rankingPreparation.test.ts",
    "src/pages/AdminRunBranchesPage.test.tsx",
    "src/admin/AdminBranchContext.test.tsx",
    "src/admin/AdminTimeContext.test.tsx",
    "src/App.runtimeSmoke.test.tsx",
    "src/pages/RunSimulationPage.historical.test.tsx",
    "src/pages/MatchTestLabPage.test.tsx",
)
VITEST = "4.1.12"



def git(*args: str) -> bytes:
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", "..", *args], timeout=30
    )


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def fields(*args: str) -> list[str]:
    raw = git(*args)
    require(raw.endswith(b"\0"), "Missing or incomplete Git output")
    return raw[:-1].decode().split("\0")


def direct_test(path: str) -> bool:
    return path.startswith("web/src/") and path.endswith((".test.ts", ".test.tsx"))


@dataclass(frozen=True)
class PullRequest:
    base: str
    head: str
    checkout: str
    count: str

    def tracked_paths(self) -> set[str]:
        pins = self.base, self.head, self.checkout
        require(
            all(re.fullmatch("[0-9a-f]{40}", pin) for pin in pins), "Missing PR pins"
        )
        require(
            git("rev-parse", "--verify", "HEAD").decode().strip() == self.checkout,
            "Wrong checkout",
        )
        header = git("cat-file", "commit", self.checkout).split(b"\n\n", 1)[0]
        parents = [
            row[7:].decode()
            for row in header.splitlines()
            if row.startswith(b"parent ")
        ]
        require(
            parents == [self.base, self.head] and self.base != self.head,
            "Wrong PR parents",
        )
        git("cat-file", "-e", self.head + "^{commit}")
        entries = fields("ls-files", "-v", "-z")
        require(all(row.startswith("H ") for row in entries), "Hidden index entries")
        require(
            not git(
                "status",
                "--porcelain",
                "-z",
                "--untracked-files=normal",
                "--ignore-submodules=none",
            ),
            "Modified checkout",
        )
        return {row[2:] for row in entries}

    def changes(self) -> tuple[list[tuple[str, str]], bool]:
        tail = "--name-status", "-z", self.base, self.checkout, "--"
        data = deque(fields("diff", "--no-ext-diff", "--find-renames", *tail))
        rows = []
        count = 0
        lost_test = False
        while data:
            status = data.popleft()
            # Count a rename once but retain the old path, including moves out of web/src.
            if re.fullmatch(r"R(?:0[5-9][0-9]|100)", status):
                old = data.popleft()
                rows.append(("D", old))
                lost_test |= direct_test(old) and not direct_test(data[0])
                status = "A"
            require(status in ("A", "M", "D"), "Unsupported Git change")
            path = data.popleft()
            lost_test |= status == "D" and direct_test(path)
            rows.append((status, path))
            count += 1
        require(str(count) == self.count, "Incomplete PR diff")
        # A same-count substitution must not become a legitimate empty test list.
        tree = iter(fields("diff-tree", "--no-commit-id", "-r", "--no-renames", *tail))
        require(
            sorted(rows) == sorted(zip(tree, tree, strict=True)),
            "Inconsistent Git paths",
        )
        return rows, lost_test


def materialized(path: Path) -> bool:
    return path.is_file() and not path.is_symlink()


def target_for(path: str, tracked: set[str], *, deleted: bool) -> str | None:
    name = path.removeprefix("web/")
    require(path.isprintable(), "Invalid source path")
    if not deleted:
        require(path in tracked and materialized(Path(name)), "Missing source")
    stem, extension = name.rsplit(".", 1)
    candidate = name if stem.endswith(".test") else f"{stem}.test.{extension}"
    target = Path(candidate)
    if "web/" + candidate in tracked:
        require(materialized(target), "Missing test file")
        return candidate
    require(not target.exists() and not target.is_symlink(), "Untracked test file")
    print(f"No materialized same-extension test for {path}")
    return None


def needs_full_suite(path: str) -> bool:
    # A same-basename test proves neither cross-file importers nor shared
    # setup/styles/config isolation. Even a direct test may be raw-imported
    # by another test (e.g. ViewerPhase1FinalReleaseGuard).
    return path.startswith(("web/", "config/world_packages/")) or path in {
        ".github/workflows/ci.yml",
        "docs/viewer_phase_1_manual_qa.md",
    }


def changed_tests(pr: PullRequest) -> tuple[list[str], bool, bool]:
    tracked = pr.tracked_paths()
    # Vitest's scoped filename filter can exit successfully if some, but
    # not all, supplied files are missing. Preserve the entire reviewed
    # frontend baseline on both the proven full and compatibility paths.
    missing_stable = [
        path for path in STABLE
        if f"web/{path}" not in tracked or not materialized(Path(path))
    ]
    require(not missing_stable, f"Missing stable frontend tests: {', '.join(missing_stable)}")
    tests = set()
    require_full = False
    rows, lost_test = pr.changes()
    for status, path in rows:
        require_full |= needs_full_suite(path)
        if not path.startswith("web/src/") or not path.endswith((".ts", ".tsx")):
            continue
        deleted = status == "D"
        # Even a removed source may leave an explicit colocated test behind.
        candidate = target_for(path, tracked, deleted=deleted)
        if candidate:
            tests.add(candidate)
    return sorted(tests), require_full, lost_test


def read_report(path: Path):
    # Small private outputs, never a path supplied by test names or PR events.
    require(
        materialized(path) and 0 < path.stat().st_size <= 16 * 1024 * 1024,
        "Missing or invalid Vitest evidence file",
    )
    def unique_keys(pairs):
        row = dict(pairs)
        require(len(row) == len(pairs), "Duplicate Vitest evidence fields")
        return row

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)


def supports_combined_run() -> bool:
    # A custom npm script/hook or different Vitest schema is not covered by
    # this proof. In those cases retain the exact original run structure.
    try:
        scripts = json.loads(Path("package.json").read_text())["scripts"]
        locked = json.loads(Path("package-lock.json").read_text())["packages"]["node_modules/vitest"]
        installed = json.loads(Path("node_modules/vitest/package.json").read_text())
        return (
            scripts.get("test") == "vitest run"
            and not {"pretest", "posttest"}.intersection(scripts)
            and installed["version"] == locked["version"] == VITEST
        )
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return False


def result_path(value: str, root: Path) -> str:
    require(isinstance(value, str) and Path(value).is_absolute(), "Invalid Vitest test path")
    path = Path(value)
    require(path == path.resolve() and path.is_relative_to(root), "Unexpected Vitest test path")
    return path.relative_to(root).as_posix()


class UnsupportedProof(ValueError):
    """An explicitly supported legacy scope that cannot use this receipt."""


def collected_cases(expected, root: Path) -> Counter:
    require(isinstance(expected, list) and bool(expected), "Missing active frontend test inventory")
    collected = Counter()
    named_projects = False
    for row in expected:
        # The pinned list CLI includes projectName, but the JSON execution
        # reporter doesn't. Such a scope must keep the original separate runs.
        require(
            isinstance(row, dict) and set(row) <= {"name", "file", "location", "projectName"}
            and isinstance(row.get("name"), str) and bool(row["name"]),
            "Unsupported Vitest test inventory",
        )
        if "projectName" in row:
            require(isinstance(row["projectName"], str) and bool(row["projectName"]),
                    "Invalid Vitest project identity")
            named_projects = True
        collected[result_path(row.get("file"), root), row["name"]] += 1
    if named_projects:
        raise UnsupportedProof("named Vitest projects")
    return collected


def verify_combined_run(collected: Counter, completed, required: list[str], root: Path) -> None:
    files = {path for path, _ in collected}
    require(
        isinstance(completed, dict) and completed.get("success") is True
        and isinstance(completed.get("testResults"), list),
        "Missing successful full Vitest result",
    )
    actual = Counter()
    outcomes = Counter()
    seen = set()
    wholly_disabled = set()
    for row in completed["testResults"]:
        require(isinstance(row, dict), "Invalid Vitest suite result")
        path = result_path(row.get("name"), root)
        require(path not in seen and row.get("status") == "passed", "Duplicate or failed Vitest result")
        seen.add(path)
        tests = row.get("assertionResults")
        require(isinstance(tests, list), "Missing assertion results")
        if tests and all(isinstance(test, dict) and test.get("status") in ("skipped", "todo")
                         for test in tests):
            wholly_disabled.add(path)
        for test in tests:
            require(
                isinstance(test, dict) and test.get("status") in ("passed", "skipped", "todo"),
                "Invalid or incomplete Vitest assertion result",
            )
            outcomes[test["status"]] += 1
            if path not in files or test["status"] in ("skipped", "todo"):
                continue  # The pinned list command omits declared skips and todos.
            require(
                isinstance(test.get("ancestorTitles"), list) and isinstance(test.get("title"), str)
                and isinstance(test.get("duration"), (int, float))
                and not isinstance(test["duration"], bool) and isfinite(test["duration"])
                and test["duration"] >= 0
                and test.get("status") == "passed",
                "A required frontend case did not complete successfully",
            )
            parts = [*test["ancestorTitles"], test["title"]]
            require(all(isinstance(part, str) and " > " not in part for part in parts),
                    "Ambiguous Vitest case identity")
            actual[path, " > ".join(parts)] += 1
    totals = {
        "numTotalTests": sum(outcomes.values()),
        "numPassedTests": outcomes["passed"],
        "numFailedTests": 0,
        "numPendingTests": outcomes["skipped"],
        "numTodoTests": outcomes["todo"],
    }
    require(
        all(type(completed.get(name)) is int and completed[name] == count for name, count in totals.items()),
        "Inconsistent full Vitest report counts",
    )
    require(collected == actual, "Full Vitest did not execute the exact targeted frontend cases")
    missing = set(required) - files
    if missing and missing <= wholly_disabled:
        raise UnsupportedProof("wholly disabled targeted test file")
    require(not missing, "Vitest did not collect every required frontend test file")
    digest = sha256(json.dumps(sorted(collected.items()), separators=(",", ":")).encode("utf-8")).hexdigest()
    print(f"Verified {sum(collected.values())} targeted cases in {len(files)} files against "
          f"{totals['numPassedTests']} passed full-run cases; target SHA-256={digest}", flush=True)


def combined_run(targets: list[str]) -> None:
    with TemporaryDirectory(prefix="frontend-tests-", dir=os.environ["RUNNER_TEMP"]) as folder:
        expected = Path(folder) / "expected.json"
        completed = Path(folder) / "completed.json"
        # --offline and --no ensure npm cannot fetch a replacement runner.
        subprocess.run(["npm", "exec", "--offline", "--no", "--", "vitest", "list",
                        f"--json={expected}", *targets], check=True)
        collected = collected_cases(read_report(expected), Path.cwd())
        subprocess.run([*FULL, "--reporter=default", "--reporter=json",
                        f"--outputFile.json={completed}"], check=True)
        verify_combined_run(collected, read_report(completed), targets, Path.cwd())


def run_scoped_tests(tests: list[str], require_full: bool) -> None:
    if require_full and supports_combined_run():
        print("Run all frontend tests with exact stable/targeted case coverage", flush=True)
        try:
            combined_run(list(dict.fromkeys([*STABLE, *tests])))
        except UnsupportedProof as limitation:
            print(f"Keep original separate frontend runs: {limitation}", flush=True)
        else:
            return
    subprocess.run(["npm", "run", "test", "--", *STABLE], check=True)
    try:
        if tests:
            subprocess.run(["npm", "run", "test", "--", *tests], check=True)
    finally:
        if require_full:
            print("Frontend input without dependency proof. Adding full Vitest.", flush=True)
            subprocess.run(FULL, check=True)


def main() -> None:
    pr = PullRequest(
        *(
            os.environ.get(key, "")
            for key in ("BASE_SHA", "HEAD_SHA", "GITHUB_SHA", "CHANGED_FILES")
        )
    )
    try:
        tests, require_full, lost_test = changed_tests(pr)
    except Exception:
        print(
            "Cannot prove the changed paths. Running full Vitest and failing this step.",
            flush=True,
        )
        subprocess.run(FULL, check=True)
        raise
    run_scoped_tests(tests, require_full)
    require(not lost_test, "Removed direct frontend test without a test destination")
    if not tests and not require_full:
        print("Verified diff has no changed or colocated frontend tests.")
    pr.tracked_paths()
    # Written only after successful execution and a final checkout check.
    os.write(3, pr.checkout.encode("ascii"))


if __name__ == "__main__":
    require(len(sys.argv) == 1, "The selector takes no path arguments")
    main()
