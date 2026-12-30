"""Real managed HTTP/SQLite W52, including the complete original-root audit."""

import json
import subprocess
from collections import Counter
from time import perf_counter

import pytest

from tests.api.test_gen2_chronological_w52 import ORDERED, SOURCE
from tests.support.gen2_http import invoke
from tests.support.gen2_managed import call, create, route, serve_managed
from tests.support.gen2_portable_support import managed_fork_http
from tests.support.managed_w52_acceptance import (
    CHECKS, _check_reopened, _completed, _record_position, _tour, stable_saved_position,
)
from tools.gen2_managed_auto_runner import ManagedTour, Policy, position, run as advance


class _ObservedTour(ManagedTour):
    """Use the production runner's ordinary HTTP limits and inspect Saved draws."""

    def __init__(self, base, career, evidence):
        super().__init__(base, career["run_id"], career["branch_id"])
        self.evidence = evidence

    def request(self, operation="", payload=None, *, snapshot=None):
        value, token = super().request(operation, payload, snapshot=snapshot)
        if not operation and value["saved"]:
            _record_position(self.evidence, value)
        return value, token


def _leg(base, career, current, target, evidence):
    start = position(current)[0]
    policy = Policy(current["saved_head_revision_id"], target, 1000, 231,
                    execute_reviewed=True, confirm_results=True,
                    expected_position=stable_saved_position(current), expected_receipt_ordinal=start)
    report = advance(_ObservedTour(base, career, evidence), policy)
    assert report["reason"] == "target_reached" and report["ordinal"] == target, (
        report["reason"], report["ordinal"], report.get("detail_code"),
    )
    actions = Counter(step["action"] for step in report["steps"])
    assert actions["season-transition"] == target // 52 - start // 52
    assert actions["transition"] + actions["season-transition"] == target - start
    return report


def _fork_and_restore(root, run, checkpoints):
    # Fork after the first S2 publication and restore to a different week in S1.
    origin, target, final = (checkpoints[i] for i in (57, 10, 104))
    with serve_managed(root) as (client, _, __):
        fork = managed_fork_http(client, route(run, "calendar-tour"), command_id="fork-second-season",
                                 display_name="Second path", target_rev=origin["head"])
        branch = {**run, "branch_id": fork["branch_id"]}
        assert _tour(client, branch)["tour_fingerprint"] == origin["tour"]
        url = route(branch, "calendar-tour") + "/saved-revisions/" + target["head"] + "/restore"
        review = call(client, "GET", url + "-preflight", 200)
        payload = {**review.json()["review"], "explicit_confirmation": True}
        receipt = call(client, "POST", url, 201, data=payload, snapshot=review.headers["X-Gen2-Managed-Snapshot"]).json()
    with serve_managed(root) as (client, _, __):
        restored = _tour(client, branch)
        assert restored["saved_head_revision_id"] == receipt["saved_revision"]["revision_id"]
        assert restored["tour_fingerprint"] == target["tour"]
        assert _completed(client, branch, restored, 10, False) == (target["matches"], target["rallies"])
        assert stable_saved_position(_tour(client, run)) == final["position"]


def _audit(database, run, original, final, steps):
    process = subprocess.run(
        invoke("audit", database, "--run", run["run_id"], "--branch", run["branch_id"]),
        check=True, stdout=subprocess.PIPE, text=True, timeout=1_200,
    )
    audit = json.loads(process.stdout)
    assert audit["anchor"] == "not-used" and audit["started_at"] == original
    assert audit["head"] == final and audit["steps"] == audit["revisions"] == steps
    print("W52 chronological Replay", audit, flush=True)


@pytest.mark.long_season
def test_chronological_eight_large_fields_managed_http_restart_replay_fork_restore(tmp_path):
    root = tmp_path / "managed"
    evidence, checkpoints, actions = {}, {}, Counter()
    report = previous = None
    for target in (*CHECKS["atp-full"], None):
        with serve_managed(root) as (client, base, _):
            if report is None:
                profile = call(client, "GET", f"/admin/gen2/profiles/{ORDERED}", 200).json()
                assert profile["source_fingerprint"] == SOURCE
                run = create(client, "Synthetic native W52", ORDERED, "ordered-two-seasons")
                assert run["profile_id"] == ORDERED
            current = _tour(client, run)
            if report is None:
                original = current["saved_head_revision_id"]
            else:
                previous, outcome = _check_reopened(client, run, current, report, evidence, previous)
                checkpoints[outcome["ordinal"]] = outcome
            if target is None:
                break
            started = perf_counter()
            report = _leg(base, run, current, target, evidence)
            actions.update(step["action"] for step in report["steps"])
            assert stable_saved_position(_tour(client, run)) == report["saved_position"]
            print(f"W52 chronological ordinal={target} elapsed={perf_counter()-started:.3f}s", flush=True)
    assert set(evidence["frozen"]) == {item["edition_id"] for item in profile["edition_portfolio"]}
    assert actions["confirm-result"] == 10 and actions["season-transition"] == 2
    assert checkpoints[104]["matches"] == 1986
    database, = root.rglob("career.sqlite")
    _audit(database, run, original, report["saved_head"], actions.total())
    _fork_and_restore(root, run, checkpoints)
