"""Exercise reviewed W52 profiles through managed HTTP only, in a disposable private installation."""
import argparse
from collections import defaultdict
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import perf_counter

from tests.api.test_gen2_managed_split_template import EVENT, PROFILE, _admit
from tests.api.test_gen2_managed_w52 import KEY, _review
from tests.api.test_gen2_ordinary_template_best_n import _replay_from_root
from tests.api.test_gen2_ordinary_template_large_campaign import (
    _campaign, _check_ranked_points, _record_active_awards, _verify_awards,
)
from tests.support.gen2_managed import call, played_evidence, route, serve_managed
from tests.support.gen2_native import NativeCareer
from tools.gen2_managed_auto_runner import ManagedTour, Policy, position, run, stable_saved_position

# Zero-based target ordinals, each immediately after Save. 8 is the W9 Draw.
CHECKS = {
    "split": (8, 10, 52, 53),
    "atp": (8, 10, 52, 55, 57),
    # S2 W10 and W11 straddle the expiry of the first S1 title.
    "atp-full": (8, 10, 52, 55, 57, 61, 62, 104),
}
ATP_MATCHES = {8: 0, 10: 239, 52: 965, 55: 965, 57: 1204, 61: 1204, 62: 1204, 104: 1986}


def _copy_db(source, target):
    if source.is_symlink() or not source.is_file():
        raise ValueError("Expected private managed database")
    target.touch(mode=0o600, exist_ok=False)
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as src:
        with closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
            assert dst.execute("PRAGMA quick_check").fetchall() == [("ok",)]


def _copy_stopped(root, dest):
    """Only for the just-created, stopped, single-Run test installation."""
    database, = (root / "runs").glob("*/career.sqlite")
    if database.resolve() != database or root.resolve() != root:
        raise ValueError("Use the disposable test root directly")
    dest.mkdir(mode=0o700, exist_ok=False)
    (dest / "runs").mkdir(mode=0o700)
    copy = dest / database.relative_to(root)
    copy.parent.mkdir(mode=0o700)
    _copy_db(root / "catalogue.sqlite", dest / "catalogue.sqlite")
    _copy_db(database, copy)
    return copy


def _rows(rows):
    return [(row["rank"], row["player_id"], row["points"]) for row in rows]


def _verify_page(page, saved, offset):
    assert page["run_id"] == saved["run_id"] and page["viewer_branch_id"] == saved["branch_id"]
    assert page["revision_id"] == saved["saved_head_revision_id"]
    ranking = saved["state"]["rankings"][-1]
    assert page["ranking_week"] == ranking["week"]
    total = len(ranking["rows"])
    assert page["total_rows"] == total and page["offset"] == offset
    assert page["next_offset"] == (offset + 30 if offset + 30 < total else None)
    assert _rows(page["rows"]) == _rows(ranking["rows"][offset:offset+30])


def _viewer(client, saved):
    path = f"/viewer/gen2/runs/{saved['run_id']}/ranking"
    first = call(client, "GET", path, 200).json()
    _verify_page(first, saved, 0)
    pinned = f"{path}?revision_id={first['revision_id']}"
    size = len(saved["state"]["rankings"][-1]["rows"])
    for offset in range(30, size, 30):
        _verify_page(call(client, "GET", f"{pinned}&offset={offset}", 200).json(), saved, offset)
    return pinned, first


def _draw(view, target, split):
    if target not in (8, 55):
        return
    eid = EVENT if split else f"synthetic-large-{target // 52}-1"
    row, = [e for e in view["state"]["editions"] if e["edition"]["edition_id"] == eid]
    inputs = row["canonical_binding"]["draw_input"]
    assert inputs["event_id"] == eid
    if not split:
        assert len(inputs["qualification_player_ids"]) == 128
        assert len(inputs["main_seed_player_ids"]) == 32


def _check_publication(saved, target, earned):
    """The ten-event profile cannot hit Best 15, so every still-valid result must count."""
    ranking = saved["state"]["rankings"][-1]
    assert ranking["week"] == {"season_index": target // 52, "week": target % 52 + 1}
    retired = {row["player_id"] for row in saved["players"] if row["status"] == "retired"}
    positive = {row["player_id"] for row in ranking["rows"] if row["points"] > 0}
    assert positive == earned.keys() - retired
    _check_ranked_points(ranking, earned)
    if target in (61, 62):
        counted = {r["edition_id"] for row in ranking["rows"] for r in row["counted_results"]}
        assert ("synthetic-large-0-1" in counted) == (target == 61)
        assert "synthetic-large-1-1" in counted


def _completed(client, career, saved, target, split):
    url = route(career, "calendar-tour")
    if split:
        ids = [] if target < 10 else [EVENT]
        expected = 0 if target < 10 else 11
        fixtures = {}
    else:
        fixtures = {item.source.edition_id: item for item in _campaign().editions
                    if item.source.schedule.main[-1].week.ordinal < target}
        ids, expected = list(fixtures), ATP_MATCHES[target]
    matches = set()
    earned = defaultdict(dict)
    rallies = 0
    for eid in ids:
        evidence = played_evidence(client, url, saved, eid)
        if split:
            assert len(evidence["results"]) == 12
        else:
            item = fixtures[eid]
            awards = _verify_awards(item, evidence)
            _record_active_awards(earned, awards, eid, item.source.schedule.main[-1].week.ordinal, target)
        for match in evidence["matches"]:
            assert match["match_id"] not in matches and match["rally_count"] > 0
            matches.add(match["match_id"])
            rallies += match["rally_count"]
    assert len(matches) == expected
    if not split:
        _check_publication(saved, target, earned)
    return len(matches), rallies


def _leg(base, career, current, target):
    start = position(current)[0]
    assert start < target
    policy = Policy(current["saved_head_revision_id"], target, 1000, 231,
                    execute_reviewed=True, confirm_results=True,
                    expected_position=stable_saved_position(current), expected_receipt_ordinal=start)
    report = run(ManagedTour(base, career["run_id"], career["branch_id"]), policy)
    assert report["reason"] == "target_reached", (report["reason"], report["ordinal"], report.get("detail_code"))
    assert report["ordinal"] == target
    actions = [step["action"] for step in report["steps"]]
    assert actions.count("season-transition") == target // 52 - start // 52
    return report


def _tour(client, career):
    view = call(client, "GET", route(career, "calendar-tour"), 200).json()
    assert view["saved"] and view["run_id"] == career["run_id"] and view["branch_id"] == career["branch_id"]
    return view


def _hidden_future(client, saved):
    path = f"/viewer/gen2/runs/{saved['run_id']}/entry-history?edition_id="
    future = "synthetic-large-1-4"
    hidden = call(client, "GET", path + future, 200).json()
    unknown = call(client, "GET", path + "unknown-edition", 200).json()
    assert hidden == {**unknown, "edition_id": future} and hidden["rows"] == []


def _reopen(root, career, report, split, previous):
    with serve_managed(root) as (client, _, __):
        saved = _tour(client, career)
        assert stable_saved_position(saved) == report["saved_position"]
        assert saved["saved_head_revision_id"] == report["saved_head"]
        ordinal = report["ordinal"]
        assert position(saved)[0] == ordinal
        _draw(saved, ordinal, split)
        count, rallies = _completed(client, career, saved, ordinal, split)
        if previous:
            path, first = previous
            assert call(client, "GET", path, 200).json() == first
        publication = _viewer(client, saved)
        if not split and ordinal <= 57:
            _hidden_future(client, saved)
        assert stable_saved_position(_tour(client, career)) == report["saved_position"]
        print("Managed ordinal", ordinal, "matches", count, "rallies", rallies,
              "steps", len(report["steps"]), "head", report["saved_head"], flush=True)
        return publication


def exercise(directory, profile):
    started = perf_counter()
    root = directory / "managed"
    split = profile == "split"
    with serve_managed(root) as (client, _, __):
        career = _admit(client) if split else _review(client)
        assert career["profile_id"] == (PROFILE if split else KEY)
        birth = _tour(client, career)
        assert position(birth)[0] == 0
        opening = dict(run_id=career["run_id"], branch_id=career["branch_id"],
                       revision_id=birth["saved_head_revision_id"])
        expected = stable_saved_position(birth)
    previous = None
    for target in CHECKS[profile]:
        with serve_managed(root) as (client, base, _):
            current = _tour(client, career)
            assert stable_saved_position(current) == expected
            report = _leg(base, career, current, target)
            expected = report["saved_position"]
            assert stable_saved_position(_tour(client, career)) == expected
        dest = directory / f"after-{target}"
        database = _copy_stopped(root, dest)
        previous = _reopen(dest, career, report, split, previous)
        root = dest
    _replay_from_root(NativeCareer(database, opening), {"saved_head_revision_id": report["saved_head"]},
                      timeout=14400)
    print("Managed root Replay", profile, "seconds", round(perf_counter()-started, 2), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for the managed acceptance")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=CHECKS)
    with TemporaryDirectory(prefix="managed-w52-check-") as directory:
        exercise(Path(directory).resolve(), parser.parse_args().profile)
