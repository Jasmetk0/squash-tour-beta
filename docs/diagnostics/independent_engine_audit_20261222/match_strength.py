"""How often does the stronger player win, and how long do matches last?

Both players are copies of one player; the stronger one has the seven visible traits
higher by the gap. Sides alternate and every match has its own seed and two identities.
With 200 matches a share is accurate to about 6 percentage points.
"""

import statistics
from concurrent.futures import ProcessPoolExecutor

GAPS, MATCHES = (0, 2, 5, 10, 20), 200
TRAITS = ("technique", "movement", "physical", "mental", "consistency", "clutch", "recovery")


def series(gap):
    from tools.bench_match_engine import _build_player

    from beta_engine.core import DeterministicRng
    from beta_engine.domain.matches import (
        MatchContext,
        MatchEngine,
        MatchParticipantContext,
    )

    base = _build_player("base", 0, 0)

    def player(name, value):
        return MatchParticipantContext(player=base.model_copy(update={"player_id": name, **dict.fromkeys(TRAITS, value)}))

    wins, rallies, games = 0, [], []
    for number in range(MATCHES):
        strong, weak = player(f"strong-{number}", 75 + gap), player(f"weak-{number}", 75)
        first, second = (weak, strong) if number % 2 else (strong, weak)
        context = MatchContext(match_id=f"mc-{gap}-{number}", player_a=first, player_b=second)
        result = MatchEngine(rng=DeterministicRng(10_000 + number * 7919)).simulate(context)
        wins += result.winner_player_id == strong.player.player_id
        rallies.append(len(result.rally_log.events))
        games.append(len(result.sets))
    return (f"gap {gap:2}: stronger player won {wins}/{MATCHES} = {wins / MATCHES:.0%}, "
            f"{statistics.mean(rallies):.0f} rallies, {statistics.mean(games):.2f} games")


def main():
    with ProcessPoolExecutor(3) as pool:
        for line in pool.map(series, GAPS):
            print(line)


if __name__ == "__main__":
    main()
