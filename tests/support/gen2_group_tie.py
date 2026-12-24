"""The internal Gen II engine with one exact three-player tie in a group.

Every result is a genuine, complete MatchEngine result with its own rally log.
Only the seed of the matches of the first group is searched: three players beat
each other in a circle and each loses to the fourth one, always 2:0 and with the same
number of points for the loser. No automatic rule can then order the three, and
one of them advances (Master 15.14). The search is a pure function of the match, so every process
that uses this module, also a replay audit, plays the same result.
"""

import contextlib
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

CIRCLE_POINTS, WINNER_POINTS = 14, 9  # points of the loser within the circle and against the fourth player
BUDGET = 6000
_slot = threading.local()


def first_group(schedule):
    """The three tied players and the winner of the group."""
    players = sorted({p for m in schedule.matches if m.group_index == 1 for p in (m.top_player_id, m.bottom_player_id)})
    return tuple(players[:3]), players[3]


def wanted_result(schedule, match_id):
    """(winner, points of the loser) of a match of the tied group, else None."""
    match = next((m for m in schedule.matches if m.match_id == match_id and m.group_index == 1), None)
    if match is None:
        return None
    (a, b, c), best = first_group(schedule)
    pair = frozenset((match.top_player_id, match.bottom_player_id))
    if best in pair:
        return best, WINNER_POINTS
    return {frozenset((a, c)): a, frozenset((c, b)): c, frozenset((b, a)): b}[pair], CIRCLE_POINTS


def install():
    from beta_engine.core import DeterministicRng
    from beta_engine.domain.matches.match_engine import MatchEngine
    from beta_engine.domain.matches.models import MatchTerminationReason
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    calculate, simulate, sourced = slots.calculate_match, slots._simulate_slot_match, slots._sourced_matches
    memory = Path(os.environ["GROUP_TIE_SEEDS"])  # found seeds only, never results

    def tied(context, wanted, *, seed, anchor, health):
        winner, points = wanted

        def play(candidate):
            return MatchEngine(DeterministicRng(candidate)).simulate(
                context, log_anchor_hash=anchor, effective_match_health=health)

        def fits(result):
            return (result.winner_player_id == winner and len(result.sets) == 2
                    and result.termination_reason == MatchTerminationReason.COMPLETED
                    and all(game.winner_games == 11 for game in result.sets)
                    and sum(game.loser_games for game in result.sets) == points)

        key = hashlib.sha256(json.dumps([
            seed, winner, points, context.model_dump_json(), health.model_dump_json()]).encode()).hexdigest()
        known = memory / key
        if known.exists():
            result = play(int(known.read_text()))
            assert fits(result)
            return result
        for step in range(BUDGET):
            candidate = int(hashlib.sha256(f"{seed}:{step}".encode()).hexdigest()[:12], 16)
            result = play(candidate)
            if fits(result):
                known.write_text(str(candidate))
                return result
        raise AssertionError("No genuine result fits the tie; choose another score")

    def wanted_of(slot, item):
        authority = next(a for a in slot.authorities if a.edition.edition_id == item.edition_id)
        return wanted_result(authority.draw.schedule, item.match_id) if slots.is_group_edition(authority) else None

    def sourced_matches(slot, playable, roster):
        # Helper processes would play the ordinary seeds.
        if any(wanted_of(slot, item) for item in playable):
            return None
        return sourced(slot, playable, roster)

    def calculate_match(slot, item, **kwargs):
        _slot.wanted = wanted_of(slot, item)
        try:
            return calculate(slot, item, **kwargs)
        finally:
            _slot.wanted = None

    def simulate_match(context, **kwargs):
        wanted = getattr(_slot, "wanted", None)
        return simulate(context, **kwargs) if wanted is None else tied(context, wanted, **kwargs)

    slots.calculate_match, slots._simulate_slot_match, slots._sourced_matches = (
        calculate_match, simulate_match, sourced_matches)


def invoke(*args):
    return [sys.executable, "-m", __name__, *map(str, args)]


def fork(career, *, branch, revision):
    """NativeCareer.fork, with the same results for every match that it reads again."""
    done = subprocess.run(
        [sys.executable, "-m", __name__, "fork", str(career.database), career.run, career.source, branch, revision],
        check=True, capture_output=True, text=True, timeout=120,
    )
    receipt = json.loads(done.stdout)
    assert (receipt["pointer"], receipt["revision_id"]) == (branch, revision)
    return receipt


@contextlib.contextmanager
def forced_group_tie(monkeypatch, memory):
    """Every process that the Gen II test support starts plays the tie."""
    from tests.support import gen2_http

    memory.mkdir(exist_ok=True)
    monkeypatch.setenv("GROUP_TIE_SEEDS", str(memory))
    with monkeypatch.context() as patch:
        patch.setattr(gen2_http, "invoke", invoke)
        yield


if __name__ == "__main__":
    install()
    if sys.argv[1] == "fork":
        from tests.support.gen2_native import _fork

        sys.exit(_fork(*sys.argv[2:]))
    from beta_engine.experiment_gen2.internal import main

    sys.exit(main())
