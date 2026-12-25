"""Would another platform's math library change match results?

The stamina powers are the only library-dependent math in a match. A temporary copy of the
engine shifts every one of them by the smallest possible step; all 150 logs are compared.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from common import changed_engine

MATCHES = 150
MATCHES_PATH, STAMINA_PATH = (f"beta_engine/domain/matches/{name}.py" for name in ("match_engine", "stamina"))
POWERS = {
    MATCHES_PATH: ["(1.0 - fills[dimension]) ** 2.2"],
    STAMINA_PATH: ["(match_fill**0.7)", *(f"(1 - fills[StaminaDimension.{name}]) ** 2.2" for name in ("EXPLOSIVE", "RALLY", "MATCH"))],
}
SHIFT = "\n\ndef _shifted(value):\n    from math import nextafter\n\n    return value if value in (0.0, 1.0) else nextafter(value, 2.0)\n"


def simulate():
    """Child process: print winner and log digest of every benchmark match."""
    import hashlib

    from tools.bench_match_engine import build_cases

    from beta_engine.core import DeterministicRng
    from beta_engine.domain.matches import MatchEngine, match_engine

    assert hasattr(match_engine, "_shifted") == ("shifted" in sys.argv), "The wrong engine was imported"
    results = []
    for case in build_cases(MATCHES):
        given = getattr(case, "snapshot", case)
        result = MatchEngine(rng=DeterministicRng(given.simulation_seed)).simulate(
            given.context, log_anchor_hash=given.snapshot_hash, **{name: getattr(given, name) for name in (
                "effective_match_timing", "effective_match_stamina", "rally_calibration_profile",
                "effective_match_gameplans", "effective_rally_rules", "effective_match_health")})
        results.append((result.winner_player_id, hashlib.sha256(result.model_dump_json().encode()).hexdigest()))
    print(json.dumps(results))


def main():
    with tempfile.TemporaryDirectory() as folder:
        target = changed_engine(folder, {path: [(power, f"_shifted({power})") for power in powers]
                                         for path, powers in POWERS.items()})
        for path in POWERS:
            with (target / path).open("a", encoding="utf-8") as module:
                module.write(SHIFT)
        runs = [subprocess.Popen(
            [sys.executable, __file__, "child", name], stdout=subprocess.PIPE, text=True,
            env={**os.environ, "PYTHONPATH": os.pathsep.join([str(source), ".", str(Path(__file__).parent)])},
        ) for name, source in (("original", Path.cwd() / "src"), ("shifted", target))]
        original, shifted = (json.loads(run.communicate()[0].splitlines()[-1]) for run in runs)
    print(f"{MATCHES} matches: {sum(a[0] != b[0] for a, b in zip(original, shifted, strict=True))} different winners, "
          f"{sum(a[1] != b[1] for a, b in zip(original, shifted, strict=True))} different logs")


if __name__ == "__main__":
    simulate() if "child" in sys.argv else main()
