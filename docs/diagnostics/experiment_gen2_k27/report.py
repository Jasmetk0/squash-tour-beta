"""EXPERIMENT — DO NOT MERGE. Verify and summarize packed K-27 trial logs (stdlib)."""

import csv
import gzip
import json
import sys
from itertools import pairwise
from pathlib import Path
from statistics import fmean

COLUMNS = ("wall", "life_history", "closing", "transition", "save", "slots", "pool_s", "cpu", "worker_cpu", "VmRSS")
LOGICAL = {
    "open": ("head", "cp", "tour"),
    "week": ("n", "start", "end", "action", "commands", "saves", "matches", "transfer",
             "events", "receipts", "head", "cp", "tour", "states", "steps"),
    "closed": ("head",),
}


def summarize(rows, info):
    """Reject incomplete or mismatched restarts and any gaps in a trial."""
    weeks = [x for x in rows if x["op"] == "week"]
    opens = [x for x in rows if x["op"] == "open"]
    ends = [x for x in rows if x["op"] == "closed"]
    processes = [x for x in rows if x["op"] == "process"]
    copy, final = rows[0], rows[-1]
    assert copy["op"] == "copy" and final["op"] == "complete"
    assert copy["sha256"] == final["sha256"] == info["sha256"]
    assert [x["n"] for x in weeks] == list(range(1, info["weeks"] + 1))
    assert [x["offset"] for x in opens] == [*range(0, len(weeks), info["block"]), len(weeks)]
    assert len(opens) == len(ends) == len(processes)
    for prev, current in pairwise(weeks):
        assert prev["end"] == current["start"]
    for i, (start, stop, process) in enumerate(zip(opens, ends, processes, strict=True)):
        assert process["rc"] == stop["pool"]["restarts"] == stop["pool"]["parent_fallback"] == 0
        assert process["offset"] == start["offset"] == stop["offset"]
        at = start["offset"]
        if i:
            assert all(start[k] == weeks[at - 1][k] for k in ("head", "root", "cp", "tour", "window"))
            assert start["root"] == ends[i - 1]["root"]
        last = weeks[min(at + info["block"], len(weeks)) - 1]
        assert last["head"] == stop["head"] and last["root"] == stop["root"]
    assert final["root"] == ends[-1]["root"] and final["store_bytes"] == ends[-1]["store_bytes"]
    for x in weeks:
        assert x["pairs"] == x["states"]["lifecycle.states"][0] == x["states"]["health.states"][0]
        assert x["window"] == ([1, 1] if final["trial"].endswith("B") else [x["pairs"]] * 2)
    results = {
        "population": info["population"], "trial": final["trial"], "elapsed": final["seconds"],
        "parent_cpu": sum(x["cpu"] for x in ends), "worker_cpu": sum(x["worker_cpu"] for x in weeks),
        "peak_KiB": max(x["VmHWM"] for x in ends),
        "worker_sum_max_MiB": max(x["worker_hwm_sum_mib"] for x in weeks),
        "store_bytes": final["store_bytes"], "reopen": opens[-1]["wall"], "spawn": opens[-1]["from_spawn"],
        "reopen_peak_KiB": opens[-1]["VmHWM"], "reopen_RSS_KiB": opens[-1]["VmRSS"],
        "reopen_bytes": opens[-1]["counters"]["bytes_read"],
        "open_sum": sum(x["wall"] for x in opens), "starts_sum": sum(x["from_spawn"] for x in opens),
    }
    for k in ("commands", "saves", "matches", "transfer", "wall", "save", "save_cpu", "transition",
              "life_history", "closing", "cpu", "slots", "pool_s"):
        results["total_" + k] = sum(x[k] for x in weeks)
    if info["population"] in (256, 1040):
        for key, first in (("early", 12), ("late", 45)):
            group = [x for x in weeks if x["start"][0] == 0 and first <= x["start"][1] < first + 5]
            assert len(group) == 5
            assert all(x["action"] == "transition" and x["n"] != x["offset"] + 1 for x in group)
            for k in COLUMNS:
                results[key + "_" + k] = fmean(x[k] for x in group)
        [season] = [x for x in weeks if x["action"] == "season-transition"]
        results["season_wall"] = season["wall"]
        results["season_transition"] = season["transition"]
        results["max_week"] = max(x["wall"] for x in weeks)
        results["weeks_over_120s"] = sum(x["wall"] > 120 for x in weeks)
    return results


def read(path):
    with gzip.open(path, "rt") as data:
        info = json.loads(next(data))
        records = [json.loads(line) for line in data]
    assert info["op"] == "setup"
    reference, roots = None, {}
    for i, arm in enumerate(info["order"], 1):
        trial = f"{i}{arm}"
        rows = [r for r in records if r["trial"] == trial]
        summary = summarize(rows, info)
        trace = [r for r in rows if r["op"] in LOGICAL]
        if reference is None:
            reference = trace
        for j, (x, y) in enumerate(zip(reference, trace, strict=True)):
            for k in ("op", "offset", *LOGICAL[x["op"]]):
                if x[k] != y[k]:
                    raise ValueError(f"{path} {trial} row {j} field {k} differs")
        physical = [x["root"] for x in trace]
        assert roots.setdefault(arm, physical) == physical
        yield summary


if __name__ == "__main__":
    writer = None
    for filename in sys.argv[1:]:
        for summary in read(Path(filename)):
            if writer is None:
                writer = csv.DictWriter(sys.stdout, fieldnames=summary.keys())
                writer.writeheader()
            writer.writerow(summary)
