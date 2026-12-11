"""Compare raw py-spy samples collected at 50 Hz."""

import argparse
import re
from collections import Counter
from pathlib import Path

RATE = 50.0


def normalized_frame(frame):
    frame = re.sub(r":\d+\)$", ")", frame)
    return re.sub(r"\(/.*?/(src|scratchpad|lib)/", r"(\1/", frame)


def load(path):
    inclusive = Counter()
    self_time = Counter()
    total = 0
    with path.open(encoding="utf-8") as profile:
        for line in profile:
            line = line.rstrip()
            if not line:
                continue
            stack, count = line.rsplit(" ", 1)
            count = int(count)
            frames = [normalized_frame(frame) for frame in stack.split(";")]
            total += count
            for frame in set(frames):
                inclusive[frame] += count
            self_time[frames[-1]] += count
    return total, inclusive, self_time


def print_diff(name, baseline, candidate, limit):
    print("==", name, "largest |F-B|")
    keys = set(baseline) | set(candidate)
    ranking = sorted(keys, key=lambda key: -abs(candidate[key] - baseline[key]))
    for key in ranking[:limit]:
        before = baseline[key] / RATE
        after = candidate[key] / RATE
        delta = (candidate[key] - baseline[key]) / RATE
        print(f"{before:8.1f} {after:8.1f} {delta:+8.1f}  {key[:150]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("limit", type=int, nargs="?", default=40, metavar="N")
    args = parser.parse_args()
    try:
        baseline, candidate = (
            path.resolve(strict=True) for path in (args.baseline, args.candidate)
        )
        for path in (baseline, candidate):
            if not path.is_file():
                parser.error(f"not a file: {path}")
        baseline_total, baseline_inclusive, baseline_self = load(baseline)
        candidate_total, candidate_inclusive, candidate_self = load(candidate)
    except (OSError, RuntimeError) as error:
        parser.error(str(error))

    print(f"total B {baseline_total/RATE:.1f}s F {candidate_total/RATE:.1f}s")
    print_diff("INCLUSIVE", baseline_inclusive, candidate_inclusive, args.limit)
    print_diff("SELF", baseline_self, candidate_self, args.limit)


if __name__ == "__main__":
    main()
