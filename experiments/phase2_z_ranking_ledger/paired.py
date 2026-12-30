"""Y2 frame comparison for generated careers only. Never accepts an existing database."""
import argparse
import json
from pathlib import Path

from experiments.phase2_y_differential.compare import compare, digest

from .safety import child


def run(root, width, players, arms, opening):
    root.mkdir()
    stats = []
    for arm in ["stock", *arms]:
        path = root / arm
        params = [path, arm, width, players] + (["short"] if opening else [])
        row = json.loads(child("engine", params, reserve=450 if players > 100 else 250))
        if stats:
            if row["inputs"] != stats[0]["inputs"] or row["case"] != stats[0]["case"]:
                raise AssertionError("different ranking input sequence")
            check = compare(root / "stock" / "trace", path / "trace",
                            digest(row["case"]), row["case"]["operations"], eager=True)
            if check["status"] != "PASS":
                raise AssertionError(check)
            row["comparison"] = check
        stats.append(row)
        (root / f"{arm}.json").write_text(json.dumps(row, indent=2), encoding="utf-8")
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_folder", type=Path)
    parser.add_argument("--weeks", type=int, choices=[4, 52, 61], default=52)
    parser.add_argument("--players", type=int, choices=[8, 24, 1040], default=8)
    parser.add_argument("--opening", action="store_true")
    parser.add_argument("--arms", nargs="+", choices=["batch", "ledger", "native"], default=["batch", "ledger"])
    args = parser.parse_args()
    if len(set(args.arms)) != len(args.arms):
        parser.error("duplicate arms")
    for row in run(args.new_folder, args.weeks, args.players, args.arms, args.opening):
        print(row["variant"], row["matches"], row["rallies"], row["ranking"], row.get("comparison"))
