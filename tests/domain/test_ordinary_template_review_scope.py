"""Only path metadata is needed. No research files enter the test package."""
import json

import pytest

from scripts.atp_q16_review_scope import EXTENSION, SCOPE, combined_scope, resolve_scope

pytestmark = pytest.mark.pr_critical


def _resolve(packet):
    counts = {(s["commit"], s["year"]): s["profiles"] for s in packet["sources"]}

    def paths(commit, year):
        return [f"synthetic-{n:03}.md" for n in range(counts[commit, year])]

    return resolve_scope(packet, paths)


def test_draft_q16_components_have_disjoint_exact_scopes():
    packet = json.loads(SCOPE.read_text(encoding="utf-8"))
    rows = _resolve(packet)
    assert len({r["candidate"] for r in rows}) == len(rows) == 170
    assert {r["revision"] for r in rows} == {1}
    for component in packet["components"]:
        assert component["policy"] == "template-count.v2"
        assert component["qualification_seed_count"] == 8
        assert component["qualification_sections"] == [4] * 4
    first = packet["sources"][0]
    first["main28"].append(first["main32"][0])
    with pytest.raises(ValueError, match="duplicate"):
        _resolve(packet)


@pytest.mark.parametrize("key", ["approval", "distribution"])
def test_candidate_lists_cannot_authorize_release(key):
    packet = json.loads(SCOPE.read_text(encoding="utf-8"))
    with pytest.raises(ValueError, match="unapproved"):
        _resolve({**packet, key: True})


def _packets():
    return tuple(json.loads(p.read_text(encoding="utf-8")) for p in (SCOPE, EXTENSION))


def _combined(original, extension):
    counts = {(s["commit"], s["year"]): s["profiles"] for s in original["sources"]}

    def paths(commit, year):
        return [f"synthetic-{n:03}.md" for n in range(counts[commit, year])]

    return combined_scope(original, extension, paths)


def test_seven_components_cover_exact_disjoint_review_keys():
    from collections import Counter

    original, extension = _packets()
    rows = _combined(original, extension)
    assert rows[:170] == _resolve(original)
    assert len({r["candidate"] for r in rows}) == len(rows) == 202
    assert Counter(int(r["candidate"].split("/")[0]) for r in rows) == {
        2016: 12, 2020: 9, 2022: 44, 2023: 33, 2024: 4, 2025: 50, 2026: 50,
    }


@pytest.mark.parametrize("field,value", [
    ("revision", 2), ("revision", True), ("policy", "template-count.v1"),
    ("qualification_seed_count", 6), ("qualification_sections", [4] * 5),
    ("main_seed_count", 4), ("main_physical_capacity", 64),
])
def test_unreviewed_component_edits_are_rejected(field, value):
    original, extension = _packets()
    extension["components"][0][field] = value
    with pytest.raises(ValueError, match="Unexpected seed component"):
        _combined(original, extension)


def test_extension_cannot_shadow_earlier_scope_or_switch_trees():
    original, extension = _packets()
    first = extension["sources"][0]
    first["indices"]["q24-main48-seed-layers"][0] = 3
    with pytest.raises(ValueError, match="two seed components"):
        _combined(original, extension)
    first["commit"] = "0" * 40
    with pytest.raises(ValueError, match="annual source"):
        _combined(original, extension)
