"""Sum the per-command logs of w52_probe: ``NAME=LOG[,LOG...] ...`` to one JSON on stdout."""
import json
import sys
from collections import defaultdict
from pathlib import Path


def summary(paths):
    actions, weeks, wall, peak = defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0]), defaultdict(float), 0.0, 0
    for path in paths:
        rows = [json.loads(line) for line in Path(path).read_text().splitlines()]
        wall += rows[-1]["t"]
        peak = max(peak, rows[-1]["peak_mib"])
        for row in rows:
            if row["step"] == "command":
                name = "/".join(filter(None, (row["action"], row.get("stage"))))
                for i, value in enumerate((1, row["wall"], row["preview"], row["execute"], row["save"])):
                    actions[name][i] += value
                weeks[row["week"]] += row["wall"]
    return {
        "process_seconds": round(wall, 1), "peak_mib": peak,
        "actions": {name: dict(zip(("commands", "wall", "preview", "execute", "save"), (round(v, 2) for v in values)))
                    for name, values in actions.items()},
        "week_seconds": {week: round(value, 2) for week, value in sorted(weeks.items())},
    }


if __name__ == "__main__":
    print(json.dumps({name: summary(logs.split(",")) for name, logs in (a.split("=", 1) for a in sys.argv[1:])},
                     indent=1))
