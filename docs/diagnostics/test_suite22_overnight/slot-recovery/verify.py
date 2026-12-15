"""Verify the archived slot reports offline, including with python -O."""

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
INDEX_SHA256 = "4b58c3bf75cacb0d0684083e6e7d9a87b089b5d56443998d16719d338a8797fd"
OPEN = ("2", "6", "7")
RECOVERED = ("1", "3", "4", "5")
ADJACENT = tuple(f"N{i}" for i in range(1, 7))


def require(condition, detail):
    if not condition:
        raise SystemExit(f"Evidence mismatch in {detail}")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(name, expected_hash):
    data = (HERE / name).read_bytes()
    require(digest(data) == expected_hash, name)
    return data


def check_run(row, ids, failures, prior, catalog, fault=None):
    name = row["label"]
    prefix = name.rsplit("-", 1)[0]
    revision = catalog["revisions"][prefix]
    nodes = [prior["matrix"]["legend"][key] for key in ids]
    require(row["pin"] == revision["pin"] and row["tree"] == revision["tree"], name)
    require(row["manifest_sha256"] == revision["manifest_sha256"], name)
    require([item["node"] for item in row["items"]] == nodes, name)
    require(row["argv"][-len(nodes):] == list(row["costs"]) == nodes, name)
    require(row["exported_file_count"] == 1509, name)
    module = prior["index"]["T"]
    require(row["sources"][module] == revision["test_module_sha256"], name)
    changed = row["tested_manifest_sha256"] != row["manifest_sha256"]
    require(changed == bool(fault) and len(row["edits"]) == int(changed), name)
    if fault:
        edit = row["edits"][0]
        spec = catalog["faults"][fault]
        require(edit["id"] == fault and edit["line"] == spec["recorded_edit_line"], name)
        require(edit["path"] == spec["path"], name)
        require(edit["original_sha256"] == spec["original_sha256"], name)
        actual = row["sources"][edit["path"]]
        require(edit["changed_sha256"] == spec["changed_sha256"] == actual, name)

    phases = [(key, phase) for key in ids for phase in ("setup", "call", "teardown")]
    for entry, (key, phase) in zip(row["phases"], phases, strict=True):
        failed = phase == "call" and key in failures
        require(entry["node"] == prior["matrix"]["legend"][key], name)
        require(entry["phase"] == phase and entry["xfail"] is False, name)
        require(entry["outcome"] == ("failed" if failed else "passed"), name)
        if failed:
            exc = entry["exception"]
            if fault:
                require(exc["type"] == "AssertionError" and exc["source"] == module, name)
                require(exc["line"] == spec["expected_failure_line"][prefix], name)
            else:
                require(exc == prior["case_assessment"][key]["preexisting_exception"], name)
    require(row["result"] == int(bool(failures)), name)


def main():
    catalog = json.loads(read("order-evidence.json", INDEX_SHA256))
    hashes = catalog["archive_sha256"]
    prior = json.loads(read("evidence.json", hashes["evidence.json"]))
    earlier = read("runs.jsonl", prior["matrix"]["records"]["sha256"])
    old = {r["label"]: r for r in map(json.loads, earlier.splitlines())}
    for suffix in ("", "-reverse"):
        baseline, recovered = old["A-seven" + suffix], old["C-all" + suffix]
        require(set(baseline["failed"]) == set(OPEN + RECOVERED), "A")
        require(set(recovered["failed"]) == set(OPEN) and recovered["passed"] == 4, "C")
        require(all(baseline["failed"][k] == recovered["failed"][k] for k in OPEN), "C")

    data = read("order-runs.jsonl", hashes["order-runs.jsonl"])
    rows = {r["label"]: r for r in map(json.loads, data.splitlines())}
    require(len(rows) == len(data.splitlines()) == 27, "run count")
    require(list(rows) == list(catalog["report_sha256"]), "run order")
    for label, row in rows.items():
        raw = json.dumps(row, indent=2, ensure_ascii=False) + "\n"
        require(digest(raw.encode()) == catalog["report_sha256"][label], label)

    selected = RECOVERED + ADJACENT
    for prefix in ("order-C", "order-D"):
        for control in ("control", "recheck"):
            check_run(rows.pop(f"{prefix}-{control}"), ("3",), (), prior, catalog)
    check_run(rows.pop("order-D-full"), selected, (), prior, catalog)
    check_run(rows.pop("order-D-reverse"), selected[::-1], (), prior, catalog)
    check_run(rows.pop("order-D-open"), OPEN, OPEN, prior, catalog)

    require(len(catalog["faults"]) == 10, "fault count")
    for key in catalog["faults"]:
        before = ("3",) if key in {"registry_order", "package_order"} else ()
        check_run(rows.pop("order-C-" + key), ("3",), before, prior, catalog, key)
        check_run(rows.pop("order-D-" + key), ("3",), ("3",), prior, catalog, key)
    require(not rows, "unexpected run")
    print("Records verified. D passed 4 recovered and 6 adjacent cases in both orders.")
    print("Original failures 2, 6 and 7 remain open.")
    print("Case 3 detected 2/10 then 10/10 injected faults.")


if __name__ == "__main__":
    main()
