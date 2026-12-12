"""EXPERIMENT — DO NOT MERGE. Verify saved evidence, print paired parent timing means."""
from __future__ import annotations

import json
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
ENGINE = {"A": "ba230a36466322b129c923e74e129e430f99b7d5",
          "B": "a52df7968d1e3500d3969e59e152930bc879ba69"}
SOURCE = "91d56ec6813b292da949c08152e0cc44b50d5ad981765309d66dff659d7cecb3"
# The historical series used the script at ENGINE["B"], before decoder injection.
DRIVER = "a26c1844f7668da5440fe33c8ae23c16de56c55898fd6bddca4fd76b905cb944"
IDENTITY = ("head", "root", "cp", "tour")


def read(label, mode):
    arm = label[-1]
    first, *rows = [json.loads(line) for line in (HERE / f"{label}.jsonl").read_text().splitlines()]
    assert first["fixture"] == SOURCE and first["size"] == 1615810560
    assert first["driver"] == DRIVER and first["engine"] == ENGINE[arm] and first["mode"] == mode
    flags = {"G2_L5": "1", "G2_INCR": "1", "G2_K27": "1", "G2_SHARE": "1",
             "G2_PARALLEL": "4", "G2_PARALLEL_TRANSFER": "json"}
    if arm == "B":
        flags["G2_SLOT_RANKING"] = "1"
    assert first["flags"] == flags
    return rows


def identity(row):
    return tuple(row[key] for key in IDENTITY)


def verify_proof():
    a, b = [read(f"proof-{arm}", "proof") for arm in "AB"]
    assert [r["op"] for r in a] == ["open", *(["source", "proof"] * 3), "open", "reopened"]
    first, opened, source, ready, closed = map(json.loads, (HERE / "prepare.jsonl").read_text().splitlines())
    assert first["engine"] == ENGINE["A"] and first["driver"] == DRIVER and opened["head"] == "g2-drive-002610"
    assert closed["fixture"] == SOURCE and source == a[1] and identity(ready) == identity(a[0])
    assert identity(a[-1]) == identity(a[-2]) == identity(a[-3])
    total = 0
    for left, right in zip(a, b, strict=True):
        assert left["op"] == right["op"]
        if left["op"] == "source":
            assert left == right == a[1] and left["current"]
            continue
        assert identity(left) == identity(right)
        if left["op"] == "proof":
            assert left["name"] == right["name"] and right["compared"] and not left["compared"]
            assert left["row_sets"] == [16] * 4 and right["row_sets"] == [1] * 4
            fields = left["fields"]
            assert fields == right["fields"] and len(fields) == 15
            assert all(fields[f"freeze{i}"] == fields["worker_input"] for i in range(3))
            assert fields["header"][1] == left["root"]
            total += sum(n for n, _ in fields.values())
    print("45 byte comparisons,", total, "bytes")
    return identity(a[0]), identity(a[2])


def verify_trial(label, initial, final, profile=False):
    first, *middle, row = read(label, "profile" if profile else "bench")
    assert identity(first) == initial and identity(row) == final and row["op"] == "trial"
    assert row["calls"]["validate_slot"] == row["calls"]["assemble"] == 3
    assert row["pool"]["matches"] == 64 and row["pool"]["transfer_bytes"] == 158256734
    assert row["pool"]["parent_fallback"] == row["pool"]["restarts"] == 0
    for key in ("cpu", "wall"):
        assert row[key] == sum(row[key + "_ns"].values()) / 1e9
    if profile:
        source, census = middle
        calls = {key.split(":")[-1]: val[0] for key, val in census["inclusive"].items()}
        n = 64 if label.endswith("A") else 2
        assert calls["validate_snapshot"] == n and calls["validate_local_consistency"] == n * source["rows"]
        assert calls["validate_sources"] == calls["validate_scope_and_week"] == 64
        copies = census["copies"]
        assert calls["_hash"] == (64 if label.endswith("A") else 3)
        assert copies.get("CalendarOfficialRankingSnapshot.__copy__", 0) == (0 if label.endswith("A") else 64)
        assert not copies.get("CalendarOfficialRankingSnapshot.__deepcopy__")
        print(label, "snapshot validations", n, "copies", copies)
    else:
        assert not middle
    return row


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    inputs = verify_proof()
    for arm in ENGINE:
        verify_trial("profile-" + arm, *inputs, profile=True)
    data = {"A": [], "B": []}
    for i, arm in enumerate("ABBABAAB", 1):
        row = verify_trial(str(i) + arm, *inputs)
        samples = {k: row[k] for k in ("cpu", "wall", "save", "save_cpu", "hwm_kib")}
        for clock in ("cpu_ns", "wall_ns"):
            samples.update({f"{clock[:-3]}.{k}": v / 1e9 for k, v in row[clock].items()})
        data[arm].append(samples)
        print(i, arm, row["cpu"], row["wall"], row["save"], row["hwm_kib"])
    for metric in data["A"][0]:
        a, b = (mean(x[metric] for x in group) for group in data.values())
        print(f"{metric:24} {a:12.5f} {b:12.5f} {100 * (b/a - 1):+6.1f}%")


if __name__ == "__main__":
    main()
