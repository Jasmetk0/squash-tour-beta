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


class RunCheck:
    """Check one archived report against its revision and the earlier case matrix."""

    def __init__(self, row, prior, catalog):
        self.row = row
        self.name = row["label"]
        self.prefix = self.name.rsplit("-", 1)[0]
        self.module = prior["index"]["T"]
        self.legend = prior["matrix"]["legend"]
        self.prior = prior
        self.catalog = catalog

    def check_inputs(self, ids):
        row, name = self.row, self.name
        revision = self.catalog["revisions"][self.prefix]
        nodes = [self.legend[key] for key in ids]
        require(row["pin"] == revision["pin"] and row["tree"] == revision["tree"], name)
        require(row["manifest_sha256"] == revision["manifest_sha256"], name)
        require([item["node"] for item in row["items"]] == nodes, name)
        require(row["argv"][-len(nodes) :] == list(row["costs"]) == nodes, name)
        require(row["exported_file_count"] == 1509, name)
        require(row["sources"][self.module] == revision["test_module_sha256"], name)

    def check_edit(self, fault):
        row, name = self.row, self.name
        changed = row["tested_manifest_sha256"] != row["manifest_sha256"]
        require(changed == bool(fault) and len(row["edits"]) == int(changed), name)
        if not fault:
            return
        edit = row["edits"][0]
        spec = self.catalog["faults"][fault]
        require(
            edit["id"] == fault and edit["line"] == spec["recorded_edit_line"], name
        )
        require(edit["path"] == spec["path"], name)
        require(edit["original_sha256"] == spec["original_sha256"], name)
        actual = row["sources"][edit["path"]]
        require(edit["changed_sha256"] == spec["changed_sha256"] == actual, name)

    def check_exception(self, exc, key, fault):
        if not fault:
            expected = self.prior["case_assessment"][key]["preexisting_exception"]
            require(exc == expected, self.name)
            return
        spec = self.catalog["faults"][fault]
        require(
            exc["type"] == "AssertionError" and exc["source"] == self.module, self.name
        )
        require(exc["line"] == spec["expected_failure_line"][self.prefix], self.name)

    def check_phase(self, entry, expected, fault):
        key, phase, failed = expected
        require(entry["node"] == self.legend[key], self.name)
        require(entry["phase"] == phase and entry["xfail"] is False, self.name)
        require(entry["outcome"] == ("failed" if failed else "passed"), self.name)
        if failed:
            self.check_exception(entry["exception"], key, fault)

    def verify(self, ids, failures=(), fault=None):
        self.check_inputs(ids)
        self.check_edit(fault)
        phases = [
            (key, phase, phase == "call" and key in failures)
            for key in ids
            for phase in ("setup", "call", "teardown")
        ]
        for entry, expected in zip(self.row["phases"], phases, strict=True):
            self.check_phase(entry, expected, fault)
        require(self.row["result"] == int(bool(failures)), self.name)


def check_prior_runs(prior):
    earlier = read("runs.jsonl", prior["matrix"]["records"]["sha256"])
    old = {r["label"]: r for r in map(json.loads, earlier.splitlines())}
    for suffix in ("", "-reverse"):
        baseline, recovered = old["A-seven" + suffix], old["C-all" + suffix]
        require(set(baseline["failed"]) == set(OPEN + RECOVERED), "A")
        require(set(recovered["failed"]) == set(OPEN) and recovered["passed"] == 4, "C")
        require(all(baseline["failed"][k] == recovered["failed"][k] for k in OPEN), "C")


def read_runs(catalog, prior):
    hashes = catalog["archive_sha256"]
    data = read("order-runs.jsonl", hashes["order-runs.jsonl"])
    rows = {r["label"]: r for r in map(json.loads, data.splitlines())}
    require(len(rows) == len(data.splitlines()) == 27, "run count")
    require(list(rows) == list(catalog["report_sha256"]), "run order")
    for label, row in rows.items():
        raw = json.dumps(row, indent=2, ensure_ascii=False) + "\n"
        require(digest(raw.encode()) == catalog["report_sha256"][label], label)
    return {label: RunCheck(row, prior, catalog) for label, row in rows.items()}


def check_controls(runs):
    for label in (
        "order-C-control",
        "order-C-recheck",
        "order-D-control",
        "order-D-recheck",
    ):
        runs.pop(label).verify(("3",))
    selected = RECOVERED + ADJACENT
    runs.pop("order-D-full").verify(selected)
    runs.pop("order-D-reverse").verify(selected[::-1])
    runs.pop("order-D-open").verify(OPEN, OPEN)


def check_faults(runs, faults):
    require(len(faults) == 10, "fault count")
    for key in faults:
        before = ("3",) if key in {"registry_order", "package_order"} else ()
        runs.pop("order-C-" + key).verify(("3",), before, key)
        runs.pop("order-D-" + key).verify(("3",), ("3",), key)


def main():
    catalog = json.loads(read("order-evidence.json", INDEX_SHA256))
    prior = json.loads(
        read("evidence.json", catalog["archive_sha256"]["evidence.json"])
    )
    check_prior_runs(prior)
    runs = read_runs(catalog, prior)
    check_controls(runs)
    check_faults(runs, catalog["faults"])
    require(not runs, "unexpected run")
    print("Records verified. D passed 4 recovered and 6 adjacent cases in both orders.")
    print("Original failures 2, 6 and 7 remain open.")
    print("Case 3 detected 2/10 then 10/10 injected faults.")


if __name__ == "__main__":
    main()
