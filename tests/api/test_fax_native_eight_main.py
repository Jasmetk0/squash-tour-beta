"""Opt-in final prestart Main and a clean handoff to W1. No W1 Q emulation."""

import multiprocessing
from types import SimpleNamespace

import pytest
from sqlalchemy import event

from beta_engine.application.fax_native_opening import pending_live_entry
from beta_engine.application.fax_opening_history import (
    EIGHT_MAIN, FIRST_LIVE, HISTORY, SEVEN, following_plan, reviewed_plan,
)
from beta_engine.domain.players.prestart_turn_pro import historical_professionals
from beta_engine.domain.prestart_history import historical_records
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.prestart_entry import PUBLICATION, OfficialPublication
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from beta_engine.infrastructure.db.tournament_application_submissions import (
    load_saved_application_submissions,
)
from tests.api.test_fax_native_opening import _digest, _http, _restart, _save, _tour
from tests.api.test_fax_opening_competition import _prepared_pair


@pytest.mark.pr_critical
def test_existing_histories_cannot_gain_an_extra_window():
    assert FIRST_LIVE not in SEVEN["editions"]
    assert reviewed_plan(dict(SEVEN)) == SEVEN
    assert reviewed_plan(dict(EIGHT_MAIN)) == EIGHT_MAIN
    with pytest.raises(ValueError, match="Unreviewed"):
        reviewed_plan(dict(SEVEN, editions=EIGHT_MAIN["editions"]))
    with pytest.raises(ValueError, match="Unreviewed"):
        reviewed_plan(dict(EIGHT_MAIN, live_qualification="FAX-ACCEPT-WT-007"))
    state = SimpleNamespace(week=SimpleNamespace(season_index=0, week=1))
    version = {"package_id": HISTORY, "provenance": {"following": SEVEN}}
    payload = {"content": {"run_package_state": {"state": {"package_versions": [version]}}}}
    from beta_engine.application.fax_first_live_qualification import _source

    with pytest.raises(ValueError, match="no reviewed transition"):
        _source(SimpleNamespace(package_versions=[SimpleNamespace(**version)]), None)
    assert not pending_live_entry(state, payload)
    version["provenance"]["following"] = EIGHT_MAIN
    assert pending_live_entry(state, payload) == ("live_qualification_required:" + FIRST_LIVE,)


def _check_saved(server, scope, head):
    revision = server.app.state.runtime.repository.get_branch_saved_revision(revision_id=head)
    packages = load_saved_run_package_state(revision.payload, **scope)
    assert following_plan(packages) == EIGHT_MAIN
    (life,) = load_saved_lifecycle(revision.payload, **scope)
    pros = historical_professionals(packages)
    pubs = sorted(historical_records(packages, PUBLICATION, OfficialPublication),
                  key=lambda p: p.effective.ordinal)
    assert [p.effective.year_week for p in pubs] == [31, 32, 33, 34, 35, 36]
    last = pubs[-1]
    assert last.completed_through == pubs[-2].effective
    assert last.policy.best_n == 15 and not any(r.points for r in last.rows)
    (source,) = [
        e.payload for e in packages.entities
        if e.entity_kind == "fax_official_zero_source.v1"
        and canonical_hash(e.payload) == last.source_fingerprint
    ]
    assert source["previous"] == pubs[-2].fingerprint and source["results"] == []
    assert {r.player_id for r in last.rows} == {
        pid for pid, pro in pros.items() if pro.effective.ordinal <= last.completed_through.ordinal
    }
    relevant = [e for e in packages.entities if e.payload.get("event_id") == FIRST_LIVE]
    assert not any(e.entity_kind in {"fax_following_field.v1", "fax_opening_draw.v1"} for e in relevant)
    actions = [e.payload for e in relevant if e.entity_kind == "prestart_participation.v1"]
    assert actions and all(
        a["action"] == "main" and a["effective"]["year_week"] == 35
        and a["known_publication_fingerprint"] is None for a in actions
    )
    submissions = [s for s in load_saved_application_submissions(revision.payload, **scope)
                   if s.event_id == FIRST_LIVE]
    assert len(submissions) == len(actions) == len({s.player_id for s in submissions})
    assert {s.player_id for s in submissions} == {a["player_id"] for a in actions}
    assert all(s.entry_window == "main" and s.submission_week.ordinal == -2 for s in submissions)
    print("008 Saved Main", len(actions), "YW36", len(last.rows), "previous", pubs[-2].fingerprint,
          "head", head, flush=True)
    return canonical_hash({"publication": last.fingerprint, "life": life.fingerprint})


def _review_url(server, scope):
    root = _tour(server, scope).removesuffix("/calendar-tour")
    return root + "/packages/fax-opening/live-qualification-preview?expected_revision_id="


def _live_review(server, scope, head, tmp_path):
    url = _review_url(server, scope)
    before = _digest(tmp_path)
    _http(url + "stale", expected=409)
    engine = server.app.state.runtime.repository._engine
    reads = []

    def observe(_conn, cursor, statement, _params, _ctx, _many):
        if statement.lstrip().upper().startswith("SELECT"):
            reads.append(cursor.connection.in_transaction)

    event.listen(engine, "before_cursor_execute", observe)
    try:
        report = _http(url + head)
    finally:
        event.remove(engine, "before_cursor_execute", observe)
    assert reads and all(reads), "The native context must use a physical read transaction"
    assert _digest(tmp_path) == before
    digest = report.pop("preview_fingerprint")
    assert digest == canonical_hash(report)
    revision = server.app.state.runtime.repository.get_branch_saved_revision(revision_id=head)
    signed = load_saved_run_package_state(revision.payload, **scope)
    (last,) = [p for p in historical_records(signed, PUBLICATION, OfficialPublication)
               if p.effective.year_week == 36]
    assert report["entry_ranking_fingerprint"] == last.fingerprint
    assert report["saved_revision_id"] == head and report["week"]["week"] == 1
    assert report["event_id"] == FIRST_LIVE
    main = {s.player_id for s in load_saved_application_submissions(revision.payload, **scope)
            if s.event_id == FIRST_LIVE}
    proposed = set(report["candidate_fingerprints"])
    assert report["main_count"] == len(main) and proposed and main.isdisjoint(proposed)
    assert proposed <= set(historical_professionals(signed))
    print("008 live W1 Q preview", len(proposed), "Main excluded", len(main), digest, flush=True)
    return digest


def _reopen(tmp_path, scope, head, ranking, digest):
    with _restart(tmp_path) as server:
        view = _http(_tour(server, scope))
        assert view["saved"] and view["saved_head_revision_id"] == head
        assert view["state"]["week"]["week"] == 1
        assert view["state"]["rankings"][0]["input_fingerprint"] == ranking
        assert "live_qualification_required:" + FIRST_LIVE in view["transition_blockers"]
        assert _check_saved(server, scope, head) == ranking
        assert _live_review(server, scope, head, tmp_path) == digest
        print("W1 restart", view["transition_blockers"], flush=True)


@pytest.mark.smoke
def test_008_stops_before_live_qualification(tmp_path):
    with _prepared_pair(tmp_path, history_stage="history-eight-main") as context:
        server, scope, history, health, stage, _, _ = context
        assert history["applications"][FIRST_LIVE + ":main"] > 0
        assert FIRST_LIVE + ":qualification" not in history["applications"]
        head = health["saved_revision_id"]
        ranking = _check_saved(server, scope, head)
        before = _digest(tmp_path)
        stage("history-eight-main", head, 409)
        assert _digest(tmp_path) == before
        draft = stage("native", head)
        before = _digest(tmp_path)
        _http(_review_url(server, scope) + head, expected=409)
        assert _digest(tmp_path) == before
        head = _save(_tour(server, scope), draft)
        digest = _live_review(server, scope, head, tmp_path)
    child = multiprocessing.get_context("spawn").Process(
        target=_reopen, args=(tmp_path, scope, head, ranking, digest)
    )
    child.start()
    child.join()
    assert child.exitcode == 0
