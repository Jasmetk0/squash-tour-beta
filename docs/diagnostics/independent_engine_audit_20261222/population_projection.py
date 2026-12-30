"""How many of 1,000 generated players are still active after N seasons without newcomers?

Only the automatic retirement age of the career is applied, no match is played. The last
column adds the default yearly intake of the Gen I cohort service (200, +1.5 % a season),
which Gen II does not call; nobody from those cohorts reaches the retirement age here.
"""

import tempfile

from common import new_career, opened

SEASONS = (0, 5, 10, 15, 20, 24, 25, 26, 30)


def main():
    with tempfile.TemporaryDirectory() as folder, opened(new_career(folder, population=1000)) as (_, runtime):
        lifecycle = runtime._native_inputs()[0]
        retirement = lifecycle.policy.automatic_retirement_age
        ages = [player.age for player in lifecycle.players]
        print("prospect source of the career:", runtime.source, "| retirement age:", retirement)
    for season in SEASONS:
        active = [age + season for age in ages if age + season < retirement]
        intake = sum(round(200 * 1.015 ** year) for year in range(season))
        print(f"after {season:2} seasons: {len(active):4} active, youngest {min(active)}, "
              f"mean age {sum(active) / len(active):.1f}, with the default intake {len(active) + intake}")


if __name__ == "__main__":
    main()
