"""Cross-run claims apply only to the pinned, sanitized laboratory evidence."""
import json
from pathlib import Path

import pytest

HERE = Path(__file__).parent / "evidence"


def read(name):
    data = (HERE / f"{name}.json").read_text(encoding="utf-8")
    assert ":\\" not in data and "/Users/" not in data and "/home/" not in data
    record = json.loads(data)
    assert record["dirty"] is False
    assert len(record["git"]) == len(record["tree"]) == 40
    return record


@pytest.mark.parametrize("weeks,bench", [(52, "measure52"), (52, "bench52"), (61, "bench61")])
def test_same_input_replay_and_measurements(weeks, bench):
    reference, measured = read(f"proof{weeks}"), read(bench)
    assert reference["corpus"] == measured["corpus"]
    assert reference["inventory"] == measured["inventory"]
    proof = reference["proof"]
    count = len(reference["corpus"]["roots"])
    for mode in ("whole", "single", "pack16"):
        assert proof[mode]["objects"] == reference["inventory"]["blobs"] + 1
        assert proof[mode]["checked_revisions"] == count
    assert proof["source_unchanged"]
    replay = proof["continuation"]
    assert replay.get("nested_replay", replay["pre_audit"]) == reference["corpus"]["replay"]
    assert replay["pre_audit"]["started_at"] == replay["post_audit"]["started_at"]
    assert replay["pre_audit"]["anchor"] == replay["post_audit"]["anchor"] == "not-used"
    matrix = measured["bench"]
    orders = matrix["orders"]
    assert len(matrix["variants"]) == 10
    for first, second in zip(orders[::2], orders[1::2], strict=True):
        assert first == second[::-1] and set(first) == set(matrix["variants"])
    for report in matrix["variants"].values():
        assert report["detail_ms"]["n"] == len(orders) * reference["corpus"]["matches"]
        assert report["cold_ms"]["n"] == len(report["trials"]) == len(orders)
        assert report["validated_ms"]["n"] == len(orders) * min(reference["corpus"]["matches"], 8)
    if "windows_tree" in measured:
        assert measured["windows_tree"]["processes"] >= 2
        assert measured["windows_tree"]["working_sets_mib"] > 0


def test_counts_for_cumulative_samples_and_process_failures():
    scale = read("measure52")["scale"]
    assert scale["status"] == "complete"
    checkpoints = scale["checkpoints"]
    assert [point["years"] for point in checkpoints] == [25, 50, 100]
    for point in checkpoints:
        assert point["blobs"] == 78 * point["years"]
        assert point["verified_unique_ids"] == point["blobs"] + point["sampled_matches"]
        assert point["files_at_reopen"]["db"] <= scale["db_cap_bytes"]
    faults = read("faults")["faults"]
    cases = [row for mode in faults.values() for row in mode["cases"]]
    assert len(cases) == 29 and sum(x["fault"] == "kill" for x in cases) == 23
    assert all(x["verified"] and x["retry"] == "after" for x in cases)


def test_pager_run_uses_the_same_generated_w61_bytes():
    report = read("pages61")
    assert report["physical_input_sha256"] == read("proof61")["inventory"]["physical_input_sha256"]
    for width in (0, 1, 2, 4, 8):
        result = report[f"sql-{width}"]
        assert result["first"]["statements"] == result["repeated"]["statements"] == 14
