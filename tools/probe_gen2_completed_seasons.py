"""Diagnose completed seasons one Save past the W6 rollover, on fresh synthetic data.

Run with PYTHONPATH=src:. and BETA_ENGINE_MATCH_WORKERS=0. Exit 1 and print
the different values if the two HTTP projections disagree with persisted history.
"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tests.api.gen2_season_pair import (
    ReplayCounts,
    TourOperation,
    audit_replay,
    commit,
    heads,
    play_to_boundary,
    prepare_pair,
    reopen,
    servers,
    verify_history,
)


def season_indices(pair):
    stock, ledger = pair
    return {"saved_v2": stock["saved_completed_seasons"], "l5": ledger["saved_completed_seasons"]}


def probe(directory):
    pair, initial = prepare_pair(directory)
    with servers(pair) as urls:
        _, boundary = play_to_boundary(urls, initial)
        rollover = tuple(step.saved for step in boundary)
        stock, ledger = (
            commit(url, view, TourOperation("transition", "s2-week-2"))
            for url, view in zip(urls, rollover, strict=True)
        )
        assert stock.preview["impact"] == ledger.preview["impact"]
        assert stock.result == ledger.result
        saved = stock.saved, ledger.saved
        for view in saved:
            assert view["state"]["week"] == {"season_index": 1, "week": 2, "calendar": view["run_calendar"]}
    with servers(pair) as urls:
        restarted = reopen(urls, saved)
    records = verify_history(pair, saved)
    assert records["closed_seasons"] == [0] and records["life_health_weeks"] == 8
    audit = audit_replay(
        pair, initial["saved_head_revision_id"], heads(saved)[1], ReplayCounts(steps=8, revisions=8)
    )
    return {
        "seed_sha256": pair.seed_sha256,
        "s2w1": season_indices(rollover),
        "s2w2": season_indices(saved),
        "draft_versions": {
            "before_restart": [view["draft_version"] for view in saved],
            "restarted": [view["draft_version"] for view in restarted],
        },
        "s2w2_restarted": season_indices(restarted),
        "persisted": records,
        "replay": audit,
    }


def main():
    with TemporaryDirectory(prefix="gen2-season-probe-") as directory:
        report = probe(Path(directory))
    expected = report["persisted"]["closed_seasons"]
    mismatch = any(actual != expected for actual in report["s2w2"].values())
    print("GEN2_COMPLETED_SEASONS " + json.dumps({**report, "mismatch": mismatch}, sort_keys=True))
    return int(mismatch)


if __name__ == "__main__":
    raise SystemExit(main())
