"""009/010 start together in YW36. Only a new, explicit fixture owns this evidence."""

import multiprocessing

import pytest

from beta_engine.application.fax_opening_history import ELEVEN_NOTICE, OPENING_MAIN, reviewed_plan
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.prestart_participation import participation_index
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from tests.api.test_calendar_tour_flow import command
from tests.api.test_fax_native_opening import _digest, _http, _restart, _save, _tour
from tests.api.test_fax_opening_competition import _prepared_pair


def _url(server, scope):
    return (_tour(server, scope).removesuffix("/calendar-tour")
            + "/packages/fax-opening/opening-main-review?expected_revision_id=")


def _inspect(server, scope, head, tmp_path):
    before = _digest(tmp_path)
    review = _http(_url(server, scope) + head)
    assert _digest(tmp_path) == before
    assert review["saved_revision_id"] == head
    assert [r["event_id"] for r in review["editions"]] == list(OPENING_MAIN)
    rev = server.app.state.runtime.repository.get_branch_saved_revision(revision_id=head)
    state = rev.payload["content"]["calendar_tour_authority"]["state"]
    (ranking,) = state["rankings"]
    assert ranking["week"]["week"] == 1
    packages = load_saved_run_package_state(rev.payload, **scope)
    actions = [a for a in participation_index(packages).values() if a.event_id in OPENING_MAIN]
    assert actions and all(
        a.effective.ordinal == -1 and a.action == "main" and a.known_publication_fingerprint is None
        for a in actions
    )
    assert len(actions) == len({a.player_id for a in actions})
    assert review["historical_slot_count"] > len(actions)
    first, second, third = review["editions"]
    for row in (first, second):
        assert row["archived_main_count"] == sum(a.event_id == row["event_id"] for a in actions) > 0
        assert row["main_open"]["year_week"] == row["ranking_completed_week"]["year_week"] == 36
        assert row["ranking_publication_week"]["week"] == row["main_close"]["week"] == 1
        assert row["qualification"]["week"] == 2
        assert row["ranking_fingerprint"] == canonical_hash(ranking)
        assert (row["draw_week"], row["play_week"]) == (6, 7)
    assert first["announcement_fingerprint"] != second["announcement_fingerprint"]
    assert first["archived_main_fingerprint"] != second["archived_main_fingerprint"]
    assert third["main_open"]["week"] == 1 and third["main_close"]["week"] == 2
    assert third["ranking_fingerprint"] is None and third["archived_main_count"] == 0
    print("YW36 simultaneous slot", review["historical_slot_count"], "Main 009/010",
          first["archived_main_count"], second["archived_main_count"],
          "W1 Official", first["ranking_fingerprint"], "011 notice only", head, flush=True)
    return review["review_fingerprint"]


def _reopen(tmp_path, scope, head, expected):
    with _restart(tmp_path) as server:
        assert _inspect(server, scope, head, tmp_path) == expected
        url = _tour(server, scope)
        view = _http(url)
        assert "opening_entry_required:W1" in view["transition_blockers"]
        assert not view["state"]["receipts"]
        before = _digest(tmp_path)
        _http(_url(server, scope) + "stale", expected=409)
        _http(url + "/preview", command(view, "resolve-live-entry", name="only-q"), expected=409)
        assert _digest(tmp_path) == before


@pytest.mark.smoke
def test_eleven_notice_slot_and_live_publication(tmp_path):
    assert reviewed_plan(dict(ELEVEN_NOTICE)) == ELEVEN_NOTICE
    with pytest.raises(ValueError, match="Unreviewed"):
        reviewed_plan(dict(ELEVEN_NOTICE, notice_only=OPENING_MAIN[0]))
    with _prepared_pair(tmp_path, history_stage="history-eleven-notice") as context:
        server, scope, history, health, stage, _, _ = context
        assert not any(eid in history["publications"] for eid in OPENING_MAIN)
        assert not any(k.startswith(OPENING_MAIN[2]) for k in history["applications"])
        old = health["saved_revision_id"]
        draft = stage("native", old)
        _http(_url(server, scope) + old, expected=409)
        head = _save(_tour(server, scope), draft)
        proof = _inspect(server, scope, head, tmp_path)
    child = multiprocessing.get_context("spawn").Process(
        target=_reopen, args=(tmp_path, scope, head, proof)
    )
    child.start()
    child.join()
    assert child.exitcode == 0
