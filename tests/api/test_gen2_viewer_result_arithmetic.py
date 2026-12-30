"""Public scores of a career are validated with the arithmetic that the career owns."""

import os
import subprocess
import sys

import pytest

_CHECK = """
import sys
from contextlib import closing
from pathlib import Path
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
from beta_engine.api import gen2_managed_viewer_results as viewer
from beta_engine.core import numerics_v3, sport_arithmetic
from beta_engine.experiment_gen2 import history_lookup
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from tests.experiment_gen2.test_gen2_sport_rng_v3 import MATH, _phase
from tests.support.gen2_legacy_rng import CUP

path = Path(sys.argv[1])
identity = _phase(path, "create", "source", ("52", "1"))
run, branch, _ = identity
played = _phase(path, "play", "source", identity)["sport"]["matches"]
expected = {mid: {k: match[k] for k in ("player_a_id", "player_b_id", "winner_player_id")}
            for mid, match in played.items()}

def own():
    return sport_arithmetic.portable_draws.get(), sport_arithmetic._ops.get() is numerics_v3

with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as probe:
    assert probe.world.numerics == MATH and not any(
        mid == match.match_id for mid in expected for event in probe.cp.events for match in getattr(event, "accepted", ()))
    seen, decode = [], history_lookup.decode_event
    def observed(text, model):
        seen.append(own())
        return decode(text, model)
    history_lookup.decode_event = observed
    rows = viewer._actual_slots(probe, CUP, expected)
    assert seen and set(seen) == {(True, True)} and own() == (False, False)
    assert {mid: (row["games_a"], row["games_b"]) for mid, row in rows.items()} == {
        mid: (match["sets_won"][match["player_a_id"]], match["sets_won"][match["player_b_id"]])
        for mid, match in played.items()}
    def broken(text, model):
        raise ValueError("broken")
    history_lookup.decode_event = broken
    try:
        viewer._actual_slots(probe, CUP, expected)
    except ValueError as failure:
        assert str(failure) == "broken" and own() == (False, False)
    else:
        raise AssertionError("a broken slot was shown")
"""


@pytest.mark.smoke
@pytest.mark.parametrize("kept_reader", ("0", "1"))
def test_scores_are_read_with_the_arithmetic_of_the_career(tmp_path, kept_reader):
    env = {k: v for k, v in os.environ.items() if not k.startswith("SQUASH_GEN2_")}
    done = subprocess.run([sys.executable, "-c", _CHECK, str(tmp_path / "career.sqlite")], text=True,
                          env={**env, "SQUASH_GEN2_SAVED_READER": kept_reader}, capture_output=True, timeout=180)
    assert done.returncode == 0, done.stderr[-2000:]
