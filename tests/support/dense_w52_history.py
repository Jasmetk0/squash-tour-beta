"""Read every finished edition from one Saved ATP position, even with deferred Admin history."""
from time import perf_counter
from urllib.parse import urlencode

from tests.api.test_saved_revision_history_api import _request

_POSITION = ("run_id", "branch_id", "saved_head_revision_id", "draft_version",
             "checkpoint_fingerprint", "tour_fingerprint")


def _read_edition(tour, eid):
    query = urlencode({"edition_id": eid})
    status, payload = _request("GET", f"{tour.url}/closed-history?{query}", timeout=600)
    assert status == 200, ("closed-history", eid, status)
    return payload


def _catalogue(view, expected):
    live = view["edition_evidence"]
    if "deferred_history" not in view:
        assert expected.keys() <= live.keys(), "missing completed edition"
        return []
    deferred = view["deferred_history"]
    assert deferred["schema_version"] == "gen2_deferred_history.v2"
    seasons = deferred["seasons"]
    assert deferred["complete"] is (not seasons)
    seen = set(live)
    indexes = set()
    for season in seasons:
        index = season["season_index"]
        assert type(index) is int and index >= 0 and index not in indexes, "invalid season"
        indexes.add(index)
        assert season["editions"], "empty season"
        for row in season["editions"]:
            eid = row["edition_id"]
            assert eid not in seen, "duplicate edition"
            assert expected.get(eid) == index == row["week"]["season_index"], "wrong season"
            seen.add(eid)
    assert expected.keys() <= seen, "missing completed edition"
    return seasons


def _checked_part(view, row, part):
    assert part["schema_version"] == "gen2_closed_history.v1"
    for key in _POSITION:
        assert part[key] == view[key], f"closed-history changed {key}"
    assert part["editions"] == [row], "changed edition catalogue"
    evidence = part["edition_evidence"]
    assert evidence.keys() == {row["edition_id"]}, "wrong edition set"
    return evidence[row["edition_id"]]


def completed_evidence(tour, view, expected):
    """Yield the live subset and then one edition at a time. Never retain all HTTP responses."""
    seasons = _catalogue(view, expected)
    for eid, value in view["edition_evidence"].items():
        if eid in expected:
            yield eid, value
    for season in seasons:
        elapsed = 0.0
        for row in season["editions"]:
            eid = row["edition_id"]
            start = perf_counter()
            value = _checked_part(view, row, _read_edition(tour, eid))
            elapsed += perf_counter() - start
            yield eid, value
        print(f"ATP_HISTORY season_index={season['season_index']} editions={len(season['editions'])} "
              f"elapsed_s={elapsed:.6f}", flush=True)
