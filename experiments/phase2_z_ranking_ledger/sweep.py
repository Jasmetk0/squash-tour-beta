"""Whole-candidate crossover diagnostic. One arm and seven sizes per process."""
import json
import sys
from pathlib import Path

from .bench import ARMS, summarize, trial
from .safety import child

SIZES = (8, 16, 32, 64, 128, 256, 512)
ORDER = "ss" + "snns" + "nssn"


def worker(code, reverse):
    sizes = reversed(SIZES) if reverse else SIZES
    return {str(n): trial(dict(arm=ARMS[code], calls=max(6, min(80, 2600 // n)),
                               case=dict(n=n, seasons=1, per_season=4))) for n in sizes}


def sweep(out):
    by_size = {str(n): [] for n in SIZES}
    for i, code in enumerate(ORDER):
        for size, leg in json.loads(child("sweep", [code, str(i % 2)])).items():
            by_size[size].append(leg)
    rows = {}
    for size, legs in by_size.items():
        first = legs[0]["dimensions"]
        if any(leg.pop("dimensions") != first for leg in legs) or len(legs) != len(ORDER):
            raise AssertionError("sweep inputs or outputs diverge")
        rows[size] = dict(dimensions=first, raw=legs, summary=summarize(legs))
        print(size, {k: round(v["wall_p50_ns"] / 1e6, 3) for k, v in rows[size]["summary"].items()})
    with out.open("x", encoding="utf-8") as file:
        print(json.dumps(dict(schema="z.sweep.v1", plan=ORDER, rows=rows), separators=(",", ":")), file=file)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        print(json.dumps(worker(sys.argv[1], bool(int(sys.argv[2])))))
    elif len(sys.argv) == 2:
        sweep(Path(sys.argv[1]))
    else:
        sys.exit("supply a new output file")
