"""Actual loopback managed Gen II API and signed SQLite acceptance of the bounded CLI."""

import json
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from tests.api.test_gen2_managed_profiles import _operate
from tests.support.gen2_http import run_cli
from tests.support.gen2_managed import call, create, route, serve_managed
from tools.gen2_managed_auto_runner import (
    Control,
    ManagedTour,
    Policy,
    Stop,
    http_detail_code,
    package_entry,
    run,
    safe_blockers,
)

SCRIPT = Path(__file__).resolve().parents[2] / "tools/gen2_managed_auto_runner.py"


def invoke(base, career, head, *, budget, flags=(), expected=0, target=7):
    response = subprocess.run([sys.executable, str(SCRIPT), base, career["run_id"], career["branch_id"],
                               "--target-ordinal", str(target), "--max-steps", str(budget),
                               "--expected-head", head, "--seed", "231", *flags],
                              check=False, capture_output=True, text=True, timeout=120)
    assert response.returncode == expected, (response.stdout, response.stderr)
    return json.loads(response.stdout)


def test_native_auto_entry_resume_real_cli_reopen_ranking_and_full_replay(tmp_path):
    root = tmp_path / "owned"
    authorize = ("--execute-reviewed",)
    with serve_managed(root) as (client, base, _):
        career = create(client, "Bounded automatic Q and Main", "synthetic-w52-auto-entry-v1", "bounded-runner")
        url = route(career, "calendar-tour")
        birth = call(client, "GET", url, 200).json()
        head = birth["saved_head_revision_id"]
        dry = invoke(base, career, head, budget=4, expected=2)
        assert dry["reason"] == "execution_authorization_required"
        assert call(client, "GET", url, 200).json() == birth
        first = invoke(base, career, head, budget=4, flags=authorize)
        assert first["reason"] == "step_budget" and first["ordinal"] == 3
        assert [x["action"] for x in first["steps"]] == ["resolve-live-entry", "transition", "transition", "transition"]
        stale = invoke(base, career, head, budget=20, flags=authorize, expected=2)
        assert stale["reason"] == "saved_head_changed" and stale["steps"] == []
    with serve_managed(root) as (client, base, _):
        play = invoke(base, career, first["saved_head"], budget=20, flags=authorize, expected=2)
        assert play["reason"] == "result_confirmation_required", play
        assert play["ordinal"] == 6
        assert sum(x["action"] == "next-slot" for x in play["steps"]) == 4
        prior = call(client, "GET", url, 200).json()
        assert prior["saved"] and len(prior["edition_evidence"][play["edition_id"]]["matches"]) == 6
    with serve_managed(root) as (client, base, _):
        finish = invoke(base, career, play["saved_head"], budget=2, flags=(*authorize, "--confirm-results"))
        assert finish["reason"] == "target_reached"
        assert [x["action"] for x in finish["steps"]] == ["confirm-result", "transition"]
        published = call(client, "GET", url, 200).json()
        edition = play["edition_id"]
        results = published["edition_evidence"][edition]
        assert len(results["results"]) == 7
        assert all(m["rally_count"] for m in results["matches"])
        counted = [row for player in published["state"]["rankings"][-1]["rows"]
                   for row in player["counted_results"] if row["edition_id"] == edition]
        assert len(counted) == 7
        stop = invoke(base, career, finish["saved_head"], budget=1, flags=authorize)
        assert stop["reason"] == "target_reached" and stop["steps"] == []
    (database,) = root.rglob("career.sqlite")
    replay = run_cli("audit", database, "--run", career["run_id"], "--branch", career["branch_id"])
    steps = first["steps"] + play["steps"] + finish["steps"]
    assert replay["anchor"] == "not-used" and replay["steps"] == len(steps) == 16
    assert len({item["command_id"] for item in steps}) == len(steps)
    assert replay["head"] == finish["saved_head"]


def test_manual_admission_and_existing_dirty_draft_cannot_be_bypassed(tmp_path):
    root = tmp_path / "owned"
    with serve_managed(root) as (client, base, _):
        career = create(client, "Manual admission required", "synthetic-w52-reviewed-campaign-v1",
                        "bounded-runner-manual-gate")
        url = route(career, "calendar-tour")
        head = call(client, "GET", url, 200).json()["saved_head_revision_id"]
        policy = Policy(head, 7, 10, 231, execute_reviewed=True, confirm_results=True)
        tour = ManagedTour(base, career["run_id"], career["branch_id"])
        stopped = run(tour, policy)
        assert stopped["reason"] == "review_required"
        assert any(item.startswith("configured_pair_saved_approval_required:") for item in stopped["blockers"])
        assert [item["action"] for item in stopped["steps"]] == ["transition"]

        automatic = create(client, "Externally edited Working Draft", "synthetic-w52-auto-entry-v1",
                           "bounded-runner-dirty-gate")
        auto_url = route(automatic, "calendar-tour")
        unchanged = call(client, "GET", auto_url, 200).json()
        pending = unchanged["pending_auto_entry"]
        _operate(client, auto_url, pending["command_id"], "resolve-live-entry", data={
            "schema_version": "native_qmain_auto_entry.v1",
            "stage": pending["stage"], "edition_id": pending["edition_id"],
        })
        draft = call(client, "GET", auto_url, 200).json()
        assert draft["saved"] is False
        report = run(ManagedTour(base, automatic["run_id"], automatic["branch_id"]),
                     Policy(unchanged["saved_head_revision_id"], 7, 10, 231, True, True))
        assert report["reason"] == "working_draft_requires_review" and report["steps"] == []
        assert call(client, "GET", auto_url, 200).json() == draft


@pytest.mark.parametrize("origin", ["http://localhost:9000", "http://127.0.0.1:9000/x",
                                   "http://127.0.0.1.example.org:9000", "http://alice@127.0.0.1:9000"])
def test_nonliteral_or_credentialed_origin_is_rejected(origin):
    with pytest.raises(ValueError, match="loopback"):
        ManagedTour(origin, "run", "branch")


def test_interleaved_confirmation_cannot_save_an_unrelated_draft(tmp_path):
    with serve_managed(tmp_path / "owned") as (client, base, _):
        career = create(client, "Pause before foreign draft", "synthetic-w52-auto-entry-v1",
                        "bounded-runner-foreign-draft")
        url = route(career, "calendar-tour")
        birth = call(client, "GET", url, 200).json()
        pending = birth["pending_auto_entry"]

        class InterleavedTour(ManagedTour):
            def request(self, operation="", payload=None, *, snapshot=None):
                response = super().request(operation, payload, snapshot=snapshot)
                if operation == "/preview":
                    _operate(client, url, pending["command_id"], "resolve-live-entry", data={
                        "schema_version": "native_qmain_auto_entry.v1",
                        "stage": pending["stage"], "edition_id": pending["edition_id"],
                    })
                return response

        report = run(InterleavedTour(base, career["run_id"], career["branch_id"]),
                     Policy(birth["saved_head_revision_id"], 7, 10, 231, True, True))
        assert report["reason"] == "http_rejected" and report["operation"] == "/execute"
        assert report["status"] == 409 and report["steps"] == []
        draft = call(client, "GET", url, 200).json()
        assert draft["saved"] is False
        assert draft["saved_head_revision_id"] == birth["saved_head_revision_id"]


def test_portfolio_contract_requires_exact_owned_slot_and_does_not_accept_extra_inputs():
    payload = {"schema_version": "native_entry_portfolio_slot.v1",
               "stage": "decide", "ordinal": 2, "edition_id": None}
    pending = {"edition_id": "entry-portfolio", "stage": "decide",
               "command_id": "native-portfolio:decide:3:2", "data": payload}
    assert package_entry(pending, 3) == ("resolve-live-entry", None, payload, pending["command_id"])
    for version in ("native_entry_portfolio_slot.v2", "native_entry_portfolio_slot.v3"):
        forecast = {**payload, "schema_version": version}
        assert package_entry({**pending, "data": forecast}, 3) == (
            "resolve-live-entry", None, forecast, pending["command_id"],
        )
        with pytest.raises(Stop, match="unknown_entry_stage"):
            package_entry({**pending, "stage": "schedule", "command_id": "native-portfolio:schedule:3:2",
                           "data": {**forecast, "stage": "schedule"}}, 3)
    with pytest.raises(Stop, match="unknown_entry_stage"):
        package_entry(pending, 4)
    for extra in ({"player_ids": ["unknown"]}, {"ordinal": True}, {"stage": "draw"}):
        with pytest.raises(Stop, match="unknown_entry_stage"):
            package_entry({**pending, "data": {**payload, **extra}}, 3)


def test_pause_after_confirmed_save_and_resume_by_exact_stable_position(tmp_path):
    root = tmp_path / "owned"
    control = Control()
    marker = tmp_path / "control"

    class PauseDuringExecute(ManagedTour):
        def request(self, operation="", payload=None, *, snapshot=None):
            value = super().request(operation, payload, snapshot=snapshot)
            if operation == "/execute":
                control.signal(signal.SIGINT, None)
            return value

    with serve_managed(root) as (client, base, _):
        career = create(client, "Pause only after committed Save", "synthetic-w52-auto-entry-v1",
                        "runner-cooperative-pause")
        url = route(career, "calendar-tour")
        birth = call(client, "GET", url, 200).json()
        head = birth["saved_head_revision_id"]
        tour = PauseDuringExecute(base, career["run_id"], career["branch_id"])
        paused = run(tour, Policy(head, 3, 5, 231, True), control=control)
        assert paused["reason"] == "paused"
        assert paused["saved_position"] and paused["saved_head"] != head
        assert [x["action"] for x in paused["steps"]] == ["resolve-live-entry"]
        live = call(client, "GET", url, 200).json()
        assert live["saved"] and live["saved_head_revision_id"] == paused["saved_head"]

    with serve_managed(root) as (client, base, _):
        head = paused["saved_head"]
        flag = ("--execute-reviewed",)
        invalid = invoke(base, career, head, budget=5, target=3,
                         flags=(*flag, "--expected-position", "0" * 64), expected=2)
        assert invalid["reason"] == "saved_position_mismatch" and invalid["steps"] == []
        assert invalid["saved_position"] is None
        marker.write_text("stop")
        stopped = invoke(base, career, head, budget=5, target=3,
                         flags=(*flag, "--expected-position", paused["saved_position"], "--control-file", str(marker)))
        assert stopped["reason"] == "stopped" and stopped["steps"] == []
        assert stopped["saved_position"] == paused["saved_position"]
        marker.unlink()
        resumed = invoke(base, career, head, budget=1, target=3,
                         flags=(*flag, "--expected-position", paused["saved_position"], "--control-file", str(marker)))
        assert resumed["reason"] == "step_budget" and resumed["ordinal"] == 1
        assert resumed["saved_position"] != paused["saved_position"]
        assert call(client, "GET", url, 200).json()["saved_head_revision_id"] == resumed["saved_head"]


def test_lost_save_response_is_not_a_verified_pause_or_safe_resume_token(tmp_path):
    with serve_managed(tmp_path / "owned") as (client, base, _):
        career = create(client, "Lost acknowledgement", "synthetic-w52-auto-entry-v1",
                        "runner-lost-save-ack")
        url = route(career, "calendar-tour")
        head = call(client, "GET", url, 200).json()["saved_head_revision_id"]

        class LoseAcknowledgement(ManagedTour):
            def request(self, operation="", payload=None, *, snapshot=None):
                response = super().request(operation, payload, snapshot=snapshot)
                if operation == "/save":
                    raise Stop("response_uncertain", operation=operation)
                return response

        result = run(LoseAcknowledgement(base, career["run_id"], career["branch_id"]),
                     Policy(head, 3, 5, 231, True))
        assert result["reason"] == "response_uncertain"
        assert result["requires_inspection"] is True and result["attempted_action"] == "resolve-live-entry"
        assert result["saved_position"] is None and result["steps"] == []
        saved = call(client, "GET", url, 200).json()
        assert saved["saved"] and saved["saved_head_revision_id"] != head


def test_block_reasons_report_known_codes_without_raw_private_diagnostics():
    assert http_detail_code({"detail": "Refresh the current Saved/Draft position"}) == "stale_managed_snapshot"
    assert http_detail_code({"detail": {"message": "Portfolio Draw requires its exact Official ranking"}}) == (
        "official_ranking_missing"
    )
    assert http_detail_code({"detail": {"message": "Unresolved player commitments: Editions A and /private/token"}}) == (
        "unresolved_entry_commitments"
    )
    assert http_detail_code({"detail": "/home/person/db.sqlite token=plaintext-secret"}) is None
    assert safe_blockers(["saved_health_baseline_missing", "configured_pair_saved_approval_required:synthetic-a",
                          "group_tie_resolution_required:/private/path", "secret token=24"]) == [
        "saved_health_baseline_missing", "configured_pair_saved_approval_required:synthetic-a",
        "group_tie_resolution_required", "other_managed_review_required",
    ]
