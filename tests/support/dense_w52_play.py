"""Run a bounded prefix or the complete synthetic season in a disposable Gen II career."""
import argparse
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from tests.api.test_gen2_ordinary_template_best_n import _check_counted_results, _play_segment, _replay_from_root
from tests.api.test_gen2_ordinary_template_large_campaign import _before_rollover, _cold_campaign_view, _verify_awards
from tests.api.test_gen2_ordinary_template_package import _create
from tests.api.test_gen2_rolling_w52_publications import FIRST, _opening
from tests.support.dense_w52 import campaign, preflight
from tests.support.dense_w52_draws import check_draws
from tests.support.dense_w52_memory import report_memory

# Week opened after each segment, one-based across both seasons.
STOPS = (3, 8, 11, 13, 15, 19, 23, 27, 31, 35, 39, 43, 47, 51, 53, 58)
TWO_SEASON_STOPS = STOPS + tuple(52 + week for week in STOPS if 11 <= week <= 53)


def _record_matches(matches, played):
    rallies = 0
    for match in matches:
        assert match["match_id"] not in played and match["rally_count"] > 0
        played.add(match["match_id"])
        rallies += match["rally_count"]
    return rallies


def _record_results(rows, entrants, awards, eid, completed, target):
    active = target - 1 - completed < 52
    for row in rows:
        pid = row["player_id"]
        assert pid not in entrants
        entrants.add(pid)
        if active:
            awards[pid].append((row["main_points"] + row["qualification_points"], completed, eid))


def _earned(view, items, target, ids):
    awards = defaultdict(list)
    played = set()
    entrants = defaultdict(set)
    rallies = 0
    for item in items:
        eid = item.source.edition_id
        completed = item.source.schedule.main[-1].week.ordinal + 1
        if completed >= target:
            continue
        evidence = view["edition_evidence"][eid]
        if eid not in FIRST:  # the opening verifies its repaired seats and awards before W3
            _verify_awards(item, evidence)
        rallies += _record_matches(evidence["matches"], played)
        _record_results(evidence["results"], entrants[completed], awards, eid, completed, target)
    assert played == ids
    return awards, rallies


def _check_publication(career, items, saved, target, ids):
    with career.serve(startup_timeout=300) as tour:
        report_memory("server-before-get", target, tour.process.pid)
        view = _cold_campaign_view(tour)
        report_memory("server-after-get", target, tour.process.pid)
        report_memory("client-after-get", target)
    assert view["saved_head_revision_id"] == saved["saved_head_revision_id"]
    assert view["tour_fingerprint"] == saved["tour_fingerprint"]
    ranking = view["state"]["rankings"][-1]
    assert ranking["week"] == {"season_index": (target-1)//52, "week": (target-1)%52+1}
    assert ranking["policy"]["best_n"] == 15
    awards, rallies = _earned(view, items, target, ids)
    retired = {row["player_id"] for row in view["players"] if row["status"] == "retired"}
    assert {row["player_id"] for row in ranking["rows"] if row["points"]} == awards.keys() - retired
    cut, counted = _check_counted_results(ranking, awards, items[0].source.schedule.calendar)
    if target >= 53:
        assert cut > 0
    if target >= 58:
        assert counted.isdisjoint(FIRST)
    if target == 105:
        second = {i.source.edition_id for i in items if i.source.schedule.main[-1].week.season_index == 1}
        assert counted and counted <= second
    print("Verified cold publication", target, "matches", len(ids), "rallies", rallies,
          "players over Best 15", cut, flush=True)


def _check_choices(request, decisions, target):
    expected = {item.profile.joint_entry.group_id for item in request.editions
                if item.profile.joint_entry and item.source.schedule.qualification[0].week.ordinal + 1 <= target}
    for key in expected:
        reviews = decisions[key]
        assert any(row.get("sample", 0) + row.get("score", 0) > 0 for row in reviews)
        assert any(row.get("protected", 0) > 0 for row in reviews)
    print("Verified player decisions through", target, sorted(expected), flush=True)


def open_dense(folder, early, request, population):
    career = _create(folder, request, players=population, entry_result="entry_portfolio_result.v2")
    print("Created", career.run, "players", population, flush=True)
    saved, _ = _opening(career, early, request)
    ids = {m["match_id"] for eid in FIRST for m in saved["edition_evidence"][eid]["matches"]}
    assert len(ids) == 98
    return career, saved, ids


def _cross_season_reference(saved, start, end, cross, prior):
    if end == 53:
        prior = _before_rollover(saved, cross)
        assert prior
    if start == 53:
        assert prior and saved["draw_rankings"][cross] == prior
    saved["prior_entry"] = prior
    return prior


def _segment_evidence(saved, ids, planned, end, decisions):
    check_draws(saved)
    assert ids.isdisjoint(saved["matches"])
    ids.update(saved["matches"])
    assert len(ids) == sum(n for week, n in planned.items() if week < end)
    for group, rows in saved["joint_decisions"].items():
        decisions[group].extend(rows)


def advance(career, request, planned, saved, ids, decisions, first, stop):
    stops = TWO_SEASON_STOPS if request.calendar.season_count == 3 else STOPS
    if first not in stops or stop not in stops or first >= stop:
        raise ValueError("Invalid dense W52 segment")
    cross, = [item.source.edition_id for item in request.editions
              if item.source.schedule.qualification[0].week.ordinal == 55]
    prior = saved.get("prior_entry")
    boundaries = stops[stops.index(first):stops.index(stop)+1]
    for start, end in zip(boundaries, boundaries[1:]):
        saved = _play_segment(career, request, start, end, saved["saved_head_revision_id"], capture_draws=True)
        prior = _cross_season_reference(saved, start, end, cross, prior)
        _segment_evidence(saved, ids, planned, end, decisions)
        _check_choices(request, decisions, end)
        print("Saved", end, "matches", len(ids), saved["saved_head_revision_id"], flush=True)
        if end in (11, 53, stop):
            _check_publication(career, request.editions, saved, end, ids)
    return saved


def play(folder, stop, replay, *, two_seasons=False):
    early, request, population = campaign(two_seasons=two_seasons)
    planned = preflight(request)
    career, saved, ids = open_dense(folder, early, request, population)
    saved = advance(career, request, planned, saved, ids, defaultdict(list), 3, stop)
    if replay:
        _replay_from_root(career, saved, timeout=14400)
        print("Verified Replay from", career.root, "through", stop, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for the W52 checks")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stop", type=int, choices=TWO_SEASON_STOPS[1:])
    parser.add_argument("--two-seasons", action="store_true", help="New selection with a third-year boundary")
    parser.add_argument("--replay", action="store_true")
    options = parser.parse_args()
    last = 105 if options.two_seasons else 58
    if options.stop and options.stop > last:
        parser.error("Use --two-seasons starting at creation to advance beyond S2 W6")
    with TemporaryDirectory() as directory:
        play(Path(directory), options.stop or last, options.replay, two_seasons=options.two_seasons)
