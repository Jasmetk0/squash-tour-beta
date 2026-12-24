"""Actual signed one-slot lock, with the unmodified engine's own counterfactual Preview."""

import hashlib

import pytest

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.public_entry_forecast import (
    PublicEntryForecastPolicy,
)
from beta_engine.experiment_gen2.native_entry_lock import SCHEMA
from tests.api.test_gen2_native_entry_portfolio import entry_career, finish_due
from tests.support.gen2_http import call

pytestmark = pytest.mark.smoke


def pending(tour):
    return tour.view()["pending_auto_entry"]


def review_decision(tour):
    due = pending(tour)
    return tour.review("resolve-live-entry", due["command_id"], data=due["data"])


def impact(tour, review):
    return call("POST", tour.url + "/preview", 200, review["command"])["impact"]


def applications(result):
    return {(r["player_id"], r["edition_id"]): r for r in result["applications"]}


def prior(tour):
    reviewed = review_decision(tour)
    response = tour.execute(reviewed)
    tour.save()
    return response["entry"]["portfolio_result"]


def manual(tour, app, previous, *, operation="lock", expected=200, **wrong):
    target = pending(tour)
    week = tour.view()["state"]["week"]["week"] - 1
    return tour.review(
        "resolve-live-entry", f"native-portfolio:manual-{operation}:{week}:{target['data']['ordinal']}",
        data={"schema_version": SCHEMA, "operation": operation, "edition_id": app["edition_id"],
              "player_id": app["player_id"], "application_id": app["application_id"],
              "ordinal": target["data"]["ordinal"], "target_decision_id": target["command_id"],
              "previous_slot_fingerprint": canonical_hash(previous), **wrong}, expected=expected,
    )


def next_witness(tour, *, first_week=3):
    """Use only the actual engine preview; no patched decisions or interest scores."""
    for week in range(first_week, 7):
        assert tour.view()["state"]["week"]["week"] == week
        before = prior(tour)
        without_lock = impact(tour, review_decision(tour))["entry"]["portfolio_result"]
        candidates = [
            (key, app) for key, app in applications(before).items() if app["status"] == "provisional"
            and key[1] in ({"synthetic-portfolio-a"} if week < 5
                           else {"synthetic-portfolio-b"} if week == 5 else set())
            and applications(without_lock)[key]["status"] == "withdrawn"
        ]
        if candidates:
            return week, *candidates[0], before, without_lock
        prior(tour)
        tour.step("transition", f"open-w{week+1}")
        tour.save()
    raise AssertionError("Reviewed inputs did not produce an actual conflicting AI withdrawal")


@pytest.mark.parametrize("release, entry_result", (
    (False, None), (True, None), (True, "entry_portfolio_result.v2"),
), ids=("v1-lock-persists", "v2-explicit-release", "v2-explicit-release-entry-result-v2"))
def test_manual_portfolio_lock_is_scoped_and_replays(tmp_path, release, entry_result):
    # Both signed decision versions are exercised; the positive proof requires
    # their genuine, unchanged AI to have independently decided to withdraw.
    policy = PublicEntryForecastPolicy(
        schema_version="public_entry_forecast_policy.v1", observation_count=2, minimum_observations=1,
        admission_weight=0.25, sporting_gain_weight=0.5, minimum_admission_rate=0,
    ) if release else None
    career = entry_career(tmp_path, forecast_policy=policy, entry_result=entry_result)
    with career.serve() as tour:
        for week in (1, 2):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        week, who, app, before, predicted = next_witness(tour)
        assert applications(predicted)[who]["status"] == "withdrawn"
        original = tour.view()
        for wrong in (
            {"target_decision_id": "foreign-slot"}, {"application_id": "0" * 64},
            {"edition_id": "foreign"}, {"previous_slot_fingerprint": "f" * 64},
        ):
            manual(tour, app, before, expected=409, **wrong)
        manual(tour, app, before, operation="unlock", expected=409)
        assert tour.view() == original
        reviewed = manual(tour, app, before)
        locked = tour.execute(reviewed)
        assert tour.execute(reviewed) == locked
        assert locked["manual_entry_lock"]["provenance"] == "manual"
        assert locked["manual_entry_lock"]["application"] == app
        assert tour.view()["entry_portfolio"] == original["entry_portfolio"]
        manual(tour, app, before, operation="unlock", expected=409)
        signed = tour.save()
        assert signed["entry_portfolio"] == original["entry_portfolio"]
        assert signed["pending_auto_entry"] == original["pending_auto_entry"]
        assert tour.execute(reviewed) == locked
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == signed["saved_head_revision_id"]
        actual = review_decision(tour)
        if release:
            while_locked = impact(tour, actual)["entry"]
            assert applications(while_locked["portfolio_result"])[who] == {**app, "locked_through": [week - 1, 2]}
            assert while_locked["manual_lock_fingerprint"] == locked["manual_entry_lock_fingerprint"]
            unlocked = tour.execute(manual(tour, app, before, operation="unlock"))
            assert unlocked["manual_entry_lock"]["bound_lock_fingerprint"] == locked["manual_entry_lock_fingerprint"]
            tour.save()
            tour.execute(actual, expected=409)  # Previous reviewed lock-bearing HEAD is stale.
            actual = review_decision(tour)
        decision = tour.execute(actual)["entry"]
        result = applications(decision["portfolio_result"])[who]
        if release:
            assert result == applications(predicted)[who]
            assert "manual_lock_fingerprint" not in decision
        else:
            assert result == {**app, "locked_through": [week - 1, 2]}
            assert decision["manual_lock_fingerprint"] == locked["manual_entry_lock_fingerprint"]
        saved = tour.save()
        tour.step("transition", f"open-w{week+1}")
        after_week = tour.save()
        assert after_week["state"]["week"]["week"] == week + 1
        # The next decision cannot inherit the optional authority.
        next_decision = tour.execute(review_decision(tour))["entry"]
        assert "manual_lock_fingerprint" not in next_decision
        later = tour.save()
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == later["saved_head_revision_id"]
        assert tour.revision(saved["saved_head_revision_id"])["is_branch_head"] is False
    checksum = hashlib.sha256(career.database.read_bytes()).hexdigest()
    audit = career.audit()
    assert audit["head"] == later["saved_head_revision_id"]
    assert hashlib.sha256(career.database.read_bytes()).hexdigest() == checksum
    print(f"release={release} W{week} actual AI withdrawal witness, audited {audit['steps']} commands")
