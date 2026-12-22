"""Size estimate for 27 ATP seasons (2000-2026). Arithmetic only, nothing is simulated.

Inputs: tournament shapes of 2024 and 2025 from PR #2258, 1,743 tournaments in 27 seasons,
the FAX season measured in PR #2360 and the endurance report of 21 December 2026.
"""

SHAPES = {  # name: (matches in one tournament, tournaments in 2024, tournaments in 2025)
    "28 main, 16 qualifying": (27 + 12, 36, 28),
    "32 main, 16 qualifying": (31 + 12, 11, 14),
    "32 main, 24 qualifying": (31 + 18, 1, 2),
    "48 main, 16 qualifying": (47 + 12, 1, 1),
    "48 main, 24 qualifying": (47 + 18, 2, 1),
    "56 main, 28 qualifying": (55 + 21, 4, 2),
    "96 main, 32 qualifying": (95 + 16, 0, 1),
    "96 main, 48 qualifying": (95 + 36, 5, 6),
    "128 main, 128 qualifying": (127 + 112, 4, 4),
    "2 groups of 4": (12 + 3, 2, 2),
}
SEASONS, TOURNAMENTS = 27, 1743
FAX_MATCHES, FAX_WEEKS, FAX_SEASON_SECONDS = 5258, 61, 2171.6  # season 1 of #2360
FAX_SECOND_SEASON_MIB, STORED_MATCH = 957.6, 116_194  # growth of season 2; mean bytes of 4 stored matches
SLOWDOWN = 7246.4 / 5942.6 - 1  # season 2 against season 1 in the endurance report
OPEN, RESTORE = (95.4, 752 / 317 - 1), (45.7, 821 / 121 - 1)  # #2360 seconds, growth in the endurance report


def main():
    seasons = [sum(row[0] * row[year] for row in SHAPES.values()) for year in (1, 2)]
    played = sum(row[1] + row[2] for row in SHAPES.values())
    matches = sum(seasons) / played * TOURNAMENTS
    print(f"matches: {seasons[0]} in 2024, {seasons[1]} in 2025, about {matches:,.0f} in {SEASONS} seasons")
    logs = matches * STORED_MATCH / 2**30
    rest = (FAX_SECOND_SEASON_MIB - FAX_MATCHES * STORED_MATCH / 2**20) * 52 / FAX_WEEKS * SEASONS / 1024
    print(f"database: {logs:.1f} GiB of matches and {rest:.1f} GiB of the rest")
    season = FAX_SEASON_SECONDS / FAX_MATCHES * matches / SEASONS
    growing = sum(season * (1 + SLOWDOWN * year) for year in range(SEASONS))
    print(f"one run: {season * SEASONS / 3600:.0f} h at a constant pace, {growing / 3600:.0f} h with the measured slowdown")
    for name, (first, growth) in (("open", OPEN), ("Restore", RESTORE)):
        print(f"{name} after {SEASONS} seasons: about {first * (1 + (SEASONS - 1) * growth) / 60:.0f} minutes")
    print("players needed in one Grand Slam week:", 128 + 128 - 16)


if __name__ == "__main__":
    main()
