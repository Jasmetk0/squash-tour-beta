"""Real SQLite regressions for closed ranking inputs after a prior good read."""

import sqlite3

import pytest

from beta_engine.experiment_gen2 import l5store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported
from beta_engine.experiment_gen2.runtime_l5 import CLOSED_ONLY, L5Runtime, _official_bytes, _Sink

pytestmark = pytest.mark.pr_critical

RESULTS = "tour.results"
SUBS = "tour.submissions"


def runtime(path):
    rt = object.__new__(L5Runtime)
    rt.run_id, rt.pointer_id, rt.branch_id = "run", "main", "main"
    rt.store = l5store.L5Store(path, create=True)
    rt.sink = _Sink(rt.store)
    rt.closed = {name: l5store.ClosedSeq(name) for name in CLOSED_ONLY}
    rt._closed_subs = rt._closed_results = None
    return rt


@pytest.fixture
def rt(tmp_path):
    instance = runtime(tmp_path / "input.db")
    try:
        yield instance
    finally:
        instance.store.close()


def submission(i):
    return dict(application_id=f"a{i}", run_id="run", branch_id="main", event_id=f"e{i}",
                player_id=f"p{i}", entry_window="main", submission_week=dict(season_index=0, week=1),
                decision_slot_ordinal=1, nr_tie_break_token="draw", validation_authority_id="test",
                validation_authority_fingerprint="3" * 64, provenance="controlled")


def result(i, count=1):
    return dict(edition_id=f"e{i}", calendar={"width": 61}, results=[
        dict(edition_id=f"e{i}", player_id=f"p{p}", rank=p + 1) for p in range(count)
    ])


def append(rt, name, *rows, staged=False):
    seq = rt.closed[name]
    dest = rt.sink if staged else rt.store
    keys = [dest.put_blob(u_text(row)) for row in rows]
    segment = seq.append(dest, keys, [], start=seq.base)
    return keys[0], segment


def read(rt, name):
    return rt.closed_result_texts({"width": 61}) if name == RESULTS else rt.closed_submissions()


@pytest.mark.parametrize("name", CLOSED_ONLY)
@pytest.mark.parametrize("target", ("page", "segment", "body"))
@pytest.mark.parametrize("external", (False, True))
def test_warm_projection_revalidates_each_part(rt, monkeypatch, name, target, external):
    monkeypatch.setattr(l5store, "PAGE", 2)
    build = result if name == RESULTS else submission
    body, segment = append(rt, name, build(0))
    append(rt, name, build(1))
    seq = rt.closed[name]
    victim = {"page": seq.pages[0], "segment": segment, "body": body}[target]
    pristine = read(rt, name)
    if name == RESULTS:
        assert pristine[1] == {"e0", "e1"}
        assert [row[0] for row in pristine[0]] == ["e0", "e1"]
    else:
        assert [row.application_id for row in pristine] == ["a0", "a1"]
    assert read(rt, name) == pristine
    db = sqlite3.connect(rt.store.path, isolation_level=None) if external else rt.store.db
    try:
        assert db.execute("DELETE FROM l5_blobs WHERE digest=?", (victim,)).rowcount == 1
        with pytest.raises(G2IntegrityError, match="missing"):
            read(rt, name)
    finally:
        if external:
            db.close()


@pytest.mark.parametrize("name", CLOSED_ONLY)
def test_old_body_corrupted_during_transaction_then_rollback(rt, name):
    body, _ = append(rt, name, result(0) if name == RESULTS else submission(0))
    pristine = read(rt, name)
    rt.store.db.execute("BEGIN IMMEDIATE")
    assert read(rt, name) == pristine
    try:
        rt.store.db.execute("UPDATE l5_blobs SET body=x'0102' WHERE digest=?", (body,))
        with pytest.raises(G2IntegrityError):
            read(rt, name)
    finally:
        rt.store.db.rollback()
    assert read(rt, name) == pristine


@pytest.mark.parametrize("name", CLOSED_ONLY)
@pytest.mark.parametrize("slot", [0, 1])
def test_staged_inputs_are_checked_even_after_a_good_read(rt, name, slot):
    keys = append(rt, name, result(1) if name == RESULTS else submission(1), staged=True)
    read(rt, name)
    rt.sink.pending[keys[slot]] = "{}"
    with pytest.raises(G2IntegrityError, match="digest"):
        read(rt, name)


def test_replace_prefix_at_same_length_and_then_extend(rt):
    append(rt, SUBS, submission(1))
    assert read(rt, SUBS)[0].player_id == "p1"
    rt.closed[SUBS] = l5store.ClosedSeq(SUBS)
    append(rt, SUBS, submission(2))
    assert read(rt, SUBS)[0].player_id == "p2"
    append(rt, SUBS, submission(3))
    assert [s.player_id for s in read(rt, SUBS)] == ["p2", "p3"]


def test_new_suffix_does_not_authorize_an_old_missing_body(rt):
    body, _ = append(rt, SUBS, submission(1))
    read(rt, SUBS)
    append(rt, SUBS, submission(2))
    rt.store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (body,))
    with pytest.raises(G2IntegrityError):
        read(rt, SUBS)


def test_target_reorders_stably_and_uses_immutable_calendar(rt):
    meta = {"width": 61}
    newer, older = result(9), result(1)
    append(rt, RESULTS, newer)
    rt.closed_result_texts(meta)
    append(rt, RESULTS, older)
    rows, editions = rt.closed_result_texts(meta)
    assert editions == {"e9", "e1"}
    assert tuple(rows) == tuple((r["edition_id"], "p0", _official_bytes(r["results"][0])) for r in (older, newer))
    meta["width"] = 52
    with pytest.raises(G2Unsupported, match="calendar"):
        rt.closed_result_texts(meta)


def test_connection_changed_during_projection(rt, monkeypatch):
    append(rt, SUBS, submission(0))
    original = rt.store.get_blobs
    writer = sqlite3.connect(rt.store.path, isolation_level=None)

    def race(keys):
        data = original(keys)
        writer.execute("INSERT OR REPLACE INTO l5_meta VALUES ('test', 'version')")
        return data

    monkeypatch.setattr(rt.store, "get_blobs", race)
    try:
        with pytest.raises(G2ConflictError):
            read(rt, SUBS)
        assert rt._closed_subs is None
    finally:
        writer.close()


@pytest.mark.parametrize("attr", ("run_id", "branch_id"))
def test_submission_cannot_be_reused_for_another_owner(rt, attr):
    append(rt, SUBS, submission(1))
    read(rt, SUBS)
    setattr(rt, attr, "other")
    with pytest.raises(G2IntegrityError, match="another Run or Branch"):
        read(rt, SUBS)


def test_closed_result_must_belong_to_its_edition(rt):
    entry = result(1)
    entry["results"][0]["edition_id"] = "different"
    append(rt, RESULTS, entry)
    with pytest.raises(G2IntegrityError, match="detached"):
        read(rt, RESULTS)


@pytest.mark.parametrize("fault", ("body", "digest", "results", "duplicate"))
def test_ranking_summary_checks_source_before_using_a_warm_decoded_tuple(rt, fault):
    from types import SimpleNamespace

    entry = result(3)
    body, _ = append(rt, RESULTS, entry)
    digest = l5store.digest_text(u_text(entry["results"]))
    summary = dict(entry, week=0, digest=digest)
    rt.summary = {"ranking_results": [summary]}
    rt._ranking_results = {digest: ("warm",)}
    clock = SimpleNamespace(to_metadata=lambda: {"width": 61})
    assert rt.closed_results(clock, 1) == ("warm",)
    if fault == "body":
        rt.store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (body,))
    elif fault == "duplicate":
        rt.summary["ranking_results"].append(summary)
    elif fault == "digest":
        summary["digest"] = "a" * 64
    else:
        summary["results"][0]["rank"] += 1
        summary["digest"] = l5store.digest_text(u_text(summary["results"]))
    with pytest.raises(G2IntegrityError):
        rt.closed_results(clock, 1)


def test_unrelated_staged_changes_do_not_bypass_dependency_check(rt):
    body, _ = append(rt, SUBS, submission(1))
    actual = read(rt, SUBS)
    rt.sink.put_blob("unrelated")
    assert read(rt, SUBS) is actual
    rt.sink.pending[body] = u_text(submission(2))
    with pytest.raises(G2IntegrityError):
        read(rt, SUBS)


def _historical_fixture(rt):
    from types import SimpleNamespace
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.calendar.run_week_position import RunWeekPosition

    rt.clock = RunCalendar(52, 1, 2030, 3)
    def at(season, week):
        return RunWeekPosition(calendar=rt.clock, season_index=season, week=week)
    rt.state = rt.signed = SimpleNamespace(week=at(1, 20), editions=())
    rt.pending = ()
    rt._ranking_results = {}
    rt.summary = {"ranking_results": []}  # expired from the rolling summary
    rt.cp = SimpleNamespace(tournaments=())
    def award(eid, player, publication=10, points=100):
        return dict(edition_id=eid, player_id=player, source_fingerprint="proof",
                    completed_week={"season_index": 0, "week": publication - 1},
                    first_publication_week={"season_index": 0, "week": publication},
                    main_points=points, validity_weeks=52)
    def block(eid, *awards):
        return {"edition_id": eid, "calendar": rt.clock.to_metadata(), "results": list(awards)}
    return at(0, 10), award, block


def test_historical_awards_survive_live_summary_expiry(rt):
    target, award, block = _historical_fixture(rt)
    append(rt, RESULTS, block("older", award("older", "one"), award("older", "two", points=50)),
           block("later", award("later", "three", publication=11)))
    assert not rt.closed_results(rt.clock, target.ordinal)
    actual = rt.published_results_for_editions(target, {"older"})
    assert [(r.edition_id, r.player_id, r.points) for r in actual] == [
        ("older", "one", 100), ("older", "two", 50),
    ]
    with pytest.raises(G2IntegrityError, match="future"):
        rt.published_results_for_editions(target, {"later"})
    with pytest.raises(G2IntegrityError, match="Missing"):
        rt.published_results_for_editions(target, {"missing"})


def test_historical_awards_reauthenticate_warm_archive(rt):
    target, award, block = _historical_fixture(rt)
    body, _ = append(rt, RESULTS, block("old", award("old", "one")))
    assert rt.published_results_for_editions(target, {"old"})[0].points == 100
    rt.store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (body,))
    with pytest.raises(G2IntegrityError, match="missing"):
        rt.published_results_for_editions(target, {"old"})


def test_historical_awards_reject_duplicate_players(rt):
    target, award, block = _historical_fixture(rt)
    append(rt, RESULTS, block("old", award("old", "one"), award("old", "one", points=50)))
    with pytest.raises(G2IntegrityError, match="Duplicate"):
        rt.published_results_for_editions(target, {"old"})


def test_historical_awards_scope_active_tournament_projection(rt, monkeypatch):
    from types import SimpleNamespace
    from beta_engine.domain.rankings.calendar_official import CalendarRankingResult
    from beta_engine.domain.tournaments import calendar_tour

    target, award, block = _historical_fixture(rt)
    append(rt, RESULTS, block("closed", award("closed", "one")))
    active = SimpleNamespace(edition=SimpleNamespace(edition_id="active",
                                                    week=SimpleNamespace(ordinal=8)),
                             result_confirmed=True)
    unused = SimpleNamespace(edition=SimpleNamespace(edition_id="unused",
                                                    week=SimpleNamespace(ordinal=8)),
                             result_confirmed=True)
    rt.signed.editions = (active, unused)
    event = SimpleNamespace(tournament_id="active")
    def scoped(ids):
        assert ids == {"active"}
        return (event,)
    rt.cp.tournaments_for = scoped
    def publish(authority, played, clock):
        assert authority is active and played is event and clock == rt.clock
        return (CalendarRankingResult.model_validate(award("active", "two")),)
    monkeypatch.setattr(calendar_tour, "published_edition_results", publish)
    assert [(r.edition_id, r.player_id) for r in rt.published_results_for_editions(
        target, {"active", "closed"})] == [("active", "two"), ("closed", "one")]
    rt.signed.editions += (SimpleNamespace(edition=SimpleNamespace(edition_id="closed"), result_confirmed=True),)
    with pytest.raises(G2IntegrityError, match="Duplicate historical Edition authority"):
        rt.published_results_for_editions(target, {"closed", "active"})


def test_historical_awards_refuse_pending_draft(rt):
    target, _, _ = _historical_fixture(rt)
    rt.pending = ["uncommitted"]
    with pytest.raises(ValueError, match="clean Saved"):
        rt.published_results_for_editions(target, {"old"})
