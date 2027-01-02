"""Saved page caches must still detect a damaged archive row under unchanged SQLite counters."""

import json
import weakref
from contextlib import closing
from dataclasses import replace
from types import SimpleNamespace

import pytest

from beta_engine.api.gen2_managed_history import saved_sport_history
from beta_engine.api.gen2_managed_viewer import viewer_entries
from beta_engine.api.gen2_managed_viewer_results import viewer_edition_scores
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


def _restore_before_close(runtime):
    chain = runtime.store.authenticated_lineage(
        runtime.run_id, runtime.pointer_id, expected_head=(runtime.head_id, runtime.head_root)
    )
    target = next(rid for rid, _, header in chain
                  if not runtime.store.get_json(header["summary"])["closed"]["tour.editions"]["base"])
    runtime.restore(target, "before-close")
    assert runtime.state.week.week == 9


def _execute_close(runtime, reader):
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


def _window_input(runtime, damage):
    if damage == "authority":
        return runtime.digest_of(runtime.history_edition(EDITION))
    # Take the last owning slot. A partial read of the first match cannot prove it.
    return next(runtime.digest_of(event) for event in reversed(runtime.cp.events)
                if any(item.edition_id == EDITION for item in getattr(event, "scheduled", ())))


@pytest.mark.pr_critical
def test_shared_slot_is_proved_once_for_either_owner_and_never_for_a_bystander():
    a, b = [SimpleNamespace(edition=SimpleNamespace(edition_id=eid)) for eid in ("A", "B")]
    events = [SimpleNamespace(authorities=(a, b)), SimpleNamespace(tournament_id="B"),
              SimpleNamespace(scheduled=[a.edition]), SimpleNamespace()]
    runtime = SimpleNamespace(windows={
        "tour.editions": SimpleNamespace(objs=[a, b], digests=["a", "b"]),
        "cp.events": SimpleNamespace(objs=events, digests=["shared", "follow-up", "scheduled", "week"]),
    })
    assert list(closed_seasons._window_digests(runtime, {"A"})) == ["a", "shared", "scheduled"]
    assert list(closed_seasons._window_digests(runtime, {"B"})) == ["b", "shared", "follow-up"]
    assert list(closed_seasons._window_digests(runtime, {"A", "B"})) == [
        "a", "b", "shared", "follow-up", "scheduled",
    ]
    assert not list(closed_seasons._window_digests(runtime, {"C"}))


@pytest.mark.pr_critical
@pytest.mark.parametrize("surface", ["saved", "viewer"])
@pytest.mark.parametrize("damage", ["slot", "authority"])
def test_played_window_source_is_checked_after_restore(_opened, surface, damage):
    runtime = _opened.career
    _restore_before_close(runtime)

    def read(eid):
        if surface == "viewer":
            return viewer_edition_scores(_opened, revision_id=runtime.head_id, edition_id=eid)
        return saved_sport_history(runtime, runtime.head_id, kind="matches", edition_id=eid)

    other = "synthetic-portfolio-b"
    expected, unrelated = read(EDITION), read(other)
    assert len(expected["rows"]) == len(unrelated["rows"]) == 6
    _fault(runtime.store, _window_input(runtime, damage))
    with pytest.raises(G2IntegrityError):
        read(EDITION)
    saved_reader.drop(runtime)
    # A first read cannot use pre-decoded window data alone. Only A is damaged.
    assert read(other) == unrelated
    with pytest.raises(G2IntegrityError):
        read(EDITION)
    assert runtime.store.read_trace is None
    runtime.store.db.execute("DROP VIEW temp.l5_blobs")
    assert read(EDITION) == expected


@pytest.mark.pr_critical
def test_saved_window_reader_never_inherits_a_later_draft(_opened):
    runtime = _opened.career
    _restore_before_close(runtime)
    digest = _window_input(runtime, "slot")

    def read():
        return viewer_edition_scores(_opened, revision_id=runtime.head_id, edition_id=EDITION)

    expected = read()
    _execute_close(runtime, closed_seasons.ClosedSeasons())
    assert runtime.state.week.week == 10 and runtime.signed.week.week == 9
    assert read() == expected
    _fault(runtime.store, digest)
    with pytest.raises(G2IntegrityError):
        read()
    assert runtime.store.read_trace is None
    runtime.store.db.execute("DROP VIEW temp.l5_blobs")
    assert read() == expected and runtime.pending and runtime.sink.pending


@pytest.mark.pr_critical
def test_window_projection_authenticates_the_held_slots(_opened):
    runtime = _opened.career
    _restore_before_close(runtime)
    # Directly exercise the projection used when a cross-week draw holds the
    # events of another, already closed Edition in the active window.
    ids = {EDITION: _window_input(runtime, "authority")}
    rows = closed_seasons._window_rows(runtime, ids)
    assert len(json.loads(rows[EDITION][0])["matches"]) == 6
    _fault(runtime.store, _window_input(runtime, "slot"))
    with pytest.raises(G2IntegrityError):
        closed_seasons._window_rows(runtime, ids)
    runtime.store.db.execute("DROP VIEW temp.l5_blobs")
    assert closed_seasons._window_rows(runtime, ids) == rows


@pytest.mark.pr_critical
@pytest.mark.parametrize("selection", [{"edition_id": EDITION}, {"season_index": 0}], ids=["edition", "season"])
def test_first_persisted_detail_after_draft_must_prove_the_archive(_opened, selection):
    runtime = _opened.career
    reader = closed_seasons.ClosedSeasons()
    _restore_before_close(runtime)
    _execute_close(runtime, reader)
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

    def observe(career, ids, events, **kwargs):
        traced.append((tuple(ids), career.store.read_trace is not None))
        return project(career, ids, events, **kwargs)

    monkeypatch.setattr(closed_seasons, "_project", observe)
    detail = reader.detail(runtime, edition_id=first)
    season = reader.detail(runtime, season_index=0)
    assert season["edition_evidence"][first] == detail["edition_evidence"][first]
    assert traced == [((first,), True), ((first, second), False)]
    saved = saved_sport_history(runtime, runtime.head_id, kind="matches", edition_id=first)
    _fault(runtime.store, reader.catalog[second][0])
    assert reader.detail(runtime, edition_id=first) == detail
    assert saved_sport_history(runtime, runtime.head_id, kind="matches", edition_id=first) == saved
    with pytest.raises(G2IntegrityError):
        reader.detail(runtime, season_index=0)
    with pytest.raises(G2IntegrityError):
        reader.detail(runtime, edition_id=second)
    assert reader.detail(runtime, edition_id=first) == detail
    assert runtime.store.read_trace is None


@pytest.mark.pr_critical
@pytest.mark.parametrize("separate_reader", [False, True])
def test_repeat_season_proves_all_selected_rows_without_projecting_again(_opened, monkeypatch, separate_reader):
    from beta_engine.experiment_gen2 import archive_facts

    monkeypatch.setenv(archive_facts.FLAG, "1")
    runtime = _opened.career
    reader = closed_seasons.ClosedSeasons()
    reader.attach(runtime, {"edition_evidence": {}})
    first, second = reader.catalog
    calls = []
    strict = closed_seasons._strict_rows

    def project(career, ids, parts, whole, *, few):
        calls.append(tuple(ids))
        if not separate_reader:
            return strict(career, ids, parts, whole, few=few)
        # Real projection on a distinct read-only connection. No parent trace,
        # no inherited proofs of the slots and no change to the worker budget.
        from beta_engine.experiment_gen2 import edition_inspection, inspection_workers

        source = inspection_workers._Source(
            career.store.path, career.run_id, career.branch_id, career.store.file_identity,
            ids, career.native_qmain, stream=edition_inspection.sporting_stream(career),
        )
        selected = parts[0][0], tuple(d for _, values in parts for d in values)
        _, rows = inspection_workers._worker(source, selected)
        return rows

    monkeypatch.setattr(closed_seasons, "_strict_rows", project)
    expected = reader.detail(runtime, season_index=0)
    assert set(expected["edition_evidence"]) == {first, second}
    # The first visit could have been wholly delegated. The caller has no
    # right to infer a proof from a previous connection or a complete result.
    runtime.store.archive_facts = None
    last = _slot(runtime, reader, expected["edition_evidence"][second]["matches"][-1:])
    for digest in (last, reader.catalog[second][0], runtime.closed["tour.editions"].segments(runtime.store)[0],
                   runtime.closed["cp.events"].segments(runtime.store)[0]):
        _fault(runtime.store, digest)
        for _ in range(2):
            with pytest.raises(G2IntegrityError):
                reader.detail(runtime, season_index=0)
        runtime.store.db.execute("DROP VIEW temp.l5_blobs")
        assert reader.detail(runtime, season_index=0) == expected
    assert runtime.store.read_trace is None and calls == [(first, second)]


@pytest.mark.pr_critical
@pytest.mark.parametrize("path", ["off", "verify", "tail", "window"])
def test_season_reuse_excludes_validation_and_incomplete_selection(_opened, monkeypatch, path):
    from beta_engine.experiment_gen2 import archive_facts

    runtime = _opened.career
    reader = closed_seasons.ClosedSeasons()
    reader.attach(runtime, {"edition_evidence": {}})
    ids = {eid: item[0] for eid, item in reader.catalog.items()}
    rows = closed_seasons._project(runtime, ids, reader.events)
    first, second = ids
    monkeypatch.setenv(archive_facts.FLAG, {"off": "0", "verify": "verify"}.get(path, "1"))
    calls = []
    strict = closed_seasons._strict_rows

    def select(*args, **kwargs):
        calls.append(True)
        return {first: rows[first]} if path in ("tail", "window") else strict(*args, **kwargs)

    monkeypatch.setattr(closed_seasons, "_strict_rows", select)
    if path == "window":
        def held(career, missing):
            assert missing == {second: ids[second]}
            # A proven authority alone does not establish a held slot.
            closed_seasons._read(career, missing[second])
            return {second: rows[second]}

        monkeypatch.setattr(closed_seasons, "_window_rows", held)
    expected = reader.detail(runtime, season_index=0)
    assert expected["edition_evidence"] == {eid: json.loads(rows[eid][0]) for eid in ids}
    assert reader.detail(runtime, season_index=0) == expected
    assert len(calls) == 2


@pytest.mark.pr_critical
def test_repeat_mixed_season_proves_each_held_slot_and_authority(_opened, monkeypatch):
    from beta_engine.experiment_gen2 import archive_facts

    monkeypatch.setenv(archive_facts.FLAG, "1")
    runtime = _opened.career
    reader = closed_seasons.ClosedSeasons()
    reader.attach(runtime, {"edition_evidence": {}})
    first, second = reader.catalog
    ids = {eid: item[0] for eid, item in reader.catalog.items()}
    expected = closed_seasons._project(runtime, ids, reader.events)
    archived = _slot(runtime, reader, json.loads(expected[first][0])["matches"])
    _restore_before_close(runtime)
    assert reader.detail(runtime, season_index=0) is None
    calls = []

    # Model just the split between an earlier segment and the still held
    # Edition. Use the actual restored window and stored bodies for the latter.
    def earlier(career, wanted, parts, whole, *, few):
        calls.append(tuple(wanted))
        closed_seasons._read(career, archived)
        return {first: expected[first]}

    parts = [(0, (archived,), (f"match:{first}:1",))]
    monkeypatch.setattr(closed_seasons.workers, "_keyed_segments", lambda *_: parts)
    monkeypatch.setattr(closed_seasons, "_strict_rows", earlier)
    assert reader._archived_season(runtime, ids) == expected
    window = runtime.windows["cp.events"]
    slots = {digest for event, digest in zip(window.objs, window.digests, strict=True)
             if any(m.edition_id == second for m in getattr(event, "scheduled", ()))}
    assert len(slots) > 1 and archived not in slots
    for digest in (archived, ids[second], *sorted(slots)):
        _fault(runtime.store, digest)
        for _ in range(2):
            with pytest.raises(G2IntegrityError):
                reader._archived_season(runtime, ids)
        runtime.store.db.execute("DROP VIEW temp.l5_blobs")
        assert reader._archived_season(runtime, ids) == expected
    assert runtime.store.read_trace is None and calls == [(first, second)]


@pytest.mark.pr_critical
@pytest.mark.parametrize("damage", ["slot", "authority"])
def test_incomplete_window_proofs_cannot_complete_a_selection(_opened, monkeypatch, damage):
    runtime = _opened.career
    _restore_before_close(runtime)
    ids = {EDITION: _window_input(runtime, "authority")}
    expected = closed_seasons._window_rows(runtime, ids)
    omitted = _window_input(runtime, damage)

    def incomplete(career, missing):
        for digest in closed_seasons._window_digests(career, missing):
            if digest != omitted:
                closed_seasons._read(career, digest)
        return expected

    monkeypatch.setattr(closed_seasons, "_window_rows", incomplete)
    sources = ["earlier"]
    assert closed_seasons._held_rows(runtime, ids, sources) == expected
    assert not sources and runtime.store.read_trace is None


@pytest.mark.pr_critical
def test_restored_season_and_its_draft_cannot_supply_a_saved_season(_opened, monkeypatch):
    from beta_engine.experiment_gen2 import archive_facts

    monkeypatch.setenv(archive_facts.FLAG, "1")
    runtime = _opened.career
    reader = closed_seasons.ClosedSeasons()
    calls = []
    strict = closed_seasons._strict_rows

    def select(*args, **kwargs):
        calls.append(runtime.head_id)
        return strict(*args, **kwargs)

    monkeypatch.setattr(closed_seasons, "_strict_rows", select)
    original = reader.detail(runtime, season_index=0)
    assert reader.detail(runtime, season_index=0) == original
    _restore_before_close(runtime)
    assert reader.detail(runtime, season_index=0) is None
    _execute_close(runtime, reader)
    draft = reader.detail(runtime, season_index=0)
    assert reader.detail(runtime, season_index=0) == draft
    with reader.append_scope(runtime):
        runtime.save("another-close")
    saved = reader.detail(runtime, season_index=0)
    assert saved["edition_evidence"] == draft["edition_evidence"] == original["edition_evidence"]
    assert reader.detail(runtime, season_index=0) == saved
    assert calls == [original["saved_head_revision_id"], "before-close", "before-close", "another-close"]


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
