"""Print the whole-pass comparison for the four alternating benchmark arms."""

import argparse
import json
import statistics
from pathlib import Path

RUNS = {"B1": "pair1-buuk", "F1": "pair1-branch", "F2": "pair2-branch", "B2": "pair2-buuk"}


def load(path):
    if not path.is_file():
        raise OSError(f"not a file: {path}")
    with path.open(encoding="utf-8") as results:
        records = (json.loads(line) for line in results)
        return {record["label"]: record for record in records}


def print_wall_row(label, walls):
    delta = statistics.mean((walls["F1"], walls["F2"])) - statistics.mean(
        (walls["B1"], walls["B2"])
    )
    print(
        f"| {label} | {walls['B1']:.1f} | {walls['B2']:.1f} | "
        f"{walls['F1']:.1f} | {walls['F2']:.1f} | {delta:+.1f} |"
    )


def print_table(results):
    labels = [label for label, row in results["B1"].items() if "wall" in row]
    print("| section | buuk 1 | buuk 2 | branch 1 | branch 2 | mean Δ |")
    print("|---|---:|---:|---:|---:|---:|")
    for label in labels:
        print_wall_row(label, {arm: rows[label]["wall"] for arm, rows in results.items()})
    save_labels = [label for label in labels if label.endswith("-save")]
    saves = {
        arm: sum(rows[label]["wall"] for label in save_labels)
        for arm, rows in results.items()
    }
    print_wall_row("**six Saves**", saves)


def print_history(results):
    print()
    for arm, rows in results.items():
        whole = rows["whole"]
        history = rows["history"]
        print(
            arm,
            f"whole {whole['wall']:.1f} cpu {whole['cpu']:.1f} "
            f"rss {whole['rss_kib']/1024:.0f} MiB commit {whole['commit'][:7]} "
            f"history {history['history_sha256'][:16]} head {history['saved_head_revision_id']} "
            f"audit {history['audit_sha256'][:12]} nodes {history['nodes_sha256'][:12]}",
        )
    histories = {json.dumps(rows["history"], sort_keys=True) for rows in results.values()}
    print("history records identical across all runs:", len(histories) == 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="directory containing the four JSONL files")
    args = parser.parse_args()
    try:
        root = args.root.resolve(strict=True)
        if not root.is_dir():
            parser.error(f"not a directory: {root}")
        results = {
            arm: load((root / f"{name}.jsonl").resolve(strict=True))
            for arm, name in RUNS.items()
        }
    except (OSError, RuntimeError) as error:
        parser.error(str(error))
    print_table(results)
    print_history(results)


if __name__ == "__main__":
    main()
