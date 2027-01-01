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
    assert report.render(EVIDENCE) == (EVIDENCE / "report.html").read_text()


@pytest.mark.parametrize("w", ["52", "61"])
def test_followup(w):
    proof, pages = read("proof" + w), read("pages" + w)
    rows = proof["controls"].copy()
    for name in ("wide", "hybrid"):
        case = read(name + w)
        assert case["continuation"] == proof["continuation"]["columns"]
        assert case["exact"] == proof["controls"][0]["exact"]
        rows.extend(case["controls"])
    for row in rows:
        item = pages[row["mode"]]
        assert item["sha256"] == row["sha256"]
        assert (
            row["bytes"]
            == item["file"]
            == sum(item[k] for k in ("body", "other_payload", "unused", "overhead"))
        )
        assert pages["stock"]["body"] - item["body"] == row["saved_body_bytes"]
    ledger = read("w" + w)["logical"]
    for axis in read("sharing" + w)["axes"].values():
        assert (
            axis["distinct_referenced_bytes"] + axis["outside_recognized_graph_bytes"]
            == ledger["stored_bytes"]
        )


def test_identity_and_link_series():
    for name in ("hybrid", "fast", "encoder", "links52", "links61"):
        data = read(name)
        rows = data.get("observations", data.get("runs"))
        assert len(rows) == 10
        assert all(r.get("exit", 0) == 0 for r in rows)
    for w in ("52", "61"):
        expected = read("hybrid" + w)["controls"][0]["dependent"]
        assert all(r["count"] == expected for r in read("links" + w)["observations"])
    assert len({r["frame_sha256"] for r in read("encoder")["runs"]}) == 1


def test_reject_mixed_page_evidence(tmp_path):
    for name in report.FILES:
        doc = read(name)
        if name == "pages52":
            doc["wide"]["sha256"] = "wrong"
        (tmp_path / (name + ".json")).write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="page inventory"):
        report.render(tmp_path)
