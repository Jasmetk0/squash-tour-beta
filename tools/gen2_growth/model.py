"""Forecast a career of up to 100 seasons from the measured seasons.

    python -m tools.gen2_growth.model [--results tools/gen2_growth/results] [--output model.json]

Reads only the result files of this folder. Every forecast is a RANGE between
two named assumptions, not a statistical confidence interval: five seasons of
one career on one machine cannot give one. A value is called "measured" only
when it stands in a result file, everything else is "modelled". The older runs
of 10, 13 and 18 seasons take no part in the open, Restore and audit fits; they
are the check of them (``holdout``).
"""

import argparse
import json
import math
from pathlib import Path

HORIZONS = (10, 25, 50, 100)
MIB = 1 << 20
SPREAD = 0.2  # the same open of season 5 took 71 to 88 s within one hour on one machine
PLANNED = 10  # seasons in the calendar of the measured career
FINALS_BATCH = 4  # ``native_entry_portfolio.verify_finals_reservation_presence``


def least_squares(rows, targets):
    """Coefficients of a small full-rank linear fit, by the normal equations."""
    size = len(rows[0])
    table = [[sum(row[i] * row[j] for row in rows) for j in range(size)]
             + [sum(row[i] * target for row, target in zip(rows, targets))] for i in range(size)]
    for i in range(size):
        pivot = max(range(i, size), key=lambda j: abs(table[j][i]))
        table[i], table[pivot] = table[pivot], table[i]
        if abs(table[i][i]) < 1e-9:
            raise ValueError("The seasons do not determine this fit")
        for j in range(size):
            if j != i:
                factor = table[j][i] / table[i][i]
                table[j] = [a - factor * b for a, b in zip(table[j], table[i])]
    return [table[i][size] / table[i][i] for i in range(size)]


def line(points):
    """(intercept, slope) through {seasons: value}."""
    return tuple(least_squares([(1, n) for n in points], list(points.values())))


def parabola(points):
    return tuple(least_squares([(1, n, n * n) for n in points], list(points.values())))


def at(coefficients, n):
    return sum(value * n ** power for power, value in enumerate(coefficients))


def band(*values):
    return {"low": min(values), "high": max(values)}


def spread(low, high):
    return {"low": (1 - SPREAD) * low, "high": (1 + SPREAD) * high}


def rounded(value, digits=3):
    if isinstance(value, dict):
        return {str(key): rounded(item, digits) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [rounded(item, digits) for item in value]
    return round(value, digits) if isinstance(value, float) else value


def database(commands, inherited, census):
    """Constant growth, plus the plan of the seasons still to come.

    Each manifest lists the rest of the planned calendar, so a career planned
    for more seasons stores more in every one of them. The own career had
    ``PLANNED`` seasons. low: the smallest season seen, own or older, without
    that part. high: the largest season seen, or the middle where that is more.
    """
    size = {int(season): row["db_bytes"] / MIB for season, row in commands["seasons"].items()}
    own = [size[n] - size[n - 1] for n in range(2, max(size) + 1)]
    old = [row["db_mib"] for row in inherited["play"]["seasons"]]
    older = [after - before for before, after in zip(old, old[1:])]
    plan = {int(n): row["kinds"]["manifest"][2] / MIB for n, row in census["seasons"].items() if n != "0"}
    fall = -line(plan)[1]
    seen, first = sum(own) / len(own), size[1]

    def forecast(n):
        manifests = sum(at(line(plan), PLANNED) + fall * (n - k) for k in range(2, n + 1))
        middle = first + (n - 1) * (seen - sum(plan[k] for k in plan if k > 1) / (len(plan) - 1)) + manifests
        return {"low": (first + (n - 1) * min(own + older)) / 1024, "middle": middle / 1024,
                "high": max(middle, first + (n - 1) * max(own + older)) / 1024}

    return {"measured_mib": size, "season_mib": {"own": own, "older": older}, "manifest_mib": plan,
            "manifest_mib_per_planned_season": fall, "modelled_gib": {n: forecast(n) for n in HORIZONS}}


def proof_growth(directory):
    """Seconds that one more past season adds to the 61 week transitions of a season."""
    spent = {int(n): sum(row["directory_ms"] + (row["bodies_ms"] or 0) for row in rows.values()) / 1000
             for n, rows in directory["careers"].items()}
    return 61 * line(spent)[1]


def playing(commands, inherited, directory):
    """A flat season plus what grows with age.

    low: only the directories and result bodies that each transition proves again.
    high: the whole slope of the older seasons 2 to 10, before their field shrank.
    """
    wall = {int(season): row["all"]["wall_s"] for season, row in commands["seasons"].items()}
    base = sum(wall[n] for n in range(2, max(wall) + 1)) / (max(wall) - 1)
    centre = (2 + max(wall)) / 2
    old = {row["season"]: sum(row["wall_s"]) / len(row["wall_s"]) for row in inherited["play"]["seasons"]}
    slope = {"low": proof_growth(directory), "high": line({n: old[n] for n in range(2, 11)})[1]}

    def season(n, kind):
        return base + (n - centre) * slope[kind]

    def total(n, kind):
        return wall[0] + wall[1] + sum(season(k, kind) for k in range(2, n + 1))

    return {"measured_season_s": wall, "slope_s_per_season": slope,
            "modelled_season_s": {n: spread(season(n, "low"), season(n, "high")) for n in HORIZONS},
            "modelled_total_h": {n: spread(total(n, "low") / 3600, total(n, "high") / 3600) for n in HORIZONS}}


def memory(commands, inherited):
    """Peak of all processes while playing. low: flat, as in seasons 10 to 18. high: the steepest slope seen."""
    main = {int(n): row["rss_mib"] for n, row in commands["seasons"].items()}
    tree = {row["season"]: row["tree_peak_mib"] for row in inherited["play"]["seasons"]}
    slopes = {"own_main_process_3_to_5": line({n: main[n] for n in (3, 4, 5)})[1],
              "older_tree_2_to_10": line({n: tree[n] for n in range(2, 11)})[1],
              "older_tree_10_to_18": line({n: tree[n] for n in range(10, 19)})[1]}
    steepest, top = max(slopes.values()), max(tree.values())
    return {"measured_main_mib": main, "older_tree_mib": tree, "slopes_mib_per_season": slopes,
            "modelled_tree_mib": {n: {"low": top, "high": max(top, tree[5] + (n - 5) * steepest)} for n in HORIZONS},
            "earliest_season_over_8_gib": math.ceil(5 + (8192 - tree[5]) / steepest)}


def replay(inherited):
    """A full Replay, only from older runs with different switches. The weakest forecast here."""
    points = {row[0]: row[2] for row in inherited["replay"]["rows"]}
    fits = [line({n: value for n, value in points.items() if n != left}) for left in points]
    return {"older_s": points, "modelled_h": {n: band(*(at(fit, n) / 3600 for fit in fits)) for n in HORIZONS}}


def scan_again(rows):
    """Seconds per past season of the scan that one further batch makes.

    The part per Finals is needed work and stands in the line of ``reading``.
    """
    return least_squares([(1, row["seasons"], row["finals"]) for row in rows], [row["wall_s"] for row in rows])[1]


def reading(times, inherited, name, column, rescan=0.0, pending=0):
    """Open, Restore, audit: a line, and for open the scans that repeat with every batch.

    The range comes from the lines that remain when any one season is left out,
    widened by ``SPREAD`` for the speed of the machine.
    ``rescan`` is the time per past season of the complete scan that each batch
    of four past Finals makes, counted from the second batch on. ``pending``
    is how many of the last Finals are not yet past at the point that is read.
    """
    points = {int(n): row[name]["wall_s"] for n, row in times.items()}
    fits = [line({n: value for n, value in points.items() if n != left}) for left in points]
    middle = line(points)

    def forecast(n):
        again = rescan * n * (math.ceil((n - pending) / FINALS_BATCH) - 1)
        values = [at(fit, n) + again for fit in fits]
        return {"low": (1 - SPREAD) * min(values), "middle": at(middle, n) + again, "high": (1 + SPREAD) * max(values)}

    columns = inherited["open_and_restore"]["columns"]
    old = {row[0]: row[columns.index(column)] for row in inherited["open_and_restore"]["rows"]}
    return {"measured_s": points, "line": middle, "modelled_s": {n: forecast(n) for n in HORIZONS},
            "holdout": {n: {"older_run_s": value, "modelled_s": forecast(n)} for n, value in old.items() if n > max(points)}}


def small_reads(reads, name):
    """Exact counts. Everything is a line except the directory segments."""
    seasons = sorted(map(int, reads))
    total = {n: reads[str(n)][name]["reads"] for n in seasons}
    segments = {n: reads[str(n)][name]["kinds"]["segment"]["reads"] for n in seasons}
    rest = {n: total[n] - segments[n] for n in seasons}
    return {"measured": total, "measured_segments": segments,
            "modelled": {n: at(line(rest), n) + at(parabola(segments), n) for n in HORIZONS}}


def build(folder):
    source = {name: json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
              for name in ("commands", "census", "inherited", "reads", "timings", "directory", "rescan")}
    times, old = source["timings"], source["inherited"]
    again = scan_again(source["rescan"]["rows"])
    return rounded({
        "schema": "gen2.growth.model.v1", "horizons": HORIZONS,
        "meaning": "Ranges between named assumptions, not confidence intervals. Nothing beyond season 5 was measured here.",
        "database": database(source["commands"], old, source["census"]),
        "play": playing(source["commands"], old, source["directory"]),
        "memory": memory(source["commands"], old), "replay": replay(old),
        "scan_again_s_per_past_season": again,
        **{f"open_{kind}": reading(times[kind], old, "open", "open_s", again) for kind in ("fast", "serial")},
        **{f"restore_{kind}": reading(times[kind], old, "restore", "restore_s", again, 1) for kind in ("fast", "serial")},
        "audit": reading(times["fast"], old, "audit", "audit_s"),
        "open_reads": small_reads(source["reads"], "open"),
        "restore_reads": small_reads(source["reads"], "restore")})


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--results", type=Path, default=Path(__file__).parent / "results")
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    text = json.dumps(build(options.results), indent=1)
    if options.output:
        options.output.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()
