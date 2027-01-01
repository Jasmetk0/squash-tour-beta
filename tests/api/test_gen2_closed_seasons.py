"""Closed Editions on demand: the same evidence as a full inspection, read only when opened."""

import gc
import json
import sqlite3
from contextlib import closing
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.experiment_gen2 import closed_seasons, inspection_workers
from beta_engine.experiment_gen2.ledger import (
    GENESIS,
    G2ConflictError,
    G2IntegrityError,
)
from beta_engine.experiment_gen2.runtime_l5 import acc_fold
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_native_portfolio_cross_week import cross_document
from tests.api.test_gen2_native_qmain_season_campaign import (
    GROUPS,
    _advance_to,
    _approve_pair,
    _campaign_root,
    _play_and_confirm_pair,
    _position,
)
from tests.support.gen2_http import call, run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario


def _history(tour, expected=200, **selection):
    query = "&".join(f"{key}={value}" for key, value in selection.items())
    return call("GET", f"{tour.url}/closed-history?{query}", expected)


def _merged(*parts):
    rows = {}
    for part in parts:
        for player, results in part.items():
            rows.setdefault(player, []).extend(results)
    return {player: sorted(items, key=lambda r: r["source_fingerprint"]) for player, items in rows.items()}


def _same_history(tour, view, full, *, position=()):
    """The overview and the opened seasons together are exactly the full inspection."""
    deferred = view["deferred_history"]
    parts = [_history(tour, season_index=row["season_index"]) for row in deferred["seasons"]]
    evidence = [part["edition_evidence"] for part in parts]
    assert {k: v for part in (*evidence, view["edition_evidence"]) for k, v in part.items()} == (
        full["edition_evidence"])
    assert _merged(*(part["contributions"] for part in parts), view["contributions"]) == _merged(
        full["contributions"])
    kept = view.keys() - {"edition_evidence", "contributions", "deferred_history", "state"}
    assert kept == full.keys() - {"edition_evidence", "contributions", "state"}
    state = dict(full["state"])
    assert deferred["receipts"] == len(state.pop("receipts"))
    assert deferred["earlier_rankings"] == len(state["rankings"]) - 1
    assert view["state"] == {**state, "rankings": state["rankings"][-1:]}
    assert {key for key in kept if view[key] != full[key]} == set(position)
    for part, row in zip(parts, deferred["seasons"], strict=True):
        assert part["editions"] == row["editions"]
        assert part["saved_head_revision_id"] == view["saved_head_revision_id"]
        assert part["draft_version"] == view["draft_version"]


def _damage(database, run, branch, chosen):
    """Break the chosen archived events in place."""
    from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store

    with closing(L5Store(database, run_id=run)) as store:
        head = store.branch_head(run, branch)
        part = store.get_json(store.read_header(run, *head)["summary"])["closed"]["cp.events"]
        events = ClosedSeq("cp.events", part["base"], part["pages"], part["tail"]).element_digests(store)
        damaged = [d for d in events if chosen(store.get_blob(d))]
        with store.db:
            for digest in damaged:
                store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"damaged", digest))
    return len(damaged)


def _close_week_in_this_process(career, monkeypatch):
    """Close and save the week with the switch on, and compare each adopted row with its strict decoding."""
    from fastapi.testclient import TestClient

    from beta_engine.api.gen2_admin import create_gen2_admin_app
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    with monkeypatch.context() as patch:
        patch.setenv(closed_seasons.FLAG, "1")
        app = create_gen2_admin_app(career.database, career.run, career.source)
        url = f"/admin/runs/{career.run}/branches/{career.source}/calendar-tour"
        with TestClient(app) as client:
            def send(method, path="", **body):
                response = client.request(method, url + path, **body)
                assert response.is_success, response.text
                return response.json()

            before = send("GET")
            runtime, history = app.state.gen2, app.state.edition_history
            assert before["edition_evidence"] and not history.rows
            command = {
                "action": "transition", "command_id": "close-in-process", "operator_label": "test",
                "audit_reason": "test", "expected_saved_head": runtime.head_id,
                "expected_checkpoint_fingerprint": runtime.cp_fp,
                "expected_tour_fingerprint": runtime.tour_fingerprint,
            }
            preview = send("POST", "/preview", json=command)
            send("POST", "/execute", json={"command": command, "explicit_confirmation": True,
                                           "expected_preview_fingerprint": preview["preview_fingerprint"]})
            send("GET")
            rows = dict(history.rows)
            assert rows.keys() == before["edition_evidence"].keys()  # nobody opened them
            send("POST", "/save", json={"expected_draft_version": runtime.draft_version,
                                        "expected_calendar_tour_fingerprint": runtime.tour_fingerprint})
            send("GET")
            assert history.rows == rows
            ids = {eid: history.catalog[eid][0] for eid in rows}
            assert client.portal.call(closed_seasons._project, runtime, ids, history.events) == rows
    return {eid: json.loads(text) for eid, (text, _) in rows.items()}


@pytest.mark.smoke
def test_closed_editions_are_read_when_opened_and_equal_the_full_history(tmp_path, monkeypatch):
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
    adopted = _close_week_in_this_process(career, monkeypatch)
    with career.serve() as tour:
        full = tour.view()
        assert _position(full) == (1, 6) and adopted == {eid: full["edition_evidence"][eid] for eid in recent}
        assert "deferred_history" not in full
        _history(tour, 404, season_index=0)

    monkeypatch.setenv(closed_seasons.FLAG, "1")
    with career.serve() as tour:
        # One Edition can be opened before any overview was read.
        detail = _history(tour, edition_id=old[1])
        assert detail["edition_evidence"] == {old[1]: full["edition_evidence"][old[1]]}
        view = tour.view()
        assert view["edition_evidence"] == {} and view["contributions"] == {}
        deferred = view["deferred_history"]
        assert not deferred["complete"] and [r["season_index"] for r in deferred["seasons"]] == [0, 1]
        assert [{e["edition_id"] for e in r["editions"]} for r in deferred["seasons"]] == [set(old), set(recent)]
        _same_history(tour, view, full)
        for query, status in (("", 422), ("season_index=0&edition_id=" + old[0], 422), ("season_index=-1", 422),
                              ("season_index=7", 404), ("edition_id=unknown", 404)):
            call("GET", f"{tour.url}/closed-history?{query}", status)

        # A Working Draft and its Save extend the same history.
        tour.step("transition", "on-demand-next-week")
        draft = tour.view()
        assert not draft["saved"] and draft["deferred_history"]["seasons"] == deferred["seasons"]
        assert _history(tour, edition_id=old[0])["draft_version"] == draft["draft_version"]
        later = tour.save()
        assert later["saved"] and later["deferred_history"] == draft["deferred_history"]

        # Back in the first season the later Editions do not exist.
        tour.restore(first["saved_head_revision_id"])
        restored = tour.view()
        assert _position(restored) == (0, 5)
        _same_history(tour, restored, first, position=("saved_head_revision_id", "draft_version"))
        _history(tour, 404, edition_id=recent[0])
        tour.restore(later["saved_head_revision_id"])

    # Damage in one season stops its own detail. The untouched season stays readable, and the
    # full inspection refuses as before.
    assert _damage(career.database, career.run, career.source, lambda text: f'"{old[0]}"' in text)
    with career.serve() as tour:
        assert tour.view()["deferred_history"] == deferred
        assert _history(tour, season_index=1)["edition_evidence"] == {
            eid: full["edition_evidence"][eid] for eid in recent}
        for _ in range(2):
            assert "does not inflate" in str(_history(tour, 409, edition_id=old[0]))
            _history(tour, 409, season_index=0)
    monkeypatch.delenv(closed_seasons.FLAG)
    with career.serve() as tour:
        call("GET", tour.url, 409)


@pytest.mark.smoke
def test_matches_held_in_the_active_window_do_not_read_the_whole_career(tmp_path, monkeypatch):
    """An Edition closes while an overlapping cross-week Edition keeps its events open."""
    scenario = NativeScenario(population=48)
    document = cross_document(RunCalendar.from_metadata(scenario.calendar))
    source, database = tmp_path / "source.json", tmp_path / "cross.sqlite"
    source.write_text(document.model_dump_json(), encoding="utf-8")
    args = ("create", database, "--edition-package", source, "--name", scenario.name,
            "--world", "official_fax_world", "--players", "48", "--seed", "802",
            "--year", "2030", "--weeks", "52", "--offset", "1", "--seasons", "2")
    preview = run_cli(*args)
    career = NativeCareer(database, run_cli(*args, "--confirm", preview["preview_fingerprint"]))
    ordinary = document.entities[0].source_entity_id
    with career.serve() as tour:
        for week in range(1, 9):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week + 1}")
            tour.save()
        for slot in range(1, 7):
            tour.step("next-slot", f"slot-{slot}")
            tour.save()
            if slot == 4:
                tour.step("confirm-result", "confirm-ordinary", edition_id=ordinary)
                tour.save()

    monkeypatch.setenv(closed_seasons.FLAG, "1")
    # A full scan would read these week records of the closed prefix. The Edition does not need them.
    assert _damage(career.database, career.run, career.source, lambda text: not text.startswith('{"accepted":'))
    with career.serve() as tour:
        tour.step("transition", "close-ordinary-and-hold-its-events")
        draft = tour.view()
        assert not draft["saved"] and draft["state"]["week"]["week"] == 10
        assert ordinary not in {row["edition"]["edition_id"] for row in draft["state"]["editions"]}
        assert ordinary not in draft["edition_evidence"]
        evidence = _history(tour, edition_id=ordinary)["edition_evidence"][ordinary]
        assert len(evidence["matches"]) == 6 and len(evidence["results"]) == 7
        saved = tour.save()
        assert saved["deferred_history"] == draft["deferred_history"]
        assert _history(tour, edition_id=ordinary)["edition_evidence"] == {ordinary: evidence}
    with career.serve() as tour:
        assert _history(tour, edition_id=ordinary)["edition_evidence"] == {ordinary: evidence}
        reopened = tour.view()
        assert reopened["edition_evidence"] == saved["edition_evidence"]
        assert reopened["deferred_history"] == saved["deferred_history"]
    monkeypatch.delenv(closed_seasons.FLAG)
    with career.serve() as tour:
        assert "does not inflate" in str(call("GET", tour.url, 409))


@pytest.mark.pr_critical
def test_only_the_private_application_list_is_left_out_of_a_command_response(monkeypatch):
    entry = {"portfolio": "p", "stage": "decide", "resolution": {"slot": 1},
             "portfolio_result": {"applications": [1, 2, 3], "changed": [2]}}
    preview = {"preview_fingerprint": "f", "impact": {"entry": entry, "target_week": 5}}
    result = {"action": "resolve-live-entry", "entry": entry}
    monkeypatch.delenv(closed_seasons.FLAG, raising=False)
    assert closed_seasons.brief_command(preview) is preview
    monkeypatch.setenv(closed_seasons.FLAG, "1")
    brief = {"portfolio": "p", "stage": "decide", "deferred": {"applications": 3, "changed": 1}}
    assert closed_seasons.brief_command(preview) == {**preview, "impact": {"entry": brief, "target_week": 5}}
    assert closed_seasons.brief_command(result) == {**result, "entry": brief}
    assert "portfolio_result" in entry  # the runtime keeps its complete result
    week = {"target_week": {"week": 3}, "week": 2, "ranking": {"rows": [1, 2]}, "lifecycle": {"players": []},
            "health_states": [], "sporting": {}, "ages": []}
    assert closed_seasons.brief_command({"impact": week}) == {
        "impact": {"target_week": {"week": 3}, "week": 2, "deferred": {"ranking_rows": 2}}}
    for other in ({"entry": None}, {"impact": {"slot": 1}}, {"entry": {"stage": "draw"}}, "text"):
        assert closed_seasons.brief_command(other) is other or closed_seasons.brief_command(other) == other


@pytest.mark.pr_critical
def test_managed_admin_serves_closed_history_only_with_the_switch(monkeypatch):
    from beta_engine.api import gen2_managed_admin as managed

    assert managed.READ_TOUR.fullmatch(managed.CLOSED_HISTORY)
    assert not managed.WRITE_TOUR.fullmatch(managed.CLOSED_HISTORY)
    assert not managed._REVIEWED_FAX_ROUTES.fullmatch(managed.CLOSED_HISTORY)
    for value, expected in ((None, False), ("0", False), ("1", True)):
        monkeypatch.delenv(closed_seasons.FLAG, raising=False)
        if value is not None:
            monkeypatch.setenv(closed_seasons.FLAG, value)
        assert closed_seasons.enabled() is expected


@pytest.mark.pr_critical
def test_another_writer_and_a_failed_read_never_leave_old_rows(tmp_path, monkeypatch):
    reader = closed_seasons.ClosedSeasons()
    path = tmp_path / "probe.db"
    with closing(sqlite3.connect(path)) as db, closing(sqlite3.connect(path)) as other:
        db.execute("CREATE TABLE probe (id INTEGER)")
        db.commit()
        part = SimpleNamespace(base=1, element_digests=lambda _: ["d"])
        window = SimpleNamespace(base=1, acc=acc_fold(GENESIS, ["d"]))
        runtime = SimpleNamespace(
            store=SimpleNamespace(db=db), sink=object(), _check_head=lambda: None,
            closed={"tour.editions": part, "cp.events": part},
            windows={"tour.editions": window, "cp.events": window},
            run_id="run", pointer_id="branch", head_id="head", draft_version=0, cp_fp="c", tour_fingerprint="t",
            state=SimpleNamespace(week=SimpleNamespace(season_index=3), rankings=[SimpleNamespace(rows=())]),
        )
        row = {"edition": {"edition_id": "cup", "name": "Cup", "week": {"season_index": 0, "week": 1}}}
        monkeypatch.setattr(closed_seasons, "_read", lambda *_: json.dumps(row))
        reads, during = [], []

        def project(_, ids, events):
            for action in during:
                action()
            reads.append(tuple(ids))
            return {eid: ('{"matches":[],"results":[]}', ()) for eid in ids}

        def write():
            with other:
                other.execute("INSERT INTO probe VALUES (1)")

        def fail():
            raise G2IntegrityError("damaged")

        monkeypatch.setattr(closed_seasons, "_project", project)
        assert reader.detail(runtime, edition_id="cup")["edition_evidence"].keys() == {"cup"}
        reader.detail(runtime, season_index=0)
        assert [ids for ids in reads if ids] == [("cup",)]
        write()  # A foreign commit between two reads discards the verified row.
        during.append(write)  # Another one during the read refuses its answer.
        with pytest.raises(G2ConflictError, match="changed"):
            reader.detail(runtime, edition_id="cup")
        during[:] = [fail]
        with pytest.raises(G2IntegrityError):
            reader.detail(runtime, edition_id="cup")
        assert not reader.rows
        during.clear()
        assert reader.detail(runtime, edition_id="cup")
        db.execute("INSERT INTO probe VALUES (2)")
        with pytest.raises(G2ConflictError, match="uncommitted"):
            reader.detail(runtime, edition_id="cup")


@pytest.mark.pr_critical
def test_a_saved_history_page_shares_the_evidence_of_the_open_career_under_its_rules(tmp_path, monkeypatch):
    path = tmp_path / "probe.db"
    with closing(sqlite3.connect(path)) as db, closing(sqlite3.connect(path)) as other:
        db.execute("CREATE TABLE probe (id INTEGER)")
        db.commit()
        part = SimpleNamespace(base=1, element_digests=lambda _: ["d"])
        window = SimpleNamespace(base=1, acc=acc_fold(GENESIS, ["d"]))
        career = SimpleNamespace(
            store=SimpleNamespace(db=db), sink=object(), _check_head=lambda: None,
            closed={"tour.editions": part, "cp.events": part}, windows={"tour.editions": window, "cp.events": window},
            _segment_element=lambda name, key: {"elements": ["d"]} if key == "ed:cup" else None,
        )
        older = SimpleNamespace(**vars(career))
        row = {"edition": {"edition_id": "cup", "name": "Cup", "week": {"season_index": 0, "week": 1}}}
        monkeypatch.setattr(closed_seasons, "_read", lambda *_: json.dumps(row))
        reads = []

        def project(runtime, ids, events):
            if ids:
                reads.append("older" if runtime is older else "career")
            return {eid: (json.dumps({"matches": [], "read": len(reads)}), ()) for eid in ids}

        monkeypatch.setattr(closed_seasons, "_project", project)
        read = lambda runtime=career: closed_seasons.closed_edition(runtime, "cup")["read"]
        assert [read(), read()] == [1, 2]  # nothing is kept before the Admin has its own cache

        reader = closed_seasons.ClosedSeasons()
        reader._refresh(career, db.execute("PRAGMA data_version").fetchone()[0])
        assert [read(), read()] == [3, 3]
        assert reader.evidence(career, "unknown") is None
        with pytest.raises(G2IntegrityError, match="no authenticated result"):
            closed_seasons.closed_edition(career, "unknown")
        with reader.append_scope(career), db:  # a Save of this Admin
            db.execute("INSERT INTO probe VALUES (1)")
        assert read() == 3
        closed_seasons.closed_edition(career, "cup")["read"] = "changed by a page"
        assert read() == 3
        assert [read(older), read(older)] == [4, 5]  # an older revision reads its own archive

        def refresh():
            reader._refresh(career, db.execute("PRAGMA data_version").fetchone()[0])

        with db:  # any other write of this process
            db.execute("INSERT INTO probe VALUES (2)")
        assert [read(), read()] == [6, 7]  # until the next overview each page reads its own Edition
        refresh()
        assert [read(), read()] == [8, 8]
        with other:  # a write of another one
            other.execute("INSERT INTO probe VALUES (3)")
        assert [read(), read()] == [9, 10]
        refresh()
        assert [read(), read()] == [11, 11]
        del reader, refresh  # a Restore replaces the cache of the Admin
        gc.collect()
        assert [read(), read()] == [12, 13]
        assert set(reads) == {"older", "career"}


@pytest.mark.pr_critical
def test_an_edition_closed_by_this_career_keeps_the_projection_of_its_last_overview(monkeypatch):
    from beta_engine.experiment_gen2 import edition_inspection as history

    def authority(eid, *, confirmed=True, digest=None):
        return SimpleNamespace(edition=SimpleNamespace(edition_id=eid), result_confirmed=confirmed,
                               digest=digest or "digest-of-" + eid)

    def row(eid):
        return json.dumps({"edition": {"edition_id": eid, "name": eid, "week": {"season_index": 0, "week": 3}}})

    monkeypatch.setattr(closed_seasons, "_read", lambda _, digest: row(digest.removeprefix("digest-of-")))
    read = []

    def project(_, ids, events):
        read.extend(ids)
        return {eid: (json.dumps({"from": "archive"}), ("archive",)) for eid in ids}

    monkeypatch.setattr(closed_seasons, "_project", project)
    runtime = SimpleNamespace(closed={}, windows={}, sink=object(), digest_of=lambda item: item.digest)

    def close(*editions):
        for name, digests in (("tour.editions", ["digest-of-" + eid for eid in editions]), ("cp.events", ["s"])):
            runtime.closed[name] = SimpleNamespace(base=len(digests), element_digests=lambda _, d=digests: list(d))
            runtime.windows[name] = SimpleNamespace(base=len(digests), acc=history.acc_fold(GENESIS, digests))

    def shown(eid):
        reader._load(runtime, [eid])
        return json.loads(reader.rows[eid][0])["from"], reader.rows[eid][1]

    live = {"from": "live"}, ("live",)
    archive, reader = ("archive", ("archive",)), closed_seasons.ClosedSeasons()
    close("one")
    reader.offer(authority("one"), live)
    reader._refresh(runtime, 7)
    assert shown("one") == archive  # the first catalogue of a career trusts no earlier overview

    close("one", "two", "three", "four", "five")
    reader.offer(authority("two"), live)
    reader.offer(authority("three", digest="another"), live)
    reader.offer(authority("four", confirmed=False), live)
    reader.offer(authority("deleted"), live)
    reader.offer(authority("one"), live)
    reader._refresh(runtime, 7)
    assert shown("two") == ("live", ("live",)) and set(reader.rows) == {"one", "two"}
    assert [shown(eid) for eid in ("one", "three", "four", "five")] == [archive] * 4
    assert read == ["one", "three", "four", "five"] and not reader.offered

    close("one", "two", "three", "four", "five", "six")
    reader.offer(authority("six"), live)
    reader._refresh(runtime, 8)  # another writer
    assert not reader.rows and shown("six") == shown("two") == archive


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
    return SimpleNamespace(closed={"cp.events": closed}, sink=sink, cp=SimpleNamespace(events=())), events


@pytest.mark.pr_critical
def test_saved_parts_are_built_once_per_source_and_never_after_a_foreign_write(tmp_path, monkeypatch):
    from beta_engine.experiment_gen2.l5store import L5Store

    with closing(L5Store(tmp_path / "case.db", create=True)) as store:
        runtime = SimpleNamespace(store=store, run_id="run", pointer_id="branch", week=1, saved_parts=None,
                                  head_id="head-1", head_root="root-1")
        built = []

        def build(current):
            assert current is runtime
            built.append(current.week)
            return {"entries": len(built)}

        def read(name="entries"):
            before = len(built)
            value = closed_seasons.saved_part(runtime, name, build, lambda current: current.week)
            return value["entries"], len(built) - before

        monkeypatch.delenv(closed_seasons.FLAG, raising=False)
        assert [read(), read()] == [(1, 1), (2, 1)] and runtime.saved_parts is None
        monkeypatch.setenv(closed_seasons.FLAG, "1")
        assert [read(), read(), read("attention"), read()] == [(3, 1), (3, 0), (4, 1), (3, 0)]
        store.put_blob("an unsaved step of this very career")
        assert read() == (3, 0)
        runtime.head_id, runtime.head_root = "head-2", "root-2"
        assert read() == (3, 0)  # a Save that changed nothing these parts are read from
        runtime.week = 2
        assert read() == (3, 0)  # an unsaved transition only moved Saved rows into the archive
        runtime.head_id, runtime.head_root = "head-3", "root-3"
        assert [read(), read()] == [(5, 1), (5, 0)]
        runtime.head_root = "root-4"
        runtime.week = 3
        assert [read(), read()] == [(6, 1), (6, 0)]
        with closing(L5Store(store.path)) as writer:
            writer.put_blob("foreign")
        assert [read(), read()] == [(7, 1), (7, 0)]
        runtime.pointer_id = "fork"

        def damaged(_):
            raise G2IntegrityError("damaged")

        for _ in range(2):  # a failure is never remembered
            with pytest.raises(G2IntegrityError):
                closed_seasons.saved_part(runtime, "entries", damaged, lambda current: current.week)


@pytest.mark.pr_critical
def test_live_evidence_is_projected_again_for_any_change_but_the_confirmation(monkeypatch):
    from pydantic import BaseModel

    from beta_engine.application import calendar_tour_evidence as tour_evidence

    class Edition(BaseModel, frozen=True):
        edition_id: str

    class Authority(BaseModel, frozen=True):
        edition: Edition
        tournament_fingerprint: str
        result_confirmed: bool = False

    class Event(BaseModel, frozen=True):
        matches: tuple[str, ...]

    projected = []

    def project(authority, event, slots):
        projected.append(authority.edition.edition_id)
        return {"matches": list(event.matches), "slots": len(slots)}, (authority.tournament_fingerprint,)

    monkeypatch.setattr(tour_evidence, "project_edition", project)
    live = tour_evidence.LiveEvidence()
    cup = Authority(edition=Edition(edition_id="cup"), tournament_fingerprint="a")
    other = Authority(edition=Edition(edition_id="other"), tournament_fingerprint="b")
    event, slots = Event(matches=("m1", "m2")), [object(), object()]

    def overview(*shown):
        projected.clear()
        rows = [live.project(authority, played, row_slots) for authority, played, row_slots in shown]
        live.finish()
        return rows, list(projected)

    first, fresh = overview((cup, event, slots), (other, event, slots))
    assert fresh == ["cup", "other"] and first[0] == project(cup, event, slots)
    confirmed = cup.model_copy(update={"result_confirmed": True})
    # A new instance of the same event, a later slot and the confirmation change nothing.
    assert overview((confirmed, Event(matches=("m1", "m2")), (*slots, object())), (other, event, slots)) == (first, [])
    for changed in ((cup.model_copy(update={"tournament_fingerprint": "c"}), event, slots),
                    (cup, Event(matches=("m1", "m3")), slots), (cup, event, slots[:1]), (cup, event, [object(), slots[1]])):
        overview((cup, event, slots))
        assert overview(changed)[1] == ["cup"]
    # An Edition that left the live Tour is not kept.
    overview((cup, event, slots))
    assert overview((other, event, slots))[1] == ["other"] and overview((cup, event, slots))[1] == ["cup"]

    # Its owner is told once, with the last authority that was shown.
    released = []
    live = tour_evidence.LiveEvidence(lambda *closed: released.append(closed))
    overview((cup, event, slots), (other, event, slots))
    overview((confirmed, event, slots), (other, event, slots))
    assert not released
    overview((other, event, slots))
    overview((other, event, slots))
    assert released == [(confirmed, first[0])]

    # What was prepared before the confirmation counts once, for the same content and the next overview only.
    from types import SimpleNamespace

    def ahead(authority=cup, played=event):
        checkpoint = SimpleNamespace(events=slots, tournaments_for=lambda ids: [
            named(played, eid) for eid in sorted(ids)])
        live.prepare(SimpleNamespace(editions=[authority, other]), checkpoint)
        prepared = list(projected)
        projected.clear()
        return prepared

    fingerprints = {"cup": "a", "other": "b"}  # of the complete current events

    class Named(Event, frozen=True):
        tournament_id: str

        @property
        def fingerprint(self):
            return fingerprints[self.tournament_id]

    def named(played, eid):
        return Named(matches=played.matches, tournament_id=eid)

    def page(*shown):
        rows = [live.project(*row) for row in shown]
        live.finish()
        calculated, projected[:] = list(projected), []
        return rows, calculated

    live, cup_event, other_event = tour_evidence.LiveEvidence(released.append), named(event, "cup"), named(event, "other")
    projected.clear()
    page((other, other_event, slots))
    assert ahead() == ["cup"]  # the other one has been shown already
    assert page((confirmed, cup_event, (*slots, object())), (other, other_event, slots)) == (first, [])
    assert page((confirmed, cup_event, slots), (other, other_event, slots))[1] == []  # and is now known
    for changed in ((cup.model_copy(update={"tournament_fingerprint": "c"}), cup_event, slots),
                    (cup, named(Event(matches=("m1", "m3")), "cup"), slots), (cup, cup_event, [object(), slots[1]])):
        live = tour_evidence.LiveEvidence(lambda *closed: released.append(closed))
        released.clear()
        assert ahead() == ["cup", "other"] and page(changed)[1] == ["cup"]
        assert page(changed, (other, other_event, slots))[1] == ["other"]  # forgotten, as nobody confirmed it
        assert not released

    # The first overview still notices a match that changed in memory, and another review forgets it all.
    live = tour_evidence.LiveEvidence()
    ahead()
    fingerprints["cup"] = "changed"
    assert page((cup, cup_event, slots), (other, other_event, slots))[1] == ["cup"]
    fingerprints["cup"], live = "a", tour_evidence.LiveEvidence()
    ahead()
    live.forget()
    assert page((cup, cup_event, slots), (other, other_event, slots))[1] == ["cup", "other"]


@pytest.mark.pr_critical
def test_one_edition_in_the_window_never_reads_the_others(monkeypatch):
    """Each tournament of the window costs a fingerprint of all its matches, so only the wanted one is asked for."""
    from beta_engine.api import gen2_managed_history

    class Checkpoint:
        events = ()

        @property
        def tournaments(self):
            raise AssertionError("every tournament of the window was read")

        def tournaments_for(self, ids):
            asked.append(set(ids))
            return tuple(SimpleNamespace(tournament_id=eid) for eid in ids)

    asked, shown = [], []
    runtime = SimpleNamespace(
        cp=Checkpoint(), sink=SimpleNamespace(store=None),
        history_edition=lambda eid: SimpleNamespace(result_confirmed=True))
    projection = SimpleNamespace(
        rows={}, add=lambda events, slots: shown.extend(event.tournament_id for event in events), join_split=lambda: None)
    monkeypatch.setattr(closed_seasons, "_Projection", lambda *_: projection)
    for module in (closed_seasons, gen2_managed_history):
        monkeypatch.setattr(module, "configured_writer", lambda store: None)
    monkeypatch.setattr(gen2_managed_history, "project_edition", lambda authority, event, slots: (event.tournament_id, ()))

    closed_seasons._window_rows(runtime, {"wanted": "digest"})
    assert shown == ["wanted"] and gen2_managed_history._read_played(runtime, "wanted") == "wanted"
    assert asked == [{"wanted"}, {"wanted"}]


def test_segment_keys_select_and_never_replace_the_complete_check(monkeypatch):
    # The names of this history stand for no stored Edition, which a sealed page would read first.
    monkeypatch.delenv("SQUASH_GEN2_SEALED_MATCHES", raising=False)
    week, slot = '{"week":1}', '{"accepted":[],"scheduled":["%s"]}'
    texts = {"w1": week, "a": slot % "cup", "b": slot % "cup-b", "w2": '{"week":2}', "c": slot % "other"}
    segments = [(("w1", "a", "b"), ("cmd:1", "match:cup:main:R1-N1", "match:cup-b:R1-N1")),
                (("w2", "c"), ("match:other:R1-N1",))]
    runtime, events = _runtime(segments, texts)
    scanned = []

    names = {text: name for name, text in texts.items()}

    monkeypatch.setattr(closed_seasons, "_decode_event", lambda text, roster: names[text])

    def scan(projection, items, *, load):
        scanned.append(tuple(load(runtime, text, None) for text in items))
        projection.rows = {eid: (eid, ()) for eid in projection.ids if eid != "lost"}

    monkeypatch.setattr(closed_seasons, "_event", lambda _, digest: None)
    monkeypatch.setattr(closed_seasons, "_scan", scan)
    monkeypatch.setattr(closed_seasons, "read_all",
                        lambda sink, digests, raw=False: (
                            sink.get_blob(d).encode() if raw else sink.get_blob(d) for d in digests))
    monkeypatch.setattr(inspection_workers, "segment_rows", lambda *_: None)
    full = []

    def tail(_, authorities, evs):
        full.append((authorities, evs))
        return {"lost": ("found by the full scan", ())}

    monkeypatch.setattr(closed_seasons, "_project_tail", tail)
    held = {}
    monkeypatch.setattr(closed_seasons, "_window_rows",
                        lambda _, ids: {eid: row for eid, row in held.items() if eid in ids})
    # Only the slot that names the Edition is decoded; a similar name does not match.
    assert closed_seasons._project(runtime, {"cup": "x"}, events) == {"cup": ("cup", ())}
    assert scanned.pop() == ("w1", "a") and not full
    # A whole segment needs no selection inside it.
    assert list(closed_seasons._project(runtime, {"cup-b": "y", "cup": "x"}, events)) == ["cup-b", "cup"]
    assert scanned.pop() == ("w1", "a", "b") and not full
    # Evidence held in the active window needs no archived event at all.
    held["lost"] = ("window", ())
    assert closed_seasons._project(runtime, {"lost": "z"}, events) == held and not scanned and not full
    held.clear()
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
        week = {"season_index": season, "week": 3}
        return json.dumps({"edition": {"edition_id": eid, "name": eid, "week": week}})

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

    runtime = SimpleNamespace(closed={}, windows={}, sink=object())
    close(["d1"], ["s"])
    reader = closed_seasons.ClosedSeasons()
    reader._refresh(runtime, 7)
    assert not projected and list(reader.catalog) == ["one"]  # an overview reads no match at all
    reader._load(runtime, ["one"])
    close(["d1", "d2"], ["s", "t"])
    reader._refresh(runtime, 7)
    assert list(reader.catalog) == ["one", "two"]
    reader._load(runtime, ["one", "two"])
    assert projected == [("one",), ("two",)]
    # Another writer discards what was read before; a second closing of one Edition is refused.
    reader._refresh(runtime, 8)
    assert not reader.rows
    close(["d1", "d2", "d3"], ["s", "t", "u"])
    with pytest.raises(G2IntegrityError, match="Duplicate closed Edition"):
        reader._refresh(runtime, 8)
    with pytest.raises(G2IntegrityError, match="Duplicate closed Edition"):
        reader._refresh(runtime, 8)
