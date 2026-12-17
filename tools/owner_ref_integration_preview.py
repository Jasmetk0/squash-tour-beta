"""Report local Git ref compatibility without merging or changing a checkout."""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

_SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


def git(repo, *args, allowed=(0,)):
    result = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True,
        check=False,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
    )
    if result.returncode not in allowed:
        raise ValueError(f"Git {args[0]} returned {result.returncode}: "
                         f"{result.stderr.decode(errors='replace').strip()}")
    return result


def commit(repo, ref):
    return git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").stdout.decode().strip()


def changed_paths(repo, base, tip):
    data = git(repo, "diff", "--no-ext-diff", "--no-renames", "--name-only", "-z", base, tip, "--").stdout
    return {os.fsdecode(path) for path in data.split(b"\0") if path}


def inspect(repo, base, target, expected):
    candidate, owner = commit(repo, base), commit(repo, target)
    if owner != expected:
        raise ValueError(f"Ref drift for {target}: observed {owner}, expected {expected}")
    merge_base = git(repo, "merge-base", "--all", candidate, owner).stdout.decode().strip()
    if not _SHA.fullmatch(merge_base):
        raise ValueError(f"No unique usable merge base for {target}")
    ahead, behind = map(int, git(repo, "rev-list", "--left-right", "--count",
                                f"{candidate}...{owner}").stdout.split())
    overlapping = changed_paths(repo, merge_base, candidate) & changed_paths(repo, merge_base, owner)
    preview = git(repo, "merge-tree", "--write-tree", "--name-only", "-z", candidate, owner, allowed=(0, 1))
    fields = preview.stdout.split(b"\0")
    tree = fields[0].decode(errors="replace")
    if not _SHA.fullmatch(tree) or fields[-1] != b"":
        raise ValueError(f"No usable merge-tree output for {target}: "
                         f"{preview.stderr.decode(errors='replace').strip()}")
    conflicts = []
    if preview.returncode:
        # --name-only -z lists all conflicted paths before an empty record,
        # followed by Git's human-facing detail records.
        try:
            delimiter = fields.index(b"", 1)
        except ValueError as exc:
            raise ValueError(f"Incomplete conflict records for {target}") from exc
        conflicts = [os.fsdecode(path) for path in fields[1:delimiter]]
        if not conflicts:
            raise ValueError(f"Git reported a conflict, but supplied no paths for {target}")
    return {
        "ref": target, "owner_commit": owner, "merge_base": merge_base,
        "candidate_only_commits": ahead, "owner_only_commits": behind,
        "status": "conflict" if conflicts else "clean_tree_only",
        "preview_tree": tree, "overlap_paths": sorted(overlapping),
        "conflict_paths": sorted(set(conflicts)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--candidate", required=True, help="exact candidate commit, not a mutable ref")
    parser.add_argument("--owner", action="append", required=True, metavar="LOCAL_REF=EXACT_COMMIT")
    args = parser.parse_args()
    try:
        if not _SHA.fullmatch(args.candidate) or commit(args.repo, args.candidate) != args.candidate:
            raise ValueError("Provide the complete candidate commit SHA")
        owners = {}
        for spec in args.owner:
            ref, sep, expected = spec.partition("=")
            if not ref.startswith("refs/") or not sep or not _SHA.fullmatch(expected) or ref in owners:
                raise ValueError("Each owner must be a unique LOCAL_REF=EXACT_COMMIT")
            owners[ref] = expected
        results = [inspect(args.repo, args.candidate, ref, expected) for ref, expected in sorted(owners.items())]
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2
    print(json.dumps({"schema": 1, "candidate": args.candidate, "owners": results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
