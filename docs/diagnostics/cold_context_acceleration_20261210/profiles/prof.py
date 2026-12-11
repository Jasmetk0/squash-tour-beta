"""Summarize raw py-spy samples collected at 100 Hz."""

import argparse
from collections import defaultdict
from pathlib import Path

RATE = 100.0


def load(path):
    samples = []
    with path.open(encoding="utf-8") as profile:
        for line in profile:
            line = line.rstrip("\n")
            if not line:
                continue
            stack, _, count = line.rpartition(" ")
            samples.append((stack.split(";"), int(count)))
    return samples


def short(frame):
    name, _, location = frame.partition(" (")
    location = location.rstrip(")")
    filename = location.rsplit("/", 1)[-1].split(":")[0]
    return f"{name} [{filename}]"


def print_ranking(counts, limit):
    for name, count in sorted(counts.items(), key=lambda item: -item[1])[:limit]:
        print(f"{count/RATE:8.2f}s  {name}")


def inclusive_frames(frames):
    return set(short(frame) for frame in frames)


def self_frame(frames):
    return (short(frames[-1]),)


def print_total(samples):
    total = sum(count for _, count in samples)
    print(f"total {total/RATE:.1f}s")


def print_summary(samples, args):
    print_total(samples)
    counts = defaultdict(int)
    for frames, count in samples:
        if args.filter and not any(args.filter in frame for frame in frames):
            continue
        for name in args.select_frames(frames):
            counts[name] += count
    print_ranking(counts, args.limit)


def print_tree(nodes, minimum, indent=0):
    for name, (count, children) in sorted(nodes.items(), key=lambda item: -item[1][0]):
        if count / RATE < minimum:
            continue
        print(f"{'  '*indent}{count/RATE:7.2f}s {name}")
        print_tree(children, minimum, indent + 1)


def print_rooted_profile(samples, args):
    print_total(samples)
    tree = {}
    for frames, count in samples:
        root_index = next(
            (i for i, frame in enumerate(frames) if args.root in frame), None
        )
        if root_index is None:
            continue
        node = tree
        for frame in frames[root_index:root_index + args.depth + 1]:
            entry = node.setdefault(short(frame), [0, {}])
            entry[0] += count
            node = entry[1]
    print_tree(tree, args.minimum)


def print_callers(samples, args):
    counts = defaultdict(int)
    for frames, count in samples:
        if not any(args.leaf in frame for frame in frames[-4:]):
            continue
        engine_frames = [short(frame) for frame in frames if "beta_engine" in frame]
        name = " <- ".join(reversed(engine_frames[-args.levels:]))
        counts[name] += count
    print_ranking(counts, 30)


def make_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, metavar="FILE")
    commands = parser.add_subparsers(dest="mode", required=True)

    for mode, help_text, select_frames in (
        ("top", "inclusive time by function", inclusive_frames),
        ("self", "self time by function", self_frame),
    ):
        summary = commands.add_parser(mode, help=help_text)
        summary.add_argument("limit", type=int, nargs="?", default=40, metavar="N")
        summary.add_argument("filter", nargs="?", help="substring to match anywhere in the stack")
        summary.set_defaults(handler=print_summary, select_frames=select_frames)

    tree = commands.add_parser("tree", help="children under the first matching frame")
    tree.add_argument("root", metavar="ROOTSUBSTR")
    tree.add_argument("depth", type=int, nargs="?", default=3)
    tree.add_argument("minimum", type=float, nargs="?", default=0.5, metavar="min_s")
    tree.set_defaults(handler=print_rooted_profile)

    callers = commands.add_parser("callers", help="engine callers of a matching leaf")
    callers.add_argument("leaf", help="substring to match in the four deepest frames")
    callers.add_argument("levels", type=int, nargs="?", default=2)
    callers.set_defaults(handler=print_callers)
    return parser


def main():
    parser = make_parser()
    args = parser.parse_args()
    try:
        path = args.path.resolve(strict=True)
        if not path.is_file():
            parser.error(f"not a file: {path}")
        samples = load(path)
    except (OSError, RuntimeError) as error:
        parser.error(str(error))
    args.handler(samples, args)


if __name__ == "__main__":
    main()
