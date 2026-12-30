"""Audit only immutable evidence. Mutations below use independent copies."""

import json
from pathlib import Path
import shutil

import pytest

from experiments.phase2_r_adaptive_workers import verify
from experiments.phase2_r_adaptive_workers.report import block, render

DATA = Path(verify.__file__).with_name("evidence")


def paired():
    first = next(DATA.glob("paired-*.jsonl"))
    return [json.loads(line) for line in first.read_text().splitlines()[:8]]


def test_evidence_and_reproduction():
    totals = verify.audit(DATA)
    assert totals["accepted"] > 0 and totals["rallies"] > totals["matches"]
    assert render(DATA).strip() in (DATA.parent / "RESULTS.md").read_text(
        encoding="utf-8"
    )


@pytest.mark.parametrize("damage", ["missing", "order", "mix", "timeout", "duplicate"])
def test_invalid_blocks(damage):
    rows = paired()
    if damage == "missing":
        rows.pop()
    elif damage == "order":
        rows[1], rows[2] = rows[2], rows[1]
    elif damage == "mix":
        rows[2]["head"] = "0" * 40
    elif damage == "timeout":
        rows[3]["status"] = "FAIL"
    else:
        rows[7] = rows[0]
    with pytest.raises(ValueError):
        block(rows)


def test_refuse_phantom_acceptance():
    row = paired()[1]
    row.update(spawned=0, accepted=1)
    with pytest.raises(ValueError, match="orphan offload"):
        verify.verify_row(row, {})
    row["spawned"] = 2
    row["metrics"]["processes_total"] = max(3, row["metrics"]["processes_total"])
    for decision in row["decisions"]:
        decision["execute_refusal"] = "budget"
    with pytest.raises(ValueError, match="offload without admission"):
        verify.verify_row(row, {})


@pytest.mark.parametrize("damage", ["extra", "modified"])
def test_manifest(tmp_path, damage):
    folder = shutil.copytree(DATA, tmp_path / "copy")
    path = (
        folder / "extra.json"
        if damage == "extra"
        else next(folder.glob("paired-*.jsonl"))
    )
    path.write_text("{}")
    with pytest.raises(ValueError, match="manifest|changed"):
        verify.audit(folder)


@pytest.mark.parametrize("damage", ["rng", "logs", "result", "rallies"])
def test_physical_path_cannot_change_results(damage):
    rows = paired()
    reference = {}
    verify.verify_row(rows[0], reference)
    row = rows[1]
    row["evidence"][damage] = 100000 if damage == "rallies" else "0" * 64
    with pytest.raises(ValueError, match="sporting mismatch"):
        verify.verify_row(row, reference)
