"""Bound the publication scan and reject a malformed active ranking interval."""

from types import SimpleNamespace

import pytest
from starlette.datastructures import QueryParams

from beta_engine.api import gen2_managed_viewer as viewer
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def bind_history(monkeypatch, positions):
    """Isolate index navigation from already covered real HTTP authentication."""
    reads = []
    timeline = [(f"rev{i}", "root", {"position": position}) for i, position in enumerate(positions)]
    probe = SimpleNamespace(
        run_id="run", pointer_id="branch", head_id="rev0", head_root="root",
        clock=SimpleNamespace(ordinal=lambda _, week: week),
        signed=SimpleNamespace(rankings=[SimpleNamespace(week=SimpleNamespace(season_index=0, week=positions[0][0]))]),
    )

    def read(_, header):
        reads.append(header)
        return header["position"]

    def select(opened, revision, project, **kwargs):
        try:
            anchor = next(i for i, row in enumerate(timeline) if row[0] == (revision or probe.head_id))
        except StopIteration:
            raise viewer.ViewerUnavailable("Saved view unavailable") from None
        return project(probe, timeline, anchor)

    monkeypatch.setattr(viewer, "_saved_view", select)
    monkeypatch.setattr(viewer, "_ranking_manifest_position", read)
    monkeypatch.setattr(viewer, "_publication_row", lambda owner, revision, position: {
        "revision_id": revision, "season_index": 0, "week": position[0],
    })
    return reads, timeline, probe


def test_partial_history_never_links_middle_of_oldest_unverified_week(monkeypatch):
    reads, _, _ = bind_history(monkeypatch, [(9, "a"), (9, "a"), (8, "b"), (8, "b"), (7, "c")])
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

def test_two_dense_weeks_continue_without_midweek_ids_or_duplicate_publications(monkeypatch):
    ranks = [(9, "a")] * 140 + [(8, "b")] * 140 + [(7, "c")]
    reads, timeline, probe = bind_history(monkeypatch, ranks)
    scans = viewer.RankingHistoryScans()
    first = viewer.viewer_ranking_history(None, revision_id="rev0", scans=scans)
    assert len(reads) == 128 and first["history_limited"] is True
    assert first["rows"] == [] and first["next_before_revision_id"] is None
    scan = first["scan_continuation"]
    assert viewer._PUBLICATION_SCAN_TOKEN.fullmatch(scan)
    assert all(row[0] not in first.values() for row in timeline[1:])
    # New Saves may extend the live branch but do not move the pinned cursor.
    timeline.insert(0, ("newer-active", "root2", {"position": (10, "future")}))
    assert probe.head_id == "rev0"
    rows = []
    for _ in range(3):
        reads.clear()
        page = viewer.viewer_ranking_history(None, revision_id="rev0", scans=scans, continuation=scan)
        assert len(reads) <= 128 and scan != page["scan_continuation"]
        assert page["revision_id"] == "rev0"
        rows.extend(page["rows"])
        scan = page["scan_continuation"]
        if scan is None:
            break
    assert scan is None and not page["history_limited"] and page["next_before_revision_id"] is None
    assert [(row["revision_id"], row["week"]) for row in rows] == [("rev139", 9), ("rev279", 8), ("rev280", 7)]


def test_ticket_rejects_wrong_scope_expiration_and_discarded_anchor(monkeypatch):
    reads, timeline, probe = bind_history(monkeypatch, [(9, "a")] * 130 + [(8, "b")])
    monotonic = [1000.0]
    monkeypatch.setattr(viewer, "monotonic", lambda: monotonic[0])
    scans = viewer.RankingHistoryScans()
    result = viewer.viewer_ranking_history(None, revision_id="rev0", scans=scans)
    token = result["scan_continuation"]
    reads.clear()
    probe.pointer_id = "private-fork"
    with pytest.raises(viewer.ViewerContinuationExpired):
        viewer.viewer_ranking_history(None, revision_id="rev0", scans=scans, continuation=token)
    assert not reads
    probe.pointer_id = "branch"

    # An anchor abandoned by Restore cannot be recovered via its old ticket.
    abandoned = timeline.pop(0)
    with pytest.raises(viewer.ViewerUnavailable, match="Saved view unavailable"):
        viewer.viewer_ranking_history(None, revision_id="rev0", scans=scans, continuation=token)
    timeline.insert(0, abandoned)
    monotonic[0] += viewer._PUBLICATION_SCAN_TTL
    with pytest.raises(viewer.ViewerContinuationExpired):
        viewer.viewer_ranking_history(None, revision_id="rev0", scans=scans, continuation=token)
    assert not reads


def test_continue_from_verified_edge_cannot_jump_over_corrupt_rank(monkeypatch):
    reads, timeline, _ = bind_history(monkeypatch, [(9, "a")] * 130 + [(8, "b")])
    scans = viewer.RankingHistoryScans()
    page = viewer.viewer_ranking_history(None, revision_id="rev0", scans=scans)
    timeline[128][2]["position"] = (10, "invalid jump")
    reads.clear()
    with pytest.raises(G2IntegrityError, match="not monotone"):
        viewer.viewer_ranking_history(None, revision_id="rev0", scans=scans, continuation=page["scan_continuation"])
    assert len(reads) == 2


def test_ticket_cache_is_globally_bounded_and_not_persistent(monkeypatch):
    _, _, probe = bind_history(monkeypatch, [(9, "a")])
    monkeypatch.setattr(viewer, "_MAX_PUBLICATION_SCAN_TOKENS", 2)
    scans = viewer.RankingHistoryScans()
    first = scans.issue(probe, 127, "internala", (9, "a"))
    two = scans.issue(probe, 254, "internalb", (8, "b"))
    three = scans.issue(probe, 381, "internalc", (7, "c"))
    with pytest.raises(viewer.ViewerContinuationExpired):
        scans.resolve(probe, first)
    assert scans.resolve(probe, two).offset == 254
    assert scans.resolve(probe, three).offset == 381
    with pytest.raises(viewer.ViewerContinuationExpired):
        viewer.RankingHistoryScans().resolve(probe, three)


def test_scan_header_is_never_an_unpinned_or_direct_query_cursor():
    token = "z" * 32
    assert viewer.parse_ranking_history_options(QueryParams("revision_id=rev0"), continuation=token)["continuation"] == token
    for query, supplied in [("", token), ("revision_id=rev0&before_revision_id=rev1", token),
                            ("revision_id=rev0&scan_continuation=" + token, None),
                            ("revision_id=rev0", "not-a-valid-token")]:
        with pytest.raises(ValueError):
            viewer.parse_ranking_history_options(QueryParams(query), continuation=supplied)
