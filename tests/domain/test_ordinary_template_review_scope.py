"""Only path metadata is needed. No research files enter the test package."""
import json

import pytest

from scripts.atp_q16_review_scope import SCOPE, resolve_scope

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
