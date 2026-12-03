"""04F: shadow an algorithmic population fold on the real global-slot case.

A weekly advance replaces the entire player tuple. Earlier match updates
cannot affect the terminal projection after the last such advance. This is
not an authentication shortcut: the baseline property and all validators
still run. Compare values, order and full model serialization on every call.
"""
from collections import Counter
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import threading
import time
from unittest.mock import patch


def suffix_players(checkpoint, slots, stats):
    events = checkpoint.events
    # Search backward to the most recent full population replacement.
    for i in range(len(events)-1, -1, -1):
        stats["candidate_reset_search"] += 1
        event = events[i]
        if isinstance(event, slots.CalendarNativeSportingWeek):
            players = event.advance.target_players
            suffix = events[i+1:]
            stats["reset_calls"] += 1
            stats["skipped_events"] += i
            break
    else:
        players = checkpoint.competition_root.players
        suffix = events
    # Last absolute effect wins for each player. Every original match writes
    # exactly these three fields; no arithmetic or validator is skipped here.
    latest = {}
    for event in suffix:
        matches = event.accepted if isinstance(event, slots.GlobalSlot) else event.matches
        stats["suffix_events"] += 1
        for match in matches:
            stats["suffix_matches"] += 1
            latest.update((effect.player_id, effect) for effect in match.effects)
    if not latest:
        return players
    stats["candidate_player_visits"] += len(players)
    stats["candidate_model_copies"] += sum(p.player_id in latest for p in players)
    return tuple(
        p.model_copy(update={
            "current_form": latest[p.player_id].form_after,
            "match_sharpness": latest[p.player_id].sharpness_after,
            "long_term_fatigue": latest[p.player_id].fatigue_after,
        }) if p.player_id in latest else p
        for p in players
    )


def main():
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / "src"), str(root)]
    import pytest
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    assert subprocess.check_output(["git", "rev-parse", "HEAD:src"], cwd=root,
                                   text=True).strip() == "3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989"
    assert not subprocess.check_output(["git", "status", "--porcelain",
                                       "--untracked-files=no", "--", "src"], cwd=root, text=True).strip()
    os.environ["GITHUB_EVENT_NAME"] = "experiment04f_acceptance"
    os.environ["GLOBAL_SLOT_CALENDAR"] = "52"
    os.environ.pop("GLOBAL_SLOT_PREPARED_DATABASE", None)
    model = slots.GlobalCompetitionCheckpoint
    original = model.players.fget
    terminal = slots.terminal_players
    counts = {"setup": Counter(), "call": Counter(), "teardown": Counter()}
    phase = "setup"
    times = {}
    lock = threading.Lock()
    local = threading.local()

    def counted_terminal(players, matches):
        stats = getattr(local, "stats", None)
        if stats is not None:
            stats["baseline_terminal_calls"] += 1
            stats["baseline_matches"] += len(matches)
            stats["baseline_player_visits"] += len(players) * len(matches)
        return terminal(players, matches)

    def shadow(value):
        if type(value) is not model:
            return original(value)
        stats = Counter(calls=1, baseline_events=len(value.events), max_history=len(value.events))
        previous = getattr(local, "stats", None)
        local.stats = stats
        try:
            start = time.thread_time_ns()
            expected = original(value)
            stats["baseline_cpu_ns"] = time.thread_time_ns()-start
        finally:
            local.stats = previous
        start = time.thread_time_ns()
        actual = suffix_players(value, slots, stats)
        stats["candidate_cpu_ns"] = time.thread_time_ns()-start
        # The source values are private validated models in this actual
        # scenario; no production caller receives the candidate result.
        assert actual == expected
        assert [p.model_dump(mode="json") for p in actual] == [p.model_dump(mode="json") for p in expected]
        stats["verified"] += 1
        with lock:
            bucket = counts[phase]
            largest = max(bucket.get("max_history", 0), stats.pop("max_history"))
            bucket.update(stats)
            bucket["max_history"] = largest
        return expected

    class Plugin:
        @pytest.hookimpl(hookwrapper=True, tryfirst=True)
        def pytest_runtest_setup(self, item):
            nonlocal phase
            phase = "setup"
            start = time.perf_counter(), time.process_time()
            yield
            times["setup"] = [time.perf_counter()-start[0], time.process_time()-start[1]]

        @pytest.hookimpl(hookwrapper=True, tryfirst=True)
        def pytest_runtest_call(self, item):
            nonlocal phase
            phase = "call"
            start = time.perf_counter(), time.process_time()
            yield
            times["call"] = [time.perf_counter()-start[0], time.process_time()-start[1]]

        @pytest.hookimpl(tryfirst=True)
        def pytest_runtest_teardown(self, item, nextitem):
            nonlocal phase
            phase = "teardown"

    with (patch.object(slots, "terminal_players", counted_terminal),
          patch.object(model, "players", property(shadow))):
        status = pytest.main([
            "-q", "-s", "--maxfail=1",
            str(root / "tests/api/test_calendar_global_slots.py") +
            "::test_real_overlapping_slots_save_restart_and_points",
        ], plugins=[Plugin()])
    report = {"status": int(status), "phases": {k: dict(v) for k, v in counts.items()},
              "times_wall_cpu_s": times, "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "checkout": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()}
    print("EXPERIMENT04F_POPULATION_SHADOW " + json.dumps(report, sort_keys=True), flush=True)
    if status != 0:
        raise SystemExit(int(status))
    assert counts["call"]["calls"] > 0
    assert counts["call"]["baseline_matches"] > 0
    assert all(v["calls"] == v["verified"] for v in counts.values())


if __name__ == "__main__":
    main()
