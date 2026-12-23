"""Older seasons on demand: the same evidence as a full inspection, read only when opened."""

from contextlib import closing
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import closed_seasons, inspection_workers
from beta_engine.experiment_gen2.ledger import GENESIS, G2IntegrityError
from tests.api.test_gen2_native_qmain_season_campaign import (
    GROUPS,
    _advance_to,
    _approve_pair,
    _campaign_root,
    _play_and_confirm_pair,
    _position,
)
from tests.support.gen2_http import call


def _history(tour, expected=200, **selection):
    query = "&".join(f"{key}={value}" for key, value in selection.items())
    return call("GET", f"{tour.url}/closed-history?{query}", expected)


def _merged(*parts):
    rows = {}
    for part in parts:
        for player, results in part.items():
            rows.setdefault(player, []).extend(results)
    return {player: sorted(items, key=lambda r: r["source_fingerprint"]) for player, items in rows.items()}


def _same_history(tour, view, full):
    """The overview and the opened seasons together are exactly the full inspection."""
    deferred = view["deferred_history"]
    parts = [_history(tour, season_index=row["season_index"]) for row in deferred["seasons"]]
    evidence = [part["edition_evidence"] for part in parts]
    assert {k: v for part in (*evidence, view["edition_evidence"]) for k, v in part.items()} == (
        full["edition_evidence"])
    assert _merged(*(part["contributions"] for part in parts), view["contributions"]) == _merged(
        full["contributions"])
    kept = view.keys() - {"edition_evidence", "contributions", "deferred_history"}
    assert kept == full.keys() - {"edition_evidence", "contributions"}
    assert [key for key in kept if view[key] != full[key]] == []
    for part, row in zip(parts, deferred["seasons"], strict=True):
        assert part["editions"] == row["editions"]
        assert part["saved_head_revision_id"] == view["saved_head_revision_id"]
        assert part["draft_version"] == view["draft_version"]


def _damage(database, run, branch, edition):
    """Break the archived slots of one older Edition in place."""
    from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store

    with closing(L5Store(database, run_id=run)) as store:
        head = store.branch_head(run, branch)
        part = store.get_json(store.read_header(run, *head)["summary"])["closed"]["cp.events"]
        events = ClosedSeq("cp.events", part["base"], part["pages"], part["tail"]).element_digests(store)
        damaged = [d for d in events if f'"{edition}"' in store.get_blob(d)]
        with store.db:
            for digest in damaged:
                store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"damaged", digest))
    return len(damaged)


@pytest.mark.smoke
def test_older_season_is_read_when_opened_and_equals_the_full_history(tmp_path, monkeypatch):
    career = _campaign_root(tmp_path)
    old, recent = GROUPS
    with career.serve() as tour:
        fields = _approve_pair(tour, 0, _advance_to(tour, 0, 2))
        _advance_to(tour, 0, 4)
        _play_and_confirm_pair(tour, fields)
        first = _advance_to(tour, 0, 5)
        fields = _approve_pair(tour, 1, _advance_to(tour, 1, 3))
        _advance_to(tour, 1, 5)
        _play_and_confirm_pair(tour, fields)
        _advance_to(tour, 1, 6)
    with career.serve() as tour:
        full = tour.view()
        assert "deferred_history" not in full
        _history(tour, 404, season_index=0)

    monkeypatch.setenv(closed_seasons.FLAG, "1")
    with career.serve() as tour:
        # One Edition can be opened before any overview was read.
        detail = _history(tour, edition_id=old[1])
        assert detail["edition_evidence"] == {old[1]: full["edition_evidence"][old[1]]}
        view = tour.view()
        assert view["edition_evidence"].keys() == set(recent)
        deferred = view["deferred_history"]
        assert not deferred["complete"] and [r["season_index"] for r in deferred["seasons"]] == [0]
        assert {e["edition_id"] for e in deferred["seasons"][0]["editions"]} == set(old)
        _same_history(tour, view, full)
        for query, status in (("", 422), ("season_index=0&edition_id=" + old[0], 422), ("season_index=-1", 422),
                              ("season_index=7", 404), ("edition_id=unknown", 404)):
            call("GET", f"{tour.url}/closed-history?{query}", status)

        # A Working Draft and its Save extend the same history.
        tour.step("transition", "on-demand-next-week")
        draft = tour.view()
        assert not draft["saved"] and draft["deferred_history"] == deferred
        assert _history(tour, edition_id=old[0])["draft_version"] == draft["draft_version"]
        later = tour.save()
        assert later["saved"] and later["edition_evidence"] == view["edition_evidence"]

        # Back in the first season its Editions are current again; the later ones do not exist.
        tour.restore(first["saved_head_revision_id"])
        restored = tour.view()
        assert _position(restored) == (0, 5)
        assert restored["deferred_history"] == {
            "schema_version": "gen2_deferred_history.v1", "seasons": [], "complete": True}
        assert restored["edition_evidence"] == first["edition_evidence"]
        assert _merged(restored["contributions"]) == _merged(first["contributions"])
        _history(tour, 404, edition_id=recent[0])
        tour.restore(later["saved_head_revision_id"])

    # Damage in an older season stops its own detail. The untouched seasons stay readable, and
    # the full inspection refuses as before.
    assert _damage(career.database, career.run, career.source, old[0])
    with career.serve() as tour:
        view = tour.view()
        assert view["edition_evidence"] == later["edition_evidence"]
        for _ in range(2):
            assert "does not inflate" in str(_history(tour, 409, edition_id=old[0]))
            _history(tour, 409, season_index=0)
    monkeypatch.delenv(closed_seasons.FLAG)
    with career.serve() as tour:
        call("GET", tour.url, 409)


@pytest.mark.pr_critical
def test_both_reading_modes_together_are_refused(tmp_path, monkeypatch):
    from beta_engine.api.gen2_admin import create_gen2_admin_app

    monkeypatch.setenv(closed_seasons.FLAG, "1")
    monkeypatch.setenv("SQUASH_GEN2_READ_V2", "1")
    with pytest.raises(ValueError, match="SQUASH_GEN2_HISTORY_ON_DEMAND"):
        create_gen2_admin_app(tmp_path / "missing.sqlite", "run", "branch")


def _runtime(segments, texts):
    events = tuple(d for elements, _ in segments for d in elements)
    rows, start = {}, 0
    for index, (elements, keys) in enumerate(segments):
        rows[f"segment-{index}"] = {"start": start, "elements": list(elements), "keys": list(keys)}
        start += len(elements)
    closed = SimpleNamespace(
        base=len(events), segments=lambda _: list(rows), _check_segment=lambda _: None)
    sink = SimpleNamespace(get_json=rows.__getitem__, get_blob=texts.__getitem__, pending={})
    return SimpleNamespace(closed={"cp.events": closed}, sink=sink), events


@pytest.mark.pr_critical
def test_segment_keys_select_and_never_replace_the_complete_check(monkeypatch):
    week, slot = '{"week":1}', '{"accepted":[],"scheduled":["%s"]}'
    texts = {"w1": week, "a": slot % "cup", "b": slot % "cup-b", "w2": week, "c": slot % "other"}
    segments = [(("w1", "a", "b"), ("cmd:1", "match:cup:main:R1-N1", "match:cup-b:R1-N1")),
                (("w2", "c"), ("match:other:R1-N1",))]
    runtime, events = _runtime(segments, texts)
    scanned = []

    def scan(projection, digests):
        scanned.append(tuple(digests))
        projection.rows = {eid: (eid, ()) for eid in projection.ids if eid != "lost"}

    monkeypatch.setattr(closed_seasons, "_event", lambda _, digest: None)
    monkeypatch.setattr(closed_seasons, "_scan", scan)
    monkeypatch.setattr(inspection_workers, "segment_rows", lambda *_: None)
    full = []

    def tail(_, authorities, evs):
        full.append((authorities, evs))
        return {"lost": ("found by the full scan", ())}

    monkeypatch.setattr(closed_seasons, "_project_tail", tail)
    # Only the slot that names the Edition is decoded; a similar name does not match.
    assert closed_seasons._project(runtime, {"cup": "x"}, events) == {"cup": ("cup", ())}
    assert scanned.pop() == ("w1", "a") and not full
    # A whole segment needs no selection inside it.
    assert list(closed_seasons._project(runtime, {"cup-b": "y", "cup": "x"}, events)) == ["cup-b", "cup"]
    assert scanned.pop() == ("w1", "a", "b") and not full
    # Without a key, or without a week boundary, the complete closed prefix decides.
    assert closed_seasons._project(runtime, {"lost": "z"}, events)["lost"][0].startswith("found")
    assert full.pop() == (("z",), events) and not scanned
    monkeypatch.setattr(closed_seasons, "_event", lambda _, digest: digest)
    monkeypatch.setattr(closed_seasons, "_project_tail", lambda *_: {"other": ("whole", ())})
    assert closed_seasons._project(runtime, {"other": "o"}, events) == {"other": ("whole", ())}
    assert not scanned


@pytest.mark.pr_critical
def test_catalogue_follows_only_the_authenticated_directory(monkeypatch):
    from beta_engine.experiment_gen2 import edition_inspection as history

    def row(eid, season):
        return '{"edition":{"edition_id":"%s","name":"%s","week":{"season_index":%d,"week":3}}}' % (eid, eid, season)

    texts = {"d1": row("one", 0), "d2": row("two", 1), "d3": row("one", 1)}
    monkeypatch.setattr(closed_seasons, "_read", lambda _, digest: texts[digest])
    projected = []

    def project(_, ids, events):
        projected.append(tuple(ids))
        return {eid: ('{"matches":[],"results":[]}', ()) for eid in ids}

    monkeypatch.setattr(closed_seasons, "_project", project)

    def sequence(digests):
        return SimpleNamespace(base=len(digests), element_digests=lambda _: list(digests))

    def window(digests):
        return SimpleNamespace(base=len(digests), acc=history.acc_fold(GENESIS, digests))

    def close(editions, events):
        runtime.closed.update({"tour.editions": sequence(editions), "cp.events": sequence(events)})
        runtime.windows.update({"tour.editions": window(editions), "cp.events": window(events)})

    runtime = SimpleNamespace(closed={}, windows={}, sink=object(),
                              state=SimpleNamespace(week=SimpleNamespace(season_index=1)))
    close(["d1"], ["s"])
    reader = closed_seasons.ClosedSeasons()
    reader._refresh(runtime, 7)
    assert projected == [()] and not reader.rows
    close(["d1", "d2"], ["s", "t"])
    reader._refresh(runtime, 7)
    reader._refresh(runtime, 7)
    assert [ids for ids in projected if ids] == [("two",)]
    # Another writer discards what was read before; a second closing of one Edition is refused.
    reader._refresh(runtime, 8)
    assert [ids for ids in projected if ids] == [("two",), ("two",)]
    close(["d1", "d2", "d3"], ["s", "t", "u"])
    with pytest.raises(G2IntegrityError, match="Duplicate closed Edition"):
        reader._refresh(runtime, 8)
    with pytest.raises(G2IntegrityError, match="Duplicate closed Edition"):
        reader._refresh(runtime, 8)
