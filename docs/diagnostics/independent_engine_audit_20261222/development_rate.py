"""How fast do players grow under the unmodified weekly rule of Gen II?

Compares the age curve of the generated opening world with the average attribute change
(0-200 scale) that the production function gives to its youngest and to its prime players.
"""

import statistics
import tempfile
from types import SimpleNamespace

from common import new_career, opened

import beta_engine.domain.players.calendar_sporting_week as week_rules
from beta_engine.domain.calendar.run_week_position import RunWeekPosition

BANDS = ((15, 17), (18, 20), (21, 23), (24, 26), (27, 29), (30, 34), (35, 45))
SEASONS, REPORT = 15, (1, 5, 10, 15)


def average(player):
    return sum(value for _, value in player.attributes) / len(player.attributes)


def main():
    with tempfile.TemporaryDirectory() as folder, opened(new_career(folder, population=1000)) as (_, runtime):
        world, clock, checkpoint = runtime.world, runtime.clock, runtime.cp
    age = {player.player_id: int(week_rules.age_in_run_years(player, checkpoint.week)) for player in world.players}
    for low, high in BANDS:
        band = [player for player in checkpoint.players if low <= age[player.player_id] <= high]
        print(f"opening world, age {low}-{high}: {len(band):3} players, median OVR "
              f"{statistics.median(p.ovr for p in band):g}, median potential "
              f"{statistics.median(p.potential_ovr for p in band):g}")
    young = [player for player in checkpoint.players if age[player.player_id] <= 16][:60]
    prime = [player for player in checkpoint.players if 28 <= age[player.player_id] <= 31][:60]
    start = {player.player_id: average(player) for player in (*young, *prime)}
    young_ids = {player.player_id for player in young}
    owner = SimpleNamespace(players=tuple(player for player in world.players if player.player_id in start),
                            lifecycle_policy=world.lifecycle_policy)
    calendar = type(clock).from_metadata({**clock.to_metadata(), "season_count": SEASONS + 1})
    players = tuple(sorted((*young, *prime), key=lambda player: player.player_id))
    for season in range(SEASONS):
        for week in range(1, clock.weeks_per_year + 1):
            position = RunWeekPosition(calendar=calendar, season_index=season, week=week)
            _, players = week_rules.develop_and_recover(
                SimpleNamespace(players=players, fingerprint=f"{season:032}{week:032}", week=position), owner,
                completed_week=position, seed=1, policy=week_rules.CalendarAnnualDevelopmentPolicy(),
                counts=tuple((player.player_id, 1) for player in players), official=True)
        if season + 1 in REPORT:
            change = [statistics.mean(average(p) - start[p.player_id] for p in players if (p.player_id in young_ids) is group)
                      for group in (True, False)]
            print(f"after {season + 1:2} seasons: started at 15-16 {change[0]:+.2f}, started at 28-31 {change[1]:+.2f}")


if __name__ == "__main__":
    main()
