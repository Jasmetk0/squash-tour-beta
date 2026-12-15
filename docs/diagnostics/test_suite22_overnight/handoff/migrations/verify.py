"""Reconcile the archived observations offline. No runtime, credentials or database needed."""

import gzip
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEAD = "82fc29ce2487251a5c9adc6ac8fb6e2cb2b70639"


def require(condition, label):
    if not condition:
        raise ValueError(label)


def load(name):
    data = (HERE / name).read_bytes()
    if name.endswith(".gz"):
        data = gzip.decompress(data)
    return json.loads(data)


def hosted(run, count, elapsed, job_s, wait_s):
    report = load(f"hosted-{run}.json")
    jobs = report["jobs"]
    require(report["id"] == run and report["head"] == HEAD, run)
    require(report["status"] == "success" and len(jobs) == count, run)
    require(len({job["id"] for job in jobs}) == count, run)
    for job in jobs:
        require(job["checked_out"] == HEAD and job["status"] == "success", job["id"])
    total = report["aggregate"]
    require(total["elapsed"] == elapsed, run)
    require(sum(job["job_s"] for job in jobs) == total["jobs_s"] == job_s, run)
    require(sum(job["queue_s"] for job in jobs) == total["wait_s"] == wait_s, run)


def history():
    local = load("local.json")["attempts"]
    data = load("restore.json")
    original, repeated = data["original"], data["repeated"]
    require(len(original) == len(local) == 9 and len(repeated) == 6, "case count")
    inputs = {record["label"]: record for record in original.values()}
    require(inputs.keys() == local.keys(), "input roster")
    for label, obs in inputs.items():
        run = local[label]
        require(obs["source"] == run["head"] and obs["node"] == run["node"], label)
        require(run["exit_code"] == int(label == "2193-w80-2"), label)
        require(obs["result_revisions"] == obs["source_revisions"] + 2, label)
        require(obs["old_nodes_lost"] == 0 and obs["unchanged"] is True, label)
        require(
            len(obs["checks"]) == 8 and len(obs["insert_only_rejections"]) == 2, label
        )
        if obs["candidate"] != HEAD:
            repeat = repeated[label + "-82fc-recheck.json"]
            require(repeat["candidate"] == HEAD and repeat.keys() == obs.keys(), label)
            for key in obs.keys() - {
                "candidate",
                "wall_seconds",
                "cpu_seconds",
                "maxrss",
            }:
                require(repeat[key] == obs[key], (label, key))
    return inputs


def archived(inputs):
    data = load("archive.json.gz")
    require(data["pins"]["candidate"] == HEAD, "reader pin")
    expected = {"control": 6, "intermediate": 23, "strict_types": 28, "candidate": 54}
    probes = data["probes"]
    require(len(probes) == 8, "archive count")
    require(
        {p["label"] for p in probes} == inputs.keys() - {"2193-w80-2"}, "archive roster"
    )
    for probe in probes:
        label, capture = probe["label"], probe["capture"]
        require(
            capture["source"] == inputs[label]["source"]
            and capture["unchanged"] is True,
            label,
        )
        require(
            capture["source_sha256"]
            == inputs[label]["source_files_sha256_before_after"][0],
            label,
        )
        cases = probe["tests"]
        require(len(cases) == 55 and cases.keys() == probes[0]["tests"].keys(), label)
        require(all(case.keys() == expected.keys() for case in cases.values()), label)
        require(
            len({item["return_sha256"] for item in cases["healthy"].values()}) == 1,
            label,
        )
        for key, count in expected.items():
            require(cases["healthy"][key]["status"] == "accepted", label)
            observed = sum(row[key]["status"] == "rejected" for row in cases.values())
            require(observed == probe["counts"][key] == count, (label, key))


def appended(inputs):
    observations = load("appended.json")
    require(len(observations) == 16, "appended cases")
    for label in ["postsave-w6-1", "postfinal-w6-1"]:
        for name in ["healthy", "restore-hash", "save-summary", "restore-reference"]:
            healthy = name == "healthy"
            for mode in ["appended", "cold"]:
                row = observations[f"{label}.{mode}.{name}.json"]
                require(row["mode"] == name and row["label"] == label, name)
                require(
                    row["prefix_accepts"] is True and row["source_unchanged"] is True,
                    name,
                )
                require(
                    row["source_sha256"]
                    == inputs[label]["source_files_sha256_before_after"][1],
                    name,
                )
                if mode == "cold":
                    require(row["http"] == (200 if healthy else 409), name)
                else:
                    require(bool(row["repository"]), name)
                    for result in row["repository"].values():
                        require(result["verified"] is healthy, name)


if __name__ == "__main__":
    hosted(49457963992, 3, 3130, 7189, 8)
    hosted(49463499385, 21, 5533, 16100, 52)
    saved = history()
    archived(saved)
    appended(saved)
    print(
        "24 hosted jobs, nine local attempts, eight archive inputs and 16 appended checks agree"
    )
