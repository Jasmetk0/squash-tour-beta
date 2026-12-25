"""Exercise an actual positive Turn Pro decision after a native L5 Fork."""

import json

import pytest

from beta_engine.domain.players.turn_pro import PlayerTurnProDecision
from beta_engine.domain.players.turn_pro_model import (
    TurnProModelPolicy,
    verify_turn_pro_decision_evidence,
)
from tests.support.gen2_http import call
from tests.support.gen2_native import NativeScenario


def _preview(tour, name):
    request = tour.review("transition", name, seed=231)
    preview = call("POST", tour.url + "/preview", 200, request["command"])
    assert preview["preview_fingerprint"] == request["expected_preview_fingerprint"]
    return request, preview["impact"]


def _new_professionals(impact, career):
    model = TurnProModelPolicy.model_validate_json(json.dumps(impact["turn_pro_model"]))
    rows = {
        row["player_id"]: row["tie_break_token"]
        for row in impact["lifecycle"]["players"]
        if row.get("tour_entry_week") == impact["target_week"]
    }
    decisions = impact["turn_pro_decisions"]
    assert rows and len(rows) == len(decisions)
    assert set(rows) == {item["player_id"] for item in decisions}
    for item in decisions:
        decision = PlayerTurnProDecision.model_validate_json(json.dumps(item))
        assert decision.run_id == career.run
        assert decision.branch_id == career.source
        assert decision.evidence is not None
        verify_turn_pro_decision_evidence(decision, policy=model, seed=231)
        assert decision.effective_week.model_dump(mode="json") == impact["target_week"]
        assert rows[decision.player_id] == decision.tie_break_token
    return rows


def _play(career, branch):
    with career.serve(branch=branch) as tour:
        request, impact = _preview(tour, "start-" + branch)
        tokens = _new_professionals(impact, career)
        result = tour.execute(request)
        assert tour.execute(request) == result
        saved = tour.save()
    with career.serve(branch=branch) as reopened:
        head = saved["saved_head_revision_id"]
        assert reopened.view()["saved_head_revision_id"] == head
        _, later = _preview(reopened, "later-" + branch)
        players = {p["player_id"]: p for p in later["lifecycle"]["players"]}
        for player, token in tokens.items():
            assert players[player]["tour_entry_week"] == impact["target_week"]
            assert players[player]["tie_break_token"] == token
    return head, (impact["turn_pro_decisions"], tokens, saved["players"], saved["state"]["rankings"])


@pytest.mark.smoke
def test_fork_preserves_positive_turn_pro_evidence_and_unranked_order(tmp_path):
    career = NativeScenario(population=64, width=4, seed=802).create(tmp_path / "fork.sqlite")
    assert career.opening["command"]["weekly_rng"] == "logical-week.v2"
    child = "same-sport"
    career.fork(branch=child, revision="fork-at-opening")
    original, expected = _play(career, career.source)
    forked, actual = _play(career, child)
    assert original != forked
    assert actual == expected
    for branch, revision in ((career.source, original), (child, forked)):
        report = career.audit(branch=branch)
        assert report["head"] == revision and report["steps"] == 1
