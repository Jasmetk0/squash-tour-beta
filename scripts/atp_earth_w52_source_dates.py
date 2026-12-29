"""Keep original source intervals separate from the W52 occupancy projection.

Read only the 138 rows already selected for the private two-year preflight.
Only aggregate results can leave the private workspace. ATP dates describe
the event as listed, while the separate Slam source supplies Main dates.
"""
from datetime import date
from itertools import combinations

from beta_engine.application.atp_earth_w52_reference import ATP_DATES, verify_atp_dates
from beta_engine.domain.run_packages import canonical_hash

SLAM_DATES = "90f5f431877dfec50ea47003df27785b46cbd9bd35ff7bec6191ad7f122127a8"


def _complete_main(row, interval):
    """The weekly file represents exact days only for these eight pinned inputs."""
    weeks = row["weeks"]
    year = row["year"]
    if (len(weeks) != 2 or weeks[1] != weeks[0]+1 or interval["flags"]
            or interval["start"] != date.fromisocalendar(year, weeks[0], 1).isoformat()
            or interval["end"] != date.fromisocalendar(year, weeks[1], 7).isoformat()):
        raise ValueError("Original Grand Slam Main dates do not fill the two projected weeks")
    return {key: interval[key] for key in ("id", "start", "end")}


def _season(rows, dates, year):
    original = projected = hidden = added = 0
    events = [row for row in rows if row["year"] == year]
    for a, b in combinations(events, 2):
        left, right = dates[a["id"]], dates[b["id"]]
        days = max(left["start"], right["start"]) <= min(left["end"], right["end"])
        weeks = bool(set(a["weeks"]).intersection(b["weeks"]))
        original += days
        projected += weeks
        hidden += days and not weeks
        added += weeks and not days
    return {
        "year": year,
        "compressed_intervals": sum(
            "compressed_boundary_iso_week" in dates[row["id"]]["flags"] for row in events
        ),
        "pairs_sharing_source_days": original,
        "pairs_sharing_projected_weeks": projected,
        "pairs_only_in_source_dates": hidden,
        "pairs_only_in_projection": added,
    }


def compare_source_days(rows, originals):
    dates = {row["id"]: row for row in originals}
    if len(dates) != len(originals) or set(dates) != {row["id"] for row in rows}:
        raise ValueError("Incomplete original date coverage")
    verify_atp_dates(dates[row["id"]] for row in rows if row["category"] != "grand_slam")
    majors = [_complete_main(row, dates[row["id"]]) for row in rows if row["category"] == "grand_slam"]
    if canonical_hash(sorted(majors, key=lambda x: x["id"])) != SLAM_DATES:
        raise ValueError("Unexpected original Grand Slam Main dates")
    return {
        "atp_dates_and_flags_sha256": ATP_DATES,
        "slam_main_dates_sha256": SLAM_DATES,
        "years": [_season(rows, dates, year) for year in (2000, 2001)],
        "qualification_windows_verified": False,
        "player_conflicts_determined": False,
    }
