"""Run changed frontend tests and broaden shared inputs to full Vitest."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections import deque
from dataclasses import dataclass
from pathlib import Path

FULL = ("npm", "run", "test", "--", "--no-passWithNoTests")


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
    try:
        if tests:
            subprocess.run(["npm", "run", "test", "--", *tests], check=True)
    finally:
        if require_full:
            print("Frontend input without dependency proof. Adding full Vitest.", flush=True)
            subprocess.run(FULL, check=True)
    require(not lost_test, "Removed direct frontend test without a test destination")
    if not tests and not require_full:
        print("Verified diff has no changed or colocated frontend tests.")
    pr.tracked_paths()
    # Written only after successful execution and a final checkout check.
    os.write(3, pr.checkout.encode("ascii"))


if __name__ == "__main__":
    require(len(sys.argv) == 1, "The selector takes no path arguments")
    main()
