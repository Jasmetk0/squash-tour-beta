"""Bound the publication scan and reject a malformed active ranking interval."""

from types import SimpleNamespace

import pytest

from beta_engine.api import gen2_managed_viewer as viewer
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def bind_history(monkeypatch, positions):
    """Isolate index navigation from already covered real HTTP authentication."""
    reads = []
    timeline = [(f"rev{i}", "root", {"position": position}) for i, position in enumerate(positions)]
    probe = SimpleNamespace(
        run_id="run", pointer_id="branch", head_id="rev0",
        clock=SimpleNamespace(ordinal=lambda _, week: week),
        signed=SimpleNamespace(rankings=[SimpleNamespace(week=SimpleNamespace(season_index=0, week=positions[0][0]))]),
    )

    def read(_, header):
        reads.append(header)
        return header["position"]

    monkeypatch.setattr(viewer, "_saved_view", lambda opened, rev, project, **kwargs: project(probe, timeline, 0))
    monkeypatch.setattr(viewer, "_ranking_manifest_position", read)
    monkeypatch.setattr(viewer, "_publication_row", lambda owner, revision, position: {
        "revision_id": revision, "season_index": 0, "week": position[0],
    })
    return reads


def test_partial_history_never_links_middle_of_oldest_unverified_week(monkeypatch):
    reads = bind_history(monkeypatch, [(9, "a"), (9, "a"), (8, "b"), (8, "b"), (7, "c")])
    monkeypatch.setattr(viewer, "_MAX_PUBLICATION_SCAN", 3)
    result = viewer.viewer_ranking_history(None, revision_id="rev0")
    assert len(reads) == 3 and result["history_limited"] is True
    assert result["rows"] == [{"revision_id": "rev1", "season_index": 0, "week": 9}]
    assert result["next_before_revision_id"] == "rev1"
    reads.clear()
    result = viewer.viewer_ranking_history(None, revision_id="rev0", before_revision_id="rev1")
    assert len(reads) == 3 and result["history_limited"] is True
    assert result["rows"] == [] and result["next_before_revision_id"] is None


@pytest.mark.parametrize("positions", [[(9, "a"), (9, "unexpected")], [(9, "a"), (10, "future")]])
def test_invalid_active_week_edge_fails_closed(monkeypatch, positions):
    bind_history(monkeypatch, positions)
    with pytest.raises(G2IntegrityError, match="not monotone"):
        viewer.viewer_ranking_history(None)
