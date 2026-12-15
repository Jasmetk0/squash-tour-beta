"""Check the frozen local W80 series without importing untrusted reports or running product code."""
import gzip
import hashlib
import json
from copy import deepcopy
from pathlib import Path

PINS = (
    "c23742fc7cd39ed944aa564e04f9b44ca87f53b7",
    "d9ce55da300e365a8f78dd9f95a319a295f35db3",
    "843939cf559a3d872ea14c2f8f7a35badec8c7af",
)
ATTEMPTS = (
    (0, "w80-worker", 0, (15, 15)),
    (0, "extension-final-w80", 1, (17, 8)),
    (0, None, 1, (8,)),
    (1, "w80-worker", 0, (15, 15)),
    (1, "extension-final-w80", 1, (17, 17)),
    (2, "w80-worker", 0, (15, 15)),
    (2, "extension-final-w80", 0, (17, 17)),
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify_capture(record, failed):
    require(len(record["sha256"]) == 64, "HTTP file digest")
    if failed:
        require(record["role"].startswith("tour:branch-"), "Timeout path")
        require(record["status"] is None and record["elapsed_seconds"] >= 120, "HTTP timeout")
        require(record["error"] == "TimeoutError: timed out", "Timeout evidence")
    else:
        require(record["status"] == 200 and record["error"] is None, "Successful capture")


def verify_probe(item, counts):
    probe = item["probe"]
    complete = counts in ((15, 15), (17, 17))
    require(probe["status"] == item["probe_status"] == ("passed" if complete else "failed"), "Inner probe")
    processes = probe["processes"]
    require(len(processes) == len(counts), "Fresh processes")
    require(len(set(item["process_ids"])) == len(counts), "Unique PIDs")
    for number, (process, count) in enumerate(zip(processes, counts, strict=True)):
        require(process["index"] == number and process["pid"] == item["process_ids"][number], "Identity")
        require(process["verified_world_files"] == 58, "World source")
        captures = process["captures"]
        require(len(captures) == len({x["role"] for x in captures}) == count, "GETs")
        for idx, record in enumerate(captures):
            verify_capture(record, count == 8 and idx == 7)
    if complete:
        require(probe["database_before_sha256"] == probe["database_after_sha256"], "Source DB")
        require(all(p["wait_succeeded"] is True for p in processes), "Server termination")
        require(processes[0]["snapshot_sha256"] == processes[1]["snapshot_sha256"], "Snapshot")
        roles = [sorted(c["role"] for c in p["captures"]) for p in processes]
        require(roles[0] == roles[1], "Different identities across restart")
    else:
        require(probe["database_after_sha256"] is None, "No final digest available")


def verify_primary(row, expected):
    require(row["approved"] is False, "No approval")
    require(row["src"] == "41f77a2afaa75c05babbccc4b4ef52906d079c29", "Source tree")
    require(row["lock"] == "4602ae214a9ad7a72dc975767e064e9a8034f8b5b28780cb7a843ca9bed38b4f", "Lock")
    require(row["status"] == ("passed" if not expected else "failed"), "Outer result")
    require(row["junit"]["tests"] == 1 and row["junit"]["passed"] is True, "Pytest")
    first, restart = row["commands"]
    require(first["id"] == "main" and first["returncode"] == 0, "Main command")
    require(restart["id"] == "restart" and restart["timeout_seconds"] == 600, "Limit")
    timed_out = expected == 1 and row["pin"] == PINS[1]
    require(restart["timed_out"] is timed_out, "Process timeout")
    require(restart["returncode"] == (-9 if timed_out else expected), "Restart return code")


def check(rows):
    for row, (idx, component, expected, captures) in zip(rows, ATTEMPTS, strict=True):
        require(row["pin"] == PINS[idx] and row.get("component") == component, "Attempt")
        require(row["exit_code"] == expected, "Exit code")
        if component:
            verify_primary(row, expected)
        else:
            require(row["source_report"] == rows[1]["probe_sha256"], "Retained control")
            require(row["before"] == row["after"], "Source copy")
        verify_probe(row, captures)


def main():
    data = Path(__file__).with_name("local.json.gz").read_bytes()
    require(hashlib.sha256(data).hexdigest() == "7a7be94eb62beff8f439fa3736a09d9ebf39b5c3887de938c41b2dac8b8d2f78", "Bundle")
    series = json.loads(gzip.decompress(data))
    check(series)
    mutations = (
        lambda r: r.pop(),
        lambda r: r[1].update(exit_code=0),
        lambda r: r[2].update(source_report="wrong"),
        lambda r: r[4].update(status="passed"),
        lambda r: r[4]["commands"][1].update(timed_out=False),
        lambda r: r[5].update(approved=True),
        lambda r: r[5]["process_ids"].reverse(),
        lambda r: r[5]["probe"]["processes"][0]["captures"].pop(),
        lambda r: r[6]["probe"]["processes"][0].update(snapshot_sha256="changed"),
        lambda r: r[6]["probe"]["processes"][1]["captures"][3].update(status=409),
    )
    for edit in mutations:
        copy = deepcopy(series)
        edit(copy)
        try:
            check(copy)
        except ValueError:
            continue
        raise RuntimeError("Missed control")
    check(series)
    print("Seven attempts retained, ten inconsistent reports rejected. No release approval.")


if __name__ == "__main__":
    main()
