"""Saved page caches must still detect a damaged archive row under unchanged SQLite counters."""

import json
import weakref
from contextlib import closing
from dataclasses import replace

import pytest

from beta_engine.api.gen2_managed_history import saved_sport_history
from beta_engine.api.gen2_managed_viewer import viewer_entries
from beta_engine.application.calendar_tour_contracts import CalendarTourCommand
from beta_engine.domain.tournaments.calendar_tour import CalendarEditionAuthority
from beta_engine.experiment_gen2 import closed_seasons, saved_reader
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.portable.runtime_env import configured_l5_verification_env
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from beta_engine.experiment_gen2.saved_seasons import SavedSeasons
from tests.api.test_gen2_managed_auto_runner import invoke
from tests.api.test_gen2_saved_seasons import NAME, _appended, _head
from tests.support.gen2_managed import call, create, route
from tests.support.gen2_portable_support import backup_sqlite, make_managed_registry, serve_app_inprocess

EDITION = "synthetic-portfolio-a"


def _fault(store, digest):
    """Simulate a bad physical read, including batch queries, without changing any stored data."""
    db = store.db
    before = db.total_changes, db.execute("PRAGMA data_version").fetchone()
    assert store.get_blob(digest)
    db.create_function("broken_digest", 0, lambda: digest, deterministic=True)
    db.execute(
        "CREATE TEMP VIEW l5_blobs AS SELECT digest, "
        "CASE WHEN digest=broken_digest() THEN x'00' ELSE body END AS body FROM main.l5_blobs"
    )
    assert before == (db.total_changes, db.execute("PRAGMA data_version").fetchone())
    with pytest.raises(G2IntegrityError):
        store.get_blob(digest)


@pytest.fixture(scope="module")
def _portfolio(tmp_path_factory):
    """One real Managed W52 campaign with two closed Editions. Each reader uses a private backup."""
    root = tmp_path_factory.mktemp("proofs") / "managed"
    with serve_app_inprocess(root) as (_, client, _):
        run = create(client, "Archived row proofs", "synthetic-w52-entry-portfolio-v1", "proofs")
        initial = call(client, "GET", route(run, "calendar-tour"), 200).json()
        result = invoke(client.base_url, run, initial["saved_head_revision_id"], budget=40, target=9,
                        flags=("--execute-reviewed", "--confirm-results"))
        assert result["reason"] == "target_reached"
    return make_managed_registry(root).open(run["run_id"], run["branch_id"])


@pytest.fixture
def _opened(_portfolio, tmp_path, monkeypatch):
    monkeypatch.setenv(saved_reader.FLAG, "1")
    monkeypatch.setenv(closed_seasons.FLAG, "1")
    path = backup_sqlite(_portfolio.path, tmp_path / "career.sqlite")
    run, branch = _portfolio.sporting_run_id, _portfolio.run.branch_id
    with (configured_l5_verification_env(), closing(L5Store(path, run_id=run)) as store,
          closing(L5Runtime.open(store, run, branch, semantic=True)) as runtime):
        yield replace(_portfolio, path=path, file_identity=store.file_identity, career=runtime)


@pytest.mark.smoke
@pytest.mark.parametrize("surface", ["admin", "viewer"])
def test_warm_entry_list_still_proves_the_closed_decision(_opened, surface):
    runtime = _opened.career

    def page():
        if surface == "viewer":
            return viewer_entries(_opened, revision_id=runtime.head_id)["rows"]
        return saved_sport_history(runtime, runtime.head_id, kind="entry-editions")["rows"]

    first = page()
    assert [(row["edition_id"], row["week"], row["slot"]) for row in first if row["edition_id"] == EDITION] == [
        (EDITION, 5, 2)
    ]
    assert page() == first
    receipts = runtime.closed["tour.receipts"].element_digests(runtime.store)
    (digest,) = [d for d in receipts if runtime.store.get_json(d)["command_id"] == "native-portfolio:decide:4:2"]
    _fault(runtime.store, digest)
    with pytest.raises(G2IntegrityError):
        page()


def _slot(runtime, reader, matches):
    (digest,) = [
        d for d in reader.events
        if any(m["match_id"] == matches[0]["match_id"] for m in runtime.store.get_json(d).get("accepted", ()))
    ]
    return digest


@pytest.mark.smoke
@pytest.mark.parametrize("damage", ["slot", "authority"])
def test_first_saved_match_page_still_proves_the_archive_after_an_admin_detail(_opened, damage):
    runtime = _opened.career
    reader = closed_seasons.ClosedSeasons()
    reader.attach(runtime, {"edition_evidence": {}})
    detail = reader.detail(runtime, edition_id=EDITION)
    matches = detail["edition_evidence"][EDITION]["matches"]
    assert len(matches) == 6 and not runtime.shown_facts
    digest = _slot(runtime, reader, matches) if damage == "slot" else reader.catalog[EDITION][0]
    _fault(runtime.store, digest)
    with pytest.raises(G2IntegrityError):
        saved_sport_history(runtime, runtime.head_id, kind="matches", edition_id=EDITION)


@pytest.mark.pr_critical
@pytest.mark.parametrize("route", ["edition", "season"])
def test_first_admin_detail_after_a_saved_match_page_proves_its_own_inputs(_opened, route):
    runtime = _opened.career
    reader = closed_seasons.ClosedSeasons()
    reader.attach(runtime, {"edition_evidence": {}})
    if route == "season":
        for eid in reader.catalog:
            if eid != EDITION:
                saved_sport_history(runtime, runtime.head_id, kind="matches", edition_id=eid)
    matches = saved_sport_history(runtime, runtime.head_id, kind="matches", edition_id=EDITION)["rows"]
    assert len(matches) == 6
    digest = _slot(runtime, reader, matches)
    _fault(runtime.store, digest)
    selection = {"edition_id": EDITION} if route == "edition" else {"season_index": 0}
    with pytest.raises(G2IntegrityError):
        reader.detail(runtime, **selection)
    assert runtime.store.read_trace is None
    runtime.store.db.execute("DROP VIEW temp.l5_blobs")
    assert len(reader.detail(runtime, **selection)["edition_evidence"][EDITION]["matches"]) == 6


@pytest.mark.pr_critical
def test_saved_page_does_not_read_an_unrelated_edition_before_the_next_overview(_opened):
    runtime = _opened.career
    reader = closed_seasons.ClosedSeasons()
    # Same connection and source, but the Admin has not yet seen the newly closed Editions.
    version = runtime.store.db.execute("PRAGMA data_version").fetchone()[0]
    reader.install(runtime, version, (), (), {})
    runtime.closed_history = weakref.ref(reader)
    first, second = runtime.closed["tour.editions"].element_digests(runtime.store)
    eid = runtime.store.get_json(first)["edition"]["edition_id"]
    _fault(runtime.store, second)
    matches = saved_sport_history(runtime, runtime.head_id, kind="matches", edition_id=eid)["rows"]
    assert matches and not reader.catalog
    with pytest.raises(G2IntegrityError):
        reader.attach(runtime, {"edition_evidence": {}})


@pytest.mark.pr_critical
def test_first_detail_after_live_adoption_must_read_the_saved_slot(_opened):
    runtime = _opened.career
    reader = closed_seasons.ClosedSeasons()
    # Recreate the last live offer, with the exact authority and results of this career.
    digest = closed_seasons._saved_authority(runtime, EDITION)
    authority = CalendarEditionAuthority.model_validate_json(runtime.store.get_blob(digest))
    events = closed_seasons._directory(runtime, "cp.events")
    text, results = closed_seasons._project(runtime, {EDITION: digest}, events)[EDITION]
    live = json.loads(text)
    version = runtime.store.db.execute("PRAGMA data_version").fetchone()[0]
    reader.install(runtime, version, (), (), {})
    reader.offer(authority, (live, results))
    reader.attach(runtime, {"edition_evidence": {}})
    assert reader.rows[EDITION] == (text, results)
    _fault(runtime.store, _slot(runtime, reader, live["matches"]))
    for selection in ({"edition_id": EDITION}, {"season_index": authority.edition.week.season_index}):
        with pytest.raises(G2IntegrityError):
            reader.detail(runtime, **selection)
    assert runtime.store.read_trace is None
    runtime.store.db.execute("DROP VIEW temp.l5_blobs")
    assert reader.detail(runtime, edition_id=EDITION)["edition_evidence"] == {EDITION: live}


def _close_in_draft(runtime, reader):
    """Reopen the last pre-close revision and Execute without offering a live projection."""
    chain = runtime.store.authenticated_lineage(
        runtime.run_id, runtime.pointer_id, expected_head=(runtime.head_id, runtime.head_root)
    )
    target = next(rid for rid, _, header in chain
                  if not runtime.store.get_json(header["summary"])["closed"]["tour.editions"]["base"])
    runtime.restore(target, "before-close")
    assert runtime.state.week.week == 9
    command = CalendarTourCommand(
        action="transition", command_id="close-in-draft", operator_label="Admin", audit_reason="row proof",
        expected_saved_head=runtime.head_id, expected_checkpoint_fingerprint=runtime.cp_fp,
        expected_tour_fingerprint=runtime.tour_fingerprint,
    )
    preview = runtime.preview_payload(command)
    with reader.append_scope(runtime):
        runtime.execute({"command": preview["command"], "explicit_confirmation": True,
                         "expected_preview_fingerprint": preview["preview_fingerprint"]})
    assert runtime.pending and runtime.sink.pending


@pytest.mark.pr_critical
@pytest.mark.parametrize("selection", [{"edition_id": EDITION}, {"season_index": 0}], ids=["edition", "season"])
def test_first_persisted_detail_after_draft_must_prove_the_archive(_opened, selection):
    runtime = _opened.career
    reader = closed_seasons.ClosedSeasons()
    _close_in_draft(runtime, reader)
    draft = reader.detail(runtime, **selection)["edition_evidence"]
    assert len(draft[EDITION]["matches"]) == 6
    with reader.append_scope(runtime):
        runtime.save("after-close")
    assert not runtime.pending and not runtime.sink.pending
    digest = _slot(runtime, reader, draft[EDITION]["matches"])
    _fault(runtime.store, digest)
    for _ in range(2):
        with pytest.raises(G2IntegrityError):
            reader.detail(runtime, **selection)
    assert runtime.store.read_trace is None
    runtime.store.db.execute("DROP VIEW temp.l5_blobs")
    result = reader.detail(runtime, **selection)
    assert result["saved_head_revision_id"] == "after-close"
    assert result["edition_evidence"] == draft


@pytest.mark.pr_critical
@pytest.mark.parametrize("surface", ["saved", "edition", "season"])
@pytest.mark.parametrize("damage", ["slot", "authority", "tour.editions", "cp.events"])
def test_repeated_detail_rechecks_the_archived_inputs(_opened, surface, damage):
    runtime = _opened.career
    reader = closed_seasons.ClosedSeasons()
    reader.attach(runtime, {"edition_evidence": {}})

    def page():
        if surface == "saved":
            return saved_sport_history(runtime, runtime.head_id, kind="matches", edition_id=EDITION)["rows"]
        selection = {"edition_id": EDITION} if surface == "edition" else {"season_index": 0}
        return reader.detail(runtime, **selection)["edition_evidence"][EDITION]["matches"]

    expected = page()
    assert len(expected) == 6 and page() == expected
    if damage == "slot":
        digest = _slot(runtime, reader, expected)
    elif damage == "authority":
        digest = reader.catalog[EDITION][0]
    else:
        digest = runtime.closed[damage].segments(runtime.store)[0]
    _fault(runtime.store, digest)
    for _ in range(2):
        with pytest.raises(G2IntegrityError):
            page()
    assert runtime.store.read_trace is None
    runtime.store.db.execute("DROP VIEW temp.l5_blobs")
    assert page() == expected


@pytest.mark.pr_critical
def test_a_season_can_use_workers_without_lending_its_other_inputs_to_one_edition(_opened, monkeypatch):
    runtime = _opened.career
    reader = closed_seasons.ClosedSeasons()
    reader.attach(runtime, {"edition_evidence": {}})
    first, second = reader.catalog
    traced = []
    project = closed_seasons._project

    def observe(career, ids, events):
        traced.append((tuple(ids), career.store.read_trace is not None))
        return project(career, ids, events)

    monkeypatch.setattr(closed_seasons, "_project", observe)
    detail = reader.detail(runtime, edition_id=first)
    season = reader.detail(runtime, season_index=0)
    assert season["edition_evidence"][first] == detail["edition_evidence"][first]
    assert traced == [((first,), True), ((first, second), False)]
    _fault(runtime.store, reader.catalog[second][0])
    assert reader.detail(runtime, edition_id=first) == detail
    with pytest.raises(G2IntegrityError):
        reader.detail(runtime, season_index=0)
    with pytest.raises(G2IntegrityError):
        reader.detail(runtime, edition_id=second)
    assert reader.detail(runtime, edition_id=first) == detail
    assert runtime.store.read_trace is None


@pytest.mark.pr_critical
def test_carried_season_still_proves_the_transition_on_the_new_head(tmp_path):
    with closing(L5Store(tmp_path / "saved.sqlite", create=True)) as store:
        runtime = _head(store, "saved", 5)
        reader = SavedSeasons()
        assert reader.project(runtime, ()) == (0, 1)
        digest = runtime.closed[NAME].element_digests(store)[1]
        assert store.get_json(digest)["public_event"]["kind"] == "season_transition_completed"
        _appended(reader, runtime, lambda: _head(store, "next", 7))
        _fault(store, digest)
        with pytest.raises(G2IntegrityError):
            reader.project(runtime, ())
