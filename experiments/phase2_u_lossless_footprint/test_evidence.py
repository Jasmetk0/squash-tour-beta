"""Cross-check only released aggregates. No raw careers required."""

import json
from pathlib import Path

import pytest

import anatomy
import report
import scale

EVIDENCE = Path(__file__).parent / "evidence"


def read(name):
    return json.loads((EVIDENCE / (name + ".json")).read_text())


@pytest.mark.parametrize("w", ["52", "61"])
def test_balance(w):
    ledger, proof, fields = read("w" + w), read("proof" + w), read("anatomy" + w)
    physical, logical = ledger["physical"], ledger["logical"]
    assert (
        sum(r["bytes"] for r in physical["tables"]) + physical["freelist_bytes"]
        == physical["total_bytes"]
        == proof["source_bytes"]
    )
    assert (
        fields["raw_bytes"]
        == sum(fields["by_token_bytes"].values())
        == sum(fields["by_log_bytes"].values())
    )
    assert sum(s["matches"] for s in fields["slots"]) == logical["matches"]
    assert proof["continuation"]["columns"] == proof["continuation"]["token"]
    for row in proof["controls"]:
        assert row["exact"]["canonical_bytes"] == logical["raw_bytes"]
        assert row["exact"]["repacked"] == 0


def test_series():
    for name in ("python", "native"):
        rows = read(name)["observations"]
        assert len(rows) == 20 and all(r["exit"] == 0 for r in rows)
        for candidate in ("token", "columns"):
            assert (
                "".join(r["arm"] for r in rows if r["candidate"] == candidate)
                == "AAABBABAAB"
            )
    for rows in read("scale")["modes"].values():
        assert [x["synthetic_seasons"] for x in rows] == list(scale.STEPS)
        assert all(r["closed_bytes"] <= scale.LIMIT for r in rows)


def test_lexical():
    assert list(anatomy.lexemes(rb'{"x_id":"q\":5","k":1.0e-5,"a":[1,true]}')) == [
        ("key", b'"x_id"'),
        ("id", rb'"q\":5"'),
        ("key", b'"k"'),
        ("decimal", b"1.0e-5"),
        ("key", b'"a"'),
        ("integer", b"1"),
        ("literal", b"true"),
    ]


def test_report():
    assert report.render(EVIDENCE) + "\n" == (EVIDENCE / "report.html").read_text()
