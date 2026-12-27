"""Run a bounded prefix or the complete synthetic season in a disposable Gen II career."""
import argparse
from collections import defaultdict
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import NamedTuple
from unittest.mock import patch

from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_gen2_ordinary_template_best_n import _check_counted_results, _play_segment, _replay_from_root
from tests.api.test_gen2_ordinary_template_large_campaign import _before_rollover, _cold_campaign_view, _verify_awards
from tests.api.test_gen2_ordinary_template_package import _create
from tests.api.test_gen2_rolling_w52_publications import FIRST, _opening
from tests.support.dense_w52 import campaign, preflight
from tests.support.dense_w52_draws import check_draws
from tests.support.dense_w52_history import completed_evidence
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


def _earned(tour, view, items, target, ids, proof, *, match_weeks=None):
    awards = defaultdict(list)
    played = set()
    entrants = defaultdict(set)
    rallies = 0
    finished = {item.source.edition_id: item for item in items
                if item.source.schedule.main[-1].week.ordinal + 1 < target}
    seasons = {eid: item.source.schedule.main[-1].week.season_index for eid, item in finished.items()}
    for eid, evidence in completed_evidence(tour, view, seasons):
        if proof is not None:
            proof[eid] = canonical_hash(evidence)
        item = finished[eid]
        completed = item.source.schedule.main[-1].week.ordinal + 1
        if eid not in FIRST:  # the opening verifies its repaired seats and awards before W3
            _verify_awards(item, evidence)
        rallies += _record_matches(evidence["matches"], played)
        if match_weeks is not None and completed == 52:
            for match in evidence["matches"]:
                at = match["week"]
                match_weeks[at["season_index"] * 52 + at["week"]].add(match["match_id"])
        _record_results(evidence["results"], entrants[completed], awards, eid, completed, target)
    assert played == ids
    return awards, rallies


class _Publication(NamedTuple):
    ranking: dict
    cut: int
    counted: set[str]
    deferred: bool
    checkpoint: str
    rallies: int


def _read_publication(career, items, saved, target, ids, proof, *, match_weeks=None):
    started = perf_counter()
    with career.serve(startup_timeout=300) as tour:
        ready = perf_counter()
        report_memory("server-before-get", target, tour.process.pid)
        view = _cold_campaign_view(tour)
        report_memory("server-after-get", target, tour.process.pid)
        report_memory("client-after-get", target)
        assert view["saved"] and view["saved_head_revision_id"] == saved["saved_head_revision_id"]
        assert view["tour_fingerprint"] == saved["tour_fingerprint"]
        awards, rallies = _earned(tour, view, items, target, ids, proof, match_weeks=match_weeks)
        report_memory("server-after-history", target, tour.process.pid)
        report_memory("client-after-history", target)
        print(f"ATP_PUBLICATION week={target} startup_s={ready-started:.6f} "
              f"read_and_check_s={perf_counter()-ready:.6f} deferred={'deferred_history' in view}", flush=True)
    ranking = view["state"]["rankings"][-1]
    assert ranking["week"] == {"season_index": (target-1)//52, "week": (target-1)%52+1}
    assert ranking["policy"]["best_n"] == 15
    retired = {row["player_id"] for row in view["players"] if row["status"] == "retired"}
    assert {row["player_id"] for row in ranking["rows"] if row["points"]} == awards.keys() - retired
    cut, counted = _check_counted_results(ranking, awards, items[0].source.schedule.calendar)
    return _Publication(ranking, cut, counted, "deferred_history" in view, view["checkpoint_fingerprint"], rallies)


def _check_prior_entry(ranking, prior):
    assert prior and ranking["previous_fingerprint"] == prior, "S2 W1 must follow the frozen S1 W52 ranking"


def _check_publication(career, items, saved, target, ids, *, compare=False):
    proof = {} if compare else None
    result = _read_publication(career, items, saved, target, ids, proof)
    if target == 53:
        _check_prior_entry(result.ranking, saved["prior_entry"])
    if target >= 53:
        assert result.cut > 0
    if target >= 58:
        assert result.counted.isdisjoint(FIRST)
    if target == 105:
        second = {i.source.edition_id for i in items if i.source.schedule.main[-1].week.season_index == 1}
        assert result.counted and result.counted <= second
    print("Verified cold publication", target, "matches", len(ids), "rallies", result.rallies,
          "players over Best 15", result.cut, flush=True)
    if compare:
        return (result.deferred, {
            "checkpoint": result.checkpoint,
            "ranking": canonical_hash(result.ranking), "editions": proof,
        })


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
    # W1–W2 inspect full decision receipts, including applications omitted by the brief Admin.
    # Only the opening servers see this override. Restore the selected profile before the W3 worker.
    with patch.dict(os.environ, {"SQUASH_GEN2_HISTORY_ON_DEMAND": "0"}):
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


def _worker_ranges(boundaries, reuse):
    """Never cross a season, a separate publication check or a requested stop."""
    index = 0
    while index + 1 < len(boundaries):
        start, middle = boundaries[index:index+2]
        pair = (reuse and index + 2 < len(boundaries) and middle not in (11, 53, 58)
                and start + 4 == middle and middle + 4 == boundaries[index+2]
                and (start - 1) // 52 == (start + 7) // 52)
        width = 2 if pair else 1
        yield boundaries[index:index+width+1]
        index += width


def _reports(career, request, boundaries, head, reuse):
    for group in _worker_ranges(boundaries, reuse):
        pair = len(group) == 3
        result = _play_segment(career, request, group[0], group[-1], head, capture_draws=True, pair=pair)
        reports = result if pair else [result]
        assert isinstance(reports, list) and len(reports) == len(group) - 1
        for start, end, report in zip(group[:-1], group[1:], reports, strict=True):
            head = report["saved_head_revision_id"]
            yield start, end, report


def advance(career, request, planned, saved, ids, decisions, first, stop, *, reuse_worker=False):
    stops = TWO_SEASON_STOPS if request.calendar.season_count == 3 else STOPS
    if first not in stops or stop not in stops or first >= stop:
        raise ValueError("Invalid dense W52 segment")
    cross, = [item.source.edition_id for item in request.editions
              if item.source.schedule.qualification[0].week.ordinal == 55]
    prior = saved.get("prior_entry")
    boundaries = stops[stops.index(first):stops.index(stop)+1]
    head = saved["saved_head_revision_id"]
    for start, end, saved in _reports(career, request, boundaries, head, reuse_worker):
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
