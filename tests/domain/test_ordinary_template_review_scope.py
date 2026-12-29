"""Only path metadata is needed. No research files enter the test package."""
import json

import pytest

from scripts.atp_q16_review_scope import (
    EXTENDED, EXTENSION, LEGACY, SCOPE, _pinned_packet, combined_scope, component_digests, resolve_scope,
)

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


@pytest.mark.parametrize("path,schema", [(SCOPE, LEGACY), (EXTENSION, EXTENDED)])
def test_review_pin_reads_the_same_content_across_checkout_platforms(tmp_path, path, schema):
    copy = tmp_path / "packet.json"
    copy.write_bytes(path.read_text(encoding="utf-8").replace("\n", "\r\n").encode())
    assert _pinned_packet(copy, schema) == _pinned_packet(path, schema)


def _digests(packets, rows):
    return {name: (revision, count, digest) for name, revision, count, digest in component_digests(packets, rows)}


def test_same_year_swap_preserves_counts_but_invalidates_exact_selection(tmp_path):
    packets = _packets()
    rows = _combined(*packets)
    baseline = _digests(packets, rows)
    assert baseline == _digests(packets, reversed(rows))
    original, _ = packets
    source = next(s for s in original["sources"] if s["main28"] and s["main32"])
    a, b = source["main28"], source["main32"]
    a[0], b[0] = b[0], a[0]
    reassigned = _digests(packets, _combined(*packets))
    assert {k: v[:2] for k, v in baseline.items()} == {k: v[:2] for k, v in reassigned.items()}
    assert {k for k in baseline if baseline[k] != reassigned[k]} == {
        "q16-main28-seed-layers", "q16-main32-seed-layers",
    }
    candidate = tmp_path / "swapped.json"
    candidate.write_text(json.dumps(original), encoding="utf-8")
    with pytest.raises(ValueError, match="pinned draft"):
        _pinned_packet(candidate, LEGACY)


@pytest.mark.parametrize("change", ["commit", "definition", "duplicate", "unknown"])
def test_digest_covers_tree_and_rule_and_refuses_ambiguous_assignments(change):
    packets = _packets()
    rows = _combined(*packets)
    baseline = _digests(packets, rows)
    selected = rows[0]["component"]
    if change == "commit":
        rows[0]["commit"] = "0" * 40
    elif change == "definition":
        rule = next(c for c in packets[0]["components"] if c["id"] == selected)
        rule["qualification_seed_count"] += 1
    else:
        if change == "duplicate":
            rows.append(rows[0])
        else:
            rows[0]["revision"] += 1
        with pytest.raises(ValueError, match="seed assignment"):
            _digests(packets, rows)
        return
    after = _digests(packets, rows)
    assert {k for k in baseline if baseline[k] != after[k]} == {selected}


@pytest.mark.parametrize("field", ["year", "profiles", "commit", "approval"])
def test_invalid_extension_is_rejected_before_reading_any_repository_tree(field):
    original, extension = _packets()
    source = extension["sources"][-1]
    if field == "approval":
        extension[field] = 0
    elif field == "commit":
        source[field] = None
    else:
        source[field] = float(source[field])

    def no_reads(*args):
        pytest.fail("A malformed extension must not trigger repository reads")

    with pytest.raises(ValueError, match="distinct years|profile tree|unapproved"):
        combined_scope(original, extension, no_reads)


@pytest.mark.parametrize("revision", [True, 1.0])
@pytest.mark.parametrize("owner", ["assignment", "component"])
def test_digest_never_aliases_an_integer_revision(owner, revision):
    packets = _packets()
    rows = _combined(*packets)
    target = rows[0] if owner == "assignment" else packets[0]["components"][0]
    target["revision"] = revision
    with pytest.raises(ValueError, match="seed assignment"):
        _digests(packets, rows)
