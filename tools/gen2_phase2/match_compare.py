"""Compare two source trees match by match, taking turns on one processor.

Machine noise lasts longer than one match, so both trees meet the same noise and
the fastest of several rounds of each match is close to its undisturbed cost.
Every result has to be byte-identical between the trees and between the rounds.

    python tools/gen2_phase2/match_compare.py BASE_TREE NEW_TREE legacy fast
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

KERNEL = Path(__file__).with_name("match_kernel.py")
MATCHES = 48


def start(tree, args):
    paths = os.pathsep.join((str(Path(tree) / "src"), str(tree)))
    command = [sys.executable, str(KERNEL), args.contract, args.backend, "--serve"]
    if args.cpu is not None:
        command = ["taskset", "-c", str(args.cpu), *command]
    return subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env={**os.environ, "PYTHONPATH": paths, "PYTHONHASHSEED": "0"},
    )


def ask(process, match):
    process.stdin.write(f"{match}\n")
    process.stdin.flush()
    spent, digest = process.stdout.readline().split()
    return int(spent), digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("new")
    parser.add_argument("contract", choices=("legacy", "v3"))
    parser.add_argument("backend", choices=("replay", "fast"))
    parser.add_argument("--rounds", type=int, default=6)
    parser.add_argument("--cpu", type=int)
    args = parser.parse_args()
    trees = [start(tree, args) for tree in (args.base, args.new)]
    best = [[], []]
    try:
        for match in range(MATCHES):
            times, digests = ([], []), set()
            # The first round only warms both trees up and is not timed.
            for turn in range(args.rounds + 1):
                for side in (0, 1) if turn % 2 else (1, 0):
                    spent, digest = ask(trees[side], match)
                    digests.add(digest)
                    if turn:
                        times[side].append(spent)
            if len(digests) != 1:
                raise SystemExit(f"match {match} differs between the trees")
            for side in (0, 1):
                best[side].append(min(times[side]))
    finally:
        for process in trees:
            process.stdin.close()
            process.wait()
    base, new = (sum(side) / MATCHES / 1e6 for side in best)
    print(
        json.dumps(
            {
                "contract": args.contract,
                "backend": args.backend,
                "identical_matches": MATCHES,
                "base_ms": round(base, 2),
                "new_ms": round(new, 2),
                "change_percent": round(100 * (new / base - 1), 1),
            }
        )
    )


if __name__ == "__main__":
    main()
