"""Opt-in final prestart Main and a clean handoff to W1. No W1 Q emulation."""

import json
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
from tests.api.test_calendar_tour_flow import command
from tests.api.test_fax_native_opening import _digest, _execute, _http, _restart, _save, _tour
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


def _verify_publications(packages):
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
    return pubs


def _main_applications(packages):
    relevant = [e for e in packages.entities if e.payload.get("event_id") == FIRST_LIVE]
    assert not any(e.entity_kind in {"fax_following_field.v1", "fax_opening_draw.v1"} for e in relevant)
    actions = [e.payload for e in relevant if e.entity_kind == "prestart_participation.v1"]
    assert actions and all(
        a["action"] == "main" and a["effective"]["year_week"] == 35
        and a["known_publication_fingerprint"] is None for a in actions
    )
    return actions


def _verify_submissions(revision, scope, actions):
    submissions = [s for s in load_saved_application_submissions(revision.payload, **scope)
                   if s.event_id == FIRST_LIVE]
    assert len(submissions) == len(actions) == len({s.player_id for s in submissions})
    assert {s.player_id for s in submissions} == {a["player_id"] for a in actions}
    assert all(s.entry_window == "main" and s.submission_week.ordinal == -2 for s in submissions)


def _check_saved(server, scope, head):
    revision = server.app.state.runtime.repository.get_branch_saved_revision(revision_id=head)
    packages = load_saved_run_package_state(revision.payload, **scope)
    assert following_plan(packages) == EIGHT_MAIN
    (life,) = load_saved_lifecycle(revision.payload, **scope)
    pubs = _verify_publications(packages)
    last = pubs[-1]
    actions = _main_applications(packages)
    _verify_submissions(revision, scope, actions)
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
def test_008_live_qualification_save_and_restart(tmp_path, monkeypatch):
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
    with _restart(tmp_path) as server:
        saved, result = _commit_qualification(server, scope, head, digest, tmp_path, monkeypatch)
    child = multiprocessing.get_context("spawn").Process(
        target=_verify_closed, args=(tmp_path, scope, saved, canonical_hash(result), ranking)
    )
    child.start()
    child.join()
    assert child.exitcode == 0


def _commit_qualification(server, scope, head, digest, tmp_path, monkeypatch):
    from beta_engine.application import calendar_tour_service

    url = _tour(server, scope)
    view = _http(url)
    assert view["saved_head_revision_id"] == head
    before = _digest(tmp_path)
    cmd = command(view, "resolve-live-entry", name="first-live-entry")
    _http(url + "/preview", dict(cmd, data={"players": []}), 409)
    _http(url + "/preview", dict(cmd, expected_saved_head="stale"), 409)
    _http(url + "/preview", command(view, "adopt-saved-draw"), 409)
    preview = _http(url + "/preview", cmd)
    entry = preview["impact"]["entry"]
    assert entry["review_fingerprint"] == digest
    request = {
        "command": cmd,
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    }
    _http(url + "/execute", dict(request, expected_preview_fingerprint="0" * 64), 409)
    assert _digest(tmp_path) == before

    def stop_after_write(name):
        if name == "after_tour_write":
            raise ValueError("injected late fault")

    with monkeypatch.context() as patch:
        patch.setattr(calendar_tour_service, "_fault_injection_point", stop_after_write)
        assert "injected late fault" in str(_http(url + "/execute", request, 409))
    assert _digest(tmp_path) == before
    reply = _http(url + "/execute?include_inspection=true", request, 201)
    live = reply["inspection"]
    assert not live["saved"] and live["saved_head_revision_id"] == head
    assert reply["result"] == preview["impact"]
    assert live["state"]["receipts"][0]["result"]["entry"] == entry
    assert not live["state"]["editions"] and not live["next_slot"]
    after = _digest(tmp_path)
    assert _http(url + "/execute", request, 201) == reply["result"]
    _http(url + "/execute", dict(request, command=dict(cmd, audit_reason="changed")), 409)
    _http(url + "/preview", command(live, "resolve-live-entry", name="again"), 409)
    assert _digest(tmp_path) == after
    saved = _save(url, live)
    assert saved != head
    print("008 native entry Saved", saved, "Tour", live["tour_fingerprint"], flush=True)
    return saved, entry


def _verify_qualification(entry, revision, scope):
    from beta_engine.application.native_entry_validation import NativeEntryResolution

    slot = NativeEntryResolution.model_validate_json(json.dumps(entry["validation"]))
    batch = slot.to_validated_entry_slot().to_submission_batch()
    assert batch.fingerprint == entry["submission_batch_fingerprint"]
    main = {s.player_id for s in load_saved_application_submissions(revision.payload, **scope)
            if s.event_id == FIRST_LIVE}
    extra = {s.player_id for s in batch.submissions}
    assert len(main) == entry["main_count"]
    assert main.isdisjoint(extra) and len(extra) == entry["qualification_count"] > 0
    assert all(s.entry_window == "qualification" and s.submission_week.ordinal == 0
               for s in batch.submissions)
    field = entry["field"]
    direct = set(field["direct_main_player_ids"])
    q = set(field["qualification_player_ids"])
    below = field["below_qualification_cut_player_ids"]
    assert direct <= main and len(direct) == 26 and len(q) == 24
    assert (direct | q | set(below)) == main | extra
    assert len(direct) + len(q) + len(below) == len(main) + len(extra)
    assert entry["wild_cards"]["original_wild_card_player_ids"] == below[:2]
    print("008 verified", len(main), "Main", len(extra), "Q applications",
          len(direct), "direct", len(q), "Q", below[:2], "WC", flush=True)


def _verify_closed(tmp_path, scope, head, expected, ranking):
    with _restart(tmp_path) as server:
        url = _tour(server, scope)
        view = _http(url)
        assert view["saved"] and view["saved_head_revision_id"] == head
        assert "live_qualification_required:" + FIRST_LIVE not in view["transition_blockers"]
        assert _check_saved(server, scope, head) == ranking
        receipt, = view["state"]["receipts"]
        entry = receipt["result"]["entry"]
        assert canonical_hash(entry) == expected
        assert entry["draw_week"]["week"] == 5 and "draw" not in entry
        revision = server.app.state.runtime.repository.get_branch_saved_revision(revision_id=head)
        _verify_qualification(entry, revision, scope)
        _check_draw_contract(receipt, revision.payload, scope)
        _reject_changed_receipt(revision.payload)
        _http(url + "/preview", command(view, "resolve-live-entry", name="again"), 409)
        plans = _http(url.removesuffix("/calendar-tour")
                      + "/packages/fax-opening/adoptions?expected_revision_id=" + head)
        assert [p["event_id"] for p in plans] == [
            "FAX-ACCEPT-WT-001", "FAX-ACCEPT-WT-002", "FAX-ACCEPT-WT-003",
        ]
        first = _execute(url, view, "adopt-saved-draw", "first-draw", data=plans[0])
        assert first["state"]["receipts"][0] == receipt
        _save(url, first)


def _check_draw_contract(receipt, payload, scope):
    """Test the cutoff function with actual closed W1 evidence, not a played W5."""
    from copy import deepcopy

    from beta_engine.application.fax_first_live_qualification import _source
    from beta_engine.application.fax_live_entry_draw import live_draw_at_cutoff

    state = load_saved_run_package_state(payload, **scope)
    opening = load_saved_lifecycle(payload, **scope)[0]
    _, binding = _source(state, opening.week)
    cutoff = dict(binding=binding, week=binding.timing.draw, slot_cursor=0)
    with pytest.raises(ValueError, match="Draw position"):
        live_draw_at_cutoff(receipt, **dict(cutoff, week=opening.week))
    with pytest.raises(ValueError, match="Draw position"):
        live_draw_at_cutoff(receipt, **dict(cutoff, slot_cursor=1))
    inputs, draw = live_draw_at_cutoff(receipt, **cutoff)
    assert (inputs, draw) == live_draw_at_cutoff(receipt, **cutoff)
    record = receipt["result"]["entry"]
    assert inputs.ranking_snapshot_fingerprint == binding.publication.fingerprint
    assert set(inputs.direct_main_player_ids) == set(record["field"]["direct_main_player_ids"])
    assert set(inputs.qualification_player_ids) == set(record["field"]["qualification_player_ids"])
    assert set(inputs.wild_card_player_ids) == set(record["wild_cards"]["original_wild_card_player_ids"])
    altered = deepcopy(receipt)
    altered["result"]["entry"]["submission_batch_fingerprint"] = "0" * 64
    with pytest.raises(ValueError, match="opening validation"):
        live_draw_at_cutoff(altered, **cutoff)
    print("008 draw contract", draw.fingerprint, "no live W5 asserted", flush=True)


def _reject_changed_receipt(payload):
    """Rehash the outer Tour on an in-memory copy. Replay must reject a changed cut."""
    from copy import deepcopy

    from beta_engine.infrastructure.db.calendar_native_competition import verify_competition_payload
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json

    content = payload["content"]
    checkpoint = parse_checkpoint_json(json.dumps(content["calendar_player_sporting_checkpoint"]["state"]))
    component = deepcopy(content["calendar_tour_authority"])
    entry = component["state"]["receipts"][0]["result"]["entry"]
    entry["field"]["qualification_player_ids"].reverse()
    component["fingerprint"] = canonical_hash(component["state"])
    changed = dict(payload, content=dict(content, calendar_tour_authority=component))
    with pytest.raises(ValueError, match="confirmation/result does not rebuild"):
        verify_competition_payload(changed, checkpoint)
