"""Reconcile the archived Vitest multisets and receipts without claiming a fresh run."""

import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(name):
    raw = (HERE / name).read_bytes()
    return json.loads(gzip.decompress(raw) if name.endswith(".gz") else raw)


def digest(value):
    data = json.dumps(value, separators=(",", ":"), ensure_ascii=True).encode()
    return hashlib.sha256(data).hexdigest()


def identities(rows):
    return Counter((path, title) for path, title, *_ in rows)


def mapped(base, record):
    counts = identities(base)
    assert len(base) == record["cases_before"] == 4171
    assert len(counts) == 4169
    assert sorted([k, t, n] for (k, t), n in counts.items() if n > 1) == sorted(record["duplicate_titles"])
    path = record["viewer_path"]
    viewer = [title for file, title in base if file == path]
    assert len(viewer) == 84
    assert [r[0] for r in record["renamed"]] == [26, 28, 35, 51, 76, 78, 79, 81]
    for ordinal, old, new in record["renamed"]:
        assert viewer[ordinal - 1] == old and new != old
        counts[path, old] -= 1
        counts[path, new] += 1
    assert len(record["additional_four"]) == 4
    counts.update((path, title) for title in record["additional_four"])
    return +counts


def verify_cases(rows, report, expected, failures):
    assert digest(sorted(rows)) == report["ids_sha256"]
    assert identities(rows) == expected
    assert len({file for file, *_ in rows}) == report["files"]
    assert report["numPendingTests"] == report["numTodoTests"] == 0
    assert report["numTotalTests"] == len(rows)
    assert report["numFailedTests"] == failures
    assert report["numPassedTests"] == len(rows) - failures
    assert Counter(status for *_, status in rows) == Counter(passed=len(rows) - failures, failed=failures)


def verify_run(key, rows, expected, failures, record):
    proof = read("runs.json")[key]
    pins = read("pins.json")[key]
    selection = read("decisions.json.gz")[key]
    assert proof["clean"] and proof["exit_code"] == int(failures > 0)
    assert proof["node"] == "v20.20.2" and proof["npm"] == "10.8.2"
    assert all(proof[field] == pins[field] for field in ("base", "head", "tree", "checkout"))
    assert pins["base"] == record["base"]
    assert selection["pins"]["checkout"] == proof["checkout"]
    assert selection["mode"] == "full" and not selection["credit"]
    assert selection["testsComplete"] == (failures == 0)
    assert digest(rows[key]) == record["case_hashes"][key]
    verify_cases(rows[key], proof["reports"]["full"], expected, failures)
    stable = identities(rows["stable"])
    assert stable <= expected and stable.total() == record["stable_also_full"] == 254
    verify_cases(rows["stable"], proof["reports"]["stable"], stable, 0)


def verify_extra(rows, record):
    focus = rows["isolated"]
    assert len(focus) == 62 and all(row[2] == "passed" for row in focus)
    assert identities(row for row in rows["full2"] if row[2] == "failed") <= identities(focus)
    pin = read("pins.json")["full3"]["checkout"]
    for job in ("node", "build"):
        assert record[job]["clean"] and record[job]["exit_code"] == 0
        assert record[job]["pin"] == pin
    assert record["node"]["passed"] == 131
    assert record["node"]["failed"] == record["node"]["skipped"] == 0


def main():
    if not __debug__:
        raise RuntimeError("Enable Python assertions for receipt validation")
    rows = read("cases.json.gz")
    record = read("retention.json")
    expected = mapped(rows["base"], record)
    verify_run("full1", rows, expected, 13, record)
    extra = record["additional_seventy"]
    assert Counter(path for path, _ in extra) == {
        "src/pages/AdminDiagnosticsPage.test.tsx": 3,
        "src/test/viewerSource.test.ts": 67,
    }
    expected.update(identities(extra))
    assert expected.total() == 4245 and len(expected) == 4243
    verify_run("full2", rows, expected, 3, record)
    verify_run("full3", rows, expected, 0, record)
    verify_extra(rows, record)
    print("Reconciled 4171 original and 74 additional Vitest cases, including repeated titles.")


if __name__ == "__main__":
    main()
