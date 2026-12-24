"""009/010 start together in YW36. Only a new, explicit fixture owns this evidence."""

import multiprocessing
import os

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


def _verify_main_applicants(review, packages):
    actions = [a for a in participation_index(packages).values() if a.event_id in OPENING_MAIN]
    assert actions and all(
        a.effective.ordinal == -1 and a.action == "main" and a.known_publication_fingerprint is None
        for a in actions
    )
    assert len(actions) == len({a.player_id for a in actions})
    assert review["historical_slot_count"] > len(actions)
    return actions


def _verify_preannounced_main(review, actions, ranking):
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
    return first, second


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
    actions = _verify_main_applicants(review, packages)
    first, second = _verify_preannounced_main(review, actions, ranking)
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
        server, scope, history, health, stage, tables, _ = context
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
    with _restart(tmp_path) as server:
        head, digest = _joint(server, scope, head, execute=True)
    child = multiprocessing.get_context("spawn").Process(
        target=_verify_joint, args=(tmp_path, scope, head, digest)
    )
    child.start()
    child.join()
    assert child.exitcode == 0
    if os.environ.get("FAX_VERIFY_OPENING_W2") == "1":
        from tests.api.test_fax_native_following import EVENTS, _play_week

        with _restart(tmp_path) as server:
            url = _tour(server, scope)
            head = _play_week(url, _http(url), 1, EVENTS[:2], expected=EVENTS[1:3])
        child = multiprocessing.get_context("spawn").Process(
            target=_verify_w2, args=(tmp_path, scope, head, (digest, tables))
        )
        child.start()
        child.join()
        assert child.exitcode == 0


def _verify_w2(tmp_path, scope, head, evidence):
    digest, tables = evidence
    from tests.api.test_fax_native_opening import _verify_native

    with _restart(tmp_path) as server:
        url = _tour(server, scope)
        view = _http(url)
        assert view["saved"] and view["saved_head_revision_id"] == head
        receipt = view["state"]["receipts"][0]
        assert canonical_hash(receipt) == digest
        _verify_native(server, scope, view, tables, opening_event=receipt["result"]["entry"]["opening_public_event"])
        assert "opening_entry_required:W2" in view["transition_blockers"]
        first, second = view["state"]["rankings"]
        pending = view["pending_opening_entry"]
        assert pending["week"] == 2 and pending["requires_live_decisions"]
        assert pending["operations"]["qualification"] == list(OPENING_MAIN[:2])
        assert pending["operations"]["main_close"] == [OPENING_MAIN[2]]
        assert pending["operations"]["main_open"] == ["FAX-ACCEPT-WT-012"]
        assert pending["qualification_rankings"] == {eid: canonical_hash(first) for eid in OPENING_MAIN[:2]}
        assert pending["main_closing_ranking"] == canonical_hash(second) != canonical_hash(first)
        path = url.removesuffix("/calendar-tour") + "/packages/fax-opening/"
        _http(path + "adoptions?expected_revision_id=" + head, expected=409)
        print("Verified W2", head, view["tour_fingerprint"], pending, flush=True)


def _verify_joint(tmp_path, scope, head, digest):
    with _restart(tmp_path) as server:
        _joint(server, scope, head, execute=False, prior=digest)


def _verify_closures(entry, view):
    assert entry["schema_version"] == "fax_opening_week.v1"
    assert entry["main_opening"]["ranking_fingerprint"] is None
    assert [r["event_id"] for r in entry["preannounced_hosts"]] == [
        f"FAX-ACCEPT-WT-{i:03d}" for i in range(3, 12)
    ]
    a, b = entry["main_closures"]
    assert (a["event_id"], b["event_id"]) == ("FAX-ACCEPT-WT-009", "FAX-ACCEPT-WT-010")
    assert a["ranking_fingerprint"] == b["ranking_fingerprint"] == canonical_hash(view["state"]["rankings"][0])
    assert a["ranking_authority_fingerprint"] != b["ranking_authority_fingerprint"]
    return a, b


def _verify_decisions(entry):
    import json
    from beta_engine.application.native_entry_validation import NativeEntryResolution

    resolved = NativeEntryResolution.model_validate_json(json.dumps(entry["validation"]))
    batch = resolved.to_validated_entry_slot().to_submission_batch()
    assert entry["submission_batch_fingerprint"] == batch.fingerprint
    q = [s for s in batch.submissions if s.event_id == "FAX-ACCEPT-WT-008"]
    m = [s for s in batch.submissions if s.event_id == "FAX-ACCEPT-WT-011"]
    assert len(m) == entry["main_opening"]["application_count"] > 0
    assert len(q) == entry["qualification_count"] > 0
    assert len(m) + len(q) == len(batch.submissions)
    assert all(s.entry_window == "qualification" for s in q)
    assert all(s.entry_window == "main" for s in m)
    assert all(s.submission_week.ordinal == 0 for s in batch.submissions)
    field = entry["field"]
    assert len(field["direct_main_player_ids"]) == 26 and len(field["qualification_player_ids"]) == 24
    assert 50 + len(field["below_qualification_cut_player_ids"]) == entry["main_count"] + len(q)
    return q, m


def _verify_public_event(entry, viewer):
    import json

    event, = _http(viewer)["public_events"]
    assert event == entry["opening_public_event"]
    assert event["announced_edition_ids"] == ["FAX-ACCEPT-WT-012"]
    assert event["week"]["week"] == 1 and event["main_open"]["week"] == 2 and event["play_week"]["week"] == 9
    assert "ranking" not in json.dumps(event) and "player_id" not in json.dumps(event)
    return event


def _joint(server, scope, head, *, execute, prior=None):
    from tests.api.test_fax_native_opening import _execute

    url = _tour(server, scope)
    viewer = server.base_url + "/viewer/runs/" + scope["run_id"] + "/calendar-tour?week_ordinal=0"
    view = _http(url)
    assert view["saved_head_revision_id"] == head
    if execute:
        assert not _http(viewer)["public_events"]
        view = _execute(url, view, "resolve-live-entry", "joint-w1",
                        data={"scope": "fax-opening-week.v1"})
        assert not _http(viewer)["public_events"]
        head = _save(url, view)
    receipt, = view["state"]["receipts"]
    entry = receipt["result"]["entry"]
    a, b = _verify_closures(entry, view)
    q, m = _verify_decisions(entry)
    assert "opening_entry_required:W1" not in view["transition_blockers"]
    event = _verify_public_event(entry, viewer)
    digest = canonical_hash(receipt)
    print("Joint W1", head, "008 Q", len(q), "009 + 010", a["archived_main_count"], b["archived_main_count"],
          "011 Main", len(m), "012 public", event["name"], digest, flush=True)
    if not execute:
        assert prior == digest
        _http(url + "/preview", command(view, "resolve-live-entry", name="repeat",
                                         data={"scope": "fax-opening-week.v1"}), expected=409)
        plans = _http(url.removesuffix("/calendar-tour") + "/packages/fax-opening/adoptions?expected_revision_id=" + head)
        assert [p["event_id"] for p in plans] == [f"FAX-ACCEPT-WT-{i:03d}" for i in (1, 2, 3)]
        first = _execute(url, view, "adopt-saved-draw", "first-draw", data=plans[0])
        assert first["state"]["receipts"][0] == receipt
        _save(url, first)
    return head, digest
