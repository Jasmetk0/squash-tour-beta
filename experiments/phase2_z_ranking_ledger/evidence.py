"""Reduce generated Y2 reports to timings and counts. Keep raw traces and DBs private."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def summarize(path, arms):
    rows = {arm: json.loads((path / f"{arm}.json").read_bytes()) for arm in ["stock", *arms]}
    stock = rows["stock"]
    keys = ("case", "inputs", "matches", "rallies", "head_root", "ranking")
    result = {k: stock[k] for k in keys}
    ops = len(stock["case"]["operations"])
    result["arms"] = {}
    for name, row in rows.items():
        if row["variant"] != name or any(row[k] != stock[k] for k in keys):
            raise ValueError(f"{name} mismatched input or outcome")
        if name != "stock":
            check = row["comparison"]
            if check["status"] != "PASS" or check["compared"] != ops or check["differing_frames"]:
                raise ValueError(f"{name} missing Y2 evidence")
        if name == "native" and row["calls"]["strict_proof"] != row["calls"]["pure"]:
            raise ValueError("unreported fallback")
        sub = {k: v for k, v in row.items() if k not in keys and k != "variant"}
        sub["observed_share"] = row["inclusive_ns"]["pure"] / sum(row["ns"].values())
        result["arms"][name] = sub
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("folders", type=Path, nargs="+")
    parser.add_argument("--arms", nargs="+", default=["batch", "ledger", "native"])
    args = parser.parse_args()
    reports = {folder.name: summarize(folder, args.arms) for folder in args.folders}
    with args.out.open("x", encoding="utf-8") as file:
        print(json.dumps(dict(schema="z.engine.v1", reports=reports), indent=2), file=file)
