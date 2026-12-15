"""Reconcile the static review with both pinned archives without a deep CI checkout."""

import gzip
import json
import sys
from argparse import Namespace
from collections import defaultdict
from hashlib import sha256

import pytest

from tools.suite_inventory import review
from tools.suite_inventory.__main__ import (
    LOCAL,
    main,
    read_review,
    reviewed,
    verified_archive,
)
from tools.suite_inventory.paths import Workspace

pytestmark = pytest.mark.pr_critical
SOURCE = "642e209574408af660c8c44713e6e6133812aad9"
TEST = "tests/api/test_gen2_internal.py"
PAIR = TEST + "::test_internal_gen2_migration_play_replay_and_gen1_fallback"
WORKFLOW = ".github/workflows/saved-v2-acceptance.yml"


def query(**changes):
    defaults = {"identity": None, "role": None, "technology": None, "mechanism": None, "verify_source": False}
    return Namespace(**(defaults | changes))


@pytest.fixture(scope="module")
def snapshot():
    data = verified_archive(LOCAL.committed, LOCAL, expected=review.INVENTORY)
    return data, review.read(LOCAL, data)


def test_same_fixed_identity_links_case_fixtures_and_role_evidence(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["inventory", "review", PAIR])
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["revision"]["sha"] == SOURCE
    assert result["inventory"]["case"]["id"] == PAIR
    assert "pr_critical" not in result["inventory"]["case"]["marks"]
    assert result["source_review"]["technology"] == "mixed"
    assert result["baseline_role_differences"] == {"modules": 792, "workflows": 34}
    assert result["node_reviews"][PAIR]["mechanism"] == "migration-runtime"
    assert result["node_reviews"][PAIR]["component"]["path"] == "src/beta_engine/experiment_gen2/runtime_l5.py"
    assert "dirty copy" in result["node_reviews"][PAIR]["contract"]
    assert len(result["node_reviews"]) == 1
    assert result["inventory"]["contract"]
    assert "tests/api/conftest.py::prepared_slots_w52" in result["inventory"]["providers"]


def test_mechanisms_and_workflow_labels_are_independent(snapshot):
    data, notes = snapshot
    result = review.report(query(), notes, data, LOCAL)
    assert result["modules"]["total"] == 1465
    assert result["workflows"]["total"] == 60
    assert result["modules"]["roles"]["G"] == result["workflows"]["roles"]["G"] == 0
    assert sum(result["gen2_mechanisms"].values()) == 49
    assert notes["records"][WORKFLOW]["technology"] == "saved_v2"
    assert "A" not in notes["records"][WORKFLOW]["roles"]
    mechanism = query(role="A", technology="mixed", mechanism="migration-runtime")
    migrations = review.report(mechanism, notes, data, LOCAL)["node_reviews"]
    assert len(migrations) == 3 and PAIR in migrations
    excluded = query(technology="gen1", mechanism="migration-runtime")
    assert not review.report(excluded, notes, data, LOCAL)["node_reviews"]


def test_review_does_not_assign_all_browser_scenarios_to_one_runtime(snapshot):
    data, notes = snapshot
    result = review.report(query(role="C", technology="mixed"), notes, data, LOCAL)
    driver = "web/acceptance/saved_branch_archive_import_browser.py"
    assert "inline" in result["records"][driver]["contract"]
    assert "Saved v2" in result["records"][driver]["contract"]
    assert WORKFLOW not in result["records"]
    helper = "scripts/saved_tour_calendar_browser_checks.py"
    assert notes["records"][helper]["technology"] == "gen1"
    assert "C" in notes["records"][helper]["roles"]
    assert helper in review.report(query(role="C"), notes, data, LOCAL)["records"]
    assert helper not in result["records"]


def _original_parts(notes, cross):
    originals = dict(notes["records"])
    for edit in cross["proposed_edits"]:
        row = originals[edit["path"]]
        assert row["origin"] == [edit["table"].removesuffix(".tsv"), edit["row"]]
        assert all(row[field] == value for field, value in edit["after"].items())
        originals[edit["path"]] = row | edit["before"]
    return originals | notes["nodes"]


def _tsv(name, row):
    subject = row["evidence"]
    target = row["component"]
    assert subject["path"] == name.partition("::")[0]
    tags = [row["mechanism"]] if "mechanism" in row else [row["roles"], row["technology"]]
    cells = [name, *tags, str(subject["line"]), target["path"], str(target["line"]), row["contract"], row["keep"]]
    return ("\t".join(cells) + "\n").encode()


def test_original_assignments_can_be_reconstructed_with_corrected_rows(snapshot):
    _, notes = snapshot
    cross = json.loads((LOCAL.committed / "relevance-cross.json").read_bytes())
    assert cross["commit"] == SOURCE and len(cross["proposed_edits"]) == 5
    parts = defaultdict(dict)
    for name, row in _original_parts(notes, cross).items():
        label, number = row["origin"]
        assert number not in parts[label]
        parts[label][number] = _tsv(name, row)
    assert parts.keys() == notes["parts"].keys()
    for label, meta in notes["parts"].items():
        numbers = range(1, meta["rows"] + 1)
        assert sorted(parts[label]) == list(numbers)
        raw = b"".join(parts[label][i] for i in numbers)
        assert sha256(raw).hexdigest() == meta["sha256"]


def _alter(table, key, values):
    return table | {key: table[key] | values}


def test_incomplete_classification_cannot_substitute_for_the_review(snapshot):
    data, notes = snapshot
    rows = notes["records"]
    cases = notes["nodes"]
    entry = rows[TEST]
    tampered = [
        {"revision": data["revision"] | {"sha": "a" * 40}},
        {"inventory_sha256": "0" * 64},
        {"records": {k: v for k, v in rows.items() if k != WORKFLOW}},
        {"records": _alter(rows, TEST, {"technology": "native"})},
        {"records": _alter(rows, TEST, {"component": entry["evidence"]})},
        {"records": _alter(rows, TEST, {"evidence": entry["component"]})},
        {"nodes": {k: v for k, v in cases.items() if k != PAIR}},
        {"nodes": _alter(cases, PAIR, {"mechanism": "filename"})},
        {"nodes": _alter(cases, PAIR, {"contract": " "})},
        {"nodes": _alter(cases, PAIR, {"keep": ""})},
    ]
    for change in tampered:
        with pytest.raises(ValueError):
            review.validate(notes | change, data)
    modified = _alter(rows, TEST, {"roles": "G"})
    with pytest.raises(ValueError, match="invalid classification"):
        read_review(notes | {"records": modified}, data["revision"], data["graph"], data["workflows"])


def test_edited_or_independently_resealed_reports_fail_closed(tmp_path, snapshot):
    data, _ = snapshot
    sandbox = Workspace(tmp_path)
    sandbox.committed.mkdir(parents=True)
    for name in ("summary.json", "inventory.json.gz", "relevance-cross.json", "source-review.json.gz"):
        (sandbox.committed / name).write_bytes((LOCAL.committed / name).read_bytes())
    peer = sandbox.committed / "relevance-cross.json"
    peer.write_bytes(peer.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="Cross-review digest"):
        review.read(sandbox, data)
    (sandbox.committed / "source-review.json.gz").write_bytes(gzip.compress(b"{}"))
    with pytest.raises(ValueError, match="Source review digest"):
        review.read(sandbox, data)
    raw = gzip.decompress((sandbox.committed / "inventory.json.gz").read_bytes()) + b" "
    (sandbox.committed / "inventory.json.gz").write_bytes(gzip.compress(raw))
    summary = sandbox.committed / "summary.json"
    record = json.loads(summary.read_bytes())
    summary.write_text(json.dumps(record | {"json_sha256": sha256(raw).hexdigest()}), encoding="utf-8")
    assert verified_archive(sandbox.committed, sandbox)["revision"] == data["revision"]
    with pytest.raises(ValueError, match="reviewed snapshot"):
        reviewed(query(), workspace=sandbox)


def test_ambiguous_and_unknown_queries_fail(snapshot):
    data, notes = snapshot
    with pytest.raises(ValueError, match="No collected case"):
        reviewed(query(identity=TEST + "::unknown"))
    for args in (query(identity="missing"), query(identity=PAIR, role="A"), query(identity=TEST, mechanism="component")):
        with pytest.raises(ValueError):
            review.report(args, notes, data, LOCAL)


def test_joint_removal_of_the_gen2_role_and_its_cases_does_not_change_the_reference(snapshot):
    data, notes = snapshot
    records = _alter(notes["records"], TEST, {"roles": "BCD"})
    remaining = {k: v for k, v in notes["nodes"].items() if not k.startswith(TEST + "::")}
    with pytest.raises(ValueError, match="module roster"):
        review.validate(notes | {"records": records, "nodes": remaining}, data)
