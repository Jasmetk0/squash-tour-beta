"""Private budget and sensitivity checks with invented physical IDs and sizes."""
from copy import deepcopy
import io
import json
import sys

import pytest

from tools import phase8_budget as budget

pytestmark = pytest.mark.smoke

PACK = "1" * 64
CATALOG = "2" * 64


def _inventory():
    record = dict(id="synthetic", size=140, kind="pack", previous_bytes=60,
                  charged_bytes=200, sha256=PACK)
    return dict(coverage=dict.fromkeys(budget.SCOPES, True), account_free_bytes=budget.LIMIT,
                reserved_bytes=40, staging_bytes=25, files=[
                    record, record.copy(),
                    dict(record, id="copy", kind="archive", charged_bytes=155),
                    dict(id="temp", size=8, kind="temporary", previous_bytes=0, charged_bytes=10),
                ])


def _plan(inventory, candidates=None, reuse_ids=None):
    if candidates is None:
        candidates = {PACK: 140, CATALOG: 8}
    return budget.plan(inventory, candidates, logical_bytes=10**12,
                       local_bytes=10**11, reuse_ids=reuse_ids)


def test_dry_run_counts_physical_files_versions_and_transient_peak():
    inventory = _inventory()
    original = deepcopy(inventory)
    report = _plan(inventory, reuse_ids={PACK: "synthetic"})
    assert report["allowed"]
    assert report["by_kind"] == {"pack": 200, "archive": 200, "temporary": 10}
    assert report["physical_files"] == 3
    assert report["previous_bytes_included"] == 120
    assert report["physical_bytes"] == 410
    assert report["reused_bytes"] == 140
    assert report["delta_bytes"] == 8
    assert report["projected_bytes"] == 458
    assert report["peak_bytes"] == 483
    assert (report["logical_bytes"], report["local_bytes"]) == (10**12, 10**11)
    assert "synthetic" not in json.dumps(report)
    assert _plan(inventory)["delta_bytes"] == 148
    assert inventory == original


def test_each_missing_scope_blocks_even_with_zero_new_bytes():
    for key in budget.SCOPES:
        inventory = _inventory()
        inventory["coverage"][key] = 1  # truthy but not an explicit confirmation
        report = _plan(inventory, {})
        assert report["missing"] == [key] and not report["allowed"]
        assert report["observed_bytes"] == 410
        assert report["physical_bytes"] is None
    for key in _inventory():
        inventory = _inventory()
        del inventory[key]
        assert _plan(inventory)["reason"] == "inventory_incomplete"
    assert not _plan({})["allowed"]


@pytest.mark.parametrize("peak,advisory,allowed", [
    (23_999_999_999, None, True), (24_000_000_000, "notice", True),
    (27_000_000_000, "warning", True), (29_999_999_999, "warning", True),
    (30_000_000_000, "warning", False), (30_000_000_001, "warning", False),
])
def test_shared_project_limit_includes_transient_amplification(peak, advisory, allowed):
    inventory = _inventory()
    inventory["reserved_bytes"] = peak - 410 - 148 - 25
    report = _plan(inventory)
    assert report["peak_bytes"] == peak
    assert report["allowed"] is allowed
    assert report["proposed_advisory"] == advisory
    if not allowed:
        assert report["reason"] == "project_limit"


def test_account_space_is_an_independent_limit():
    inventory = _inventory()
    inventory["account_free_bytes"] = 148 + 40 + 25 - 1
    assert _plan(inventory)["reason"] == "account_space"
    inventory["account_free_bytes"] += 1
    assert _plan(inventory)["allowed"]


def test_refuse_contradictions_unverified_reuse_and_bad_amounts():
    inventory = _inventory()
    for value in (True, -1, 0.1, "10", None, 0):
        with pytest.raises(ValueError):
            _plan(inventory, {PACK: value})
    for candidates, claims in [
        ({PACK: 140}, {PACK: "copy"}), ({PACK: 140}, {PACK: "missing"}),
        ({PACK: 141}, {PACK: "synthetic"}), ({CATALOG: 140}, {CATALOG: "synthetic"}),
        ({}, {PACK: "synthetic"}), ({"bad": 1}, {}),
    ]:
        with pytest.raises(ValueError):
            _plan(inventory, candidates, claims)
    for change in (dict(size=141), dict(charged_bytes=True), dict(previous_bytes=-1),
                   dict(kind="stale"), dict(id="../elsewhere"), dict(extra_cost=10)):
        changed = _inventory()
        changed["files"][0].update(change)
        with pytest.raises(ValueError):
            _plan(changed)


def test_cli_rejects_duplicate_fields_and_exposes_only_aggregates(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["budget", "dry-run"])
    payload = dict(inventory=_inventory(), candidates={PACK: 140}, logical_bytes=140, local_bytes=200)
    plain = json.dumps(payload)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(plain.encode())))
    assert budget._main()["allowed"]
    duplicate = plain[:-1] + ', "inventory": {}}'
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(duplicate.encode())))
    with pytest.raises(SystemExit, match="blocked"):
        budget._main()


def test_growth_scenarios_share_only_first_season_per_career():
    study = budget.scenarios()
    assert study["years"] == [1, 2, 5, 10, 25, 50]
    assert study["measured_l5"] == {"players": 1000, "W2-open": 15933440, "S2-W2": 575021056}
    rows = study["rows"]
    assert rows[0]["append_only_bytes"][0] == (
        budget.END + budget._index_allowance(budget.START) + budget._index_allowance(budget.END)
    )
    for column in ("append_only_bytes", "rewrite_1pct_bytes", "stress_5pct_bytes", "full_snapshots_bytes"):
        one, two, fork = (rows[i][column] for i in (1, 4, 6))
        assert two == [2 * n for n in one]
        assert fork == [one[0] + 3 * (n - one[0]) for n in one]
        assert rows[3][column][-1] > one[-1] > rows[0][column][-1]
        assert rows[7][column][-1] < one[-1] < rows[8][column][-1]
    assert rows[1]["rewrite_1pct_bytes"] == [
        587012514, 1184775348, 3138452111, 6929207581, 22311180496, 61313490336,
    ]
