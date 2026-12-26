"""Run the pinned #2397 planner against synthetic Python package metadata.

From the repository root with the pinned Git object available:
python -m tests.support.ordinary_template_review_cli
No player, historical profile, approval or Run payload is written.
"""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from tests.api.test_gen2_ordinary_template_review import _fixture, _metadata

PLANNER = "be2fce5afc7d140a05b4e40b8ffb30d1e2f8c2a9:docs/coordination/packages/sport_template_review.mjs"
BLOB = "33cd489901d5cf2ef66217cf6049afdce49170e7"


def _invoke(planner, mode, *inputs, status=0):
    paths = []
    for index, obj in enumerate(inputs):
        path = planner.parent / f"input-{index}.json"
        path.write_text(json.dumps(obj), encoding="utf-8")
        paths.append(path)
    result = subprocess.run(["node", planner, mode, *paths], capture_output=True, text=True, timeout=30)
    assert result.returncode == status, (result.stderr, result.returncode)
    if status == 2:
        return result.stderr
    return json.loads(result.stdout)


def _references(plan):
    packets = plan["template_packets"] + plan["exception_packets"]
    references = []
    for packet in packets:
        raw = json.dumps(packet["payload"], sort_keys=True, separators=(",", ":")).encode()
        assert sha256(raw).hexdigest() == packet["digest"]
        references.append({"kind": packet["payload"]["kind"], "digest": packet["digest"]})
    return references


def _check_planner(planner):
    self_test = _invoke(planner, "--self-test")
    assert self_test["passed"] == self_test["total"] > 0
    data = _metadata(*_fixture(27))
    plan = _invoke(planner, "plan", data)
    assert plan["status"] == "REVIEW_METADATA_ONLY" and not plan["unresolved"]
    assert len(plan["coverage"]) == 27 and all(c["review_candidate"] == 2 for c in plan["coverage"])
    template, = plan["template_packets"]
    exception, = plan["exception_packets"]
    assert len(template["payload"]["editions"]) == 54
    assert exception["payload"]["template_packet_sha256"] == template["digest"]
    refs = _references(plan)
    reversed_data = {**data, "bindings": data["bindings"][::-1]}
    comparison = _invoke(planner, "compare", reversed_data, refs)
    assert len(comparison["matching"]) == 2
    assert not comparison["missing"] and not comparison["stale_or_unknown"]

    changed = _metadata(*_fixture(27, later_week=18))
    comparison = _invoke(planner, "compare", changed, refs, status=1)
    assert not comparison["matching"]
    for key in ("missing", "stale_or_unknown"):
        assert sorted(ref["kind"] for ref in comparison[key]) == ["exception", "template"]
    missing = {**data, "bindings": data["bindings"][:-1]}
    assert "missing edition" in _invoke(planner, "plan", missing, status=2)
    print(f"Planner checks={self_test['passed']} synthetic_years=27 editions=54 templates=1 exceptions=1 "
          "matching=2 stale_after_edit=2 missing_binding_rejected=1")


def _check_seeded_openings(planner):
    from tests.api.test_gen2_ordinary_template_review import _opening_review
    from tests.api.test_gen2_ordinary_template_wild_cards import OPEN28, OPEN32

    for shape in (OPEN28, OPEN32):
        for slots in (0, 2):
            data = _metadata(*_opening_review(shape, slots))
            plan = _invoke(planner, "plan", data)
            assert plan["status"] == "REVIEW_METADATA_ONLY" and not plan["unresolved"]
            packet, = plan["template_packets"]
            assert packet["payload"]["template"]["version"] == "v1"
            assert [r["id"] for r in packet["payload"]["editions"]] == [e["id"] for e in data["expected_editions"]]
            refs = _references(plan)
            assert len(refs) == 1
            changed = _metadata(*_opening_review(shape, slots, revised=True))
            mismatch = _invoke(planner, "compare", changed, refs, status=1)
            assert mismatch["stale_or_unknown"] == refs
            assert not mismatch["matching"] and len(mismatch["missing"]) == 1
    print("W52 seeded opening scopes=4 synthetic_bindings=8 changed_bulletins_rejected=4")


def main():
    source = subprocess.check_output(["git", "show", PLANNER])
    actual = subprocess.check_output(["git", "hash-object", "--stdin"], input=source).decode().strip()
    if actual != BLOB:
        raise ValueError("Unexpected planner version")
    with TemporaryDirectory() as directory:
        planner = Path(directory) / "review.mjs"
        planner.write_bytes(source)
        _check_planner(planner)
        _check_seeded_openings(planner)


if __name__ == "__main__":
    main()
