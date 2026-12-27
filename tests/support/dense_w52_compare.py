"""Compare two cold reads of one private synthetic checkpoint. No career advancement."""
import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2 import performance_profile
from tests.support.dense_w52 import campaign, preflight
from tests.support.dense_w52_play import STOPS, TWO_SEASON_STOPS, _check_publication
from tests.support.dense_w52_stage import _restore
from tests.support.ordinary_campaign_stage import _saved_root


def _read_copy(previous, request, planned, source, stops, profile):
    with TemporaryDirectory(prefix="atp-read-") as directory:
        career, record = _restore(previous, Path(directory).resolve(), source, planned, stops[-1], stops)
        saved = dict(saved_head_revision_id=record["head"], tour_fingerprint=record["tour_fingerprint"],
                     prior_entry=record.get("prior_entry"))
        print("ATP_READ", profile, "week", record["week"], flush=True)
        with patch.dict(os.environ):
            # Compare the built-in profiles. Keep native availability and explicit resource limits.
            for name in performance_profile.SWITCHES:
                if name.removeprefix(performance_profile.PREFIX) not in {"NATIVE", "MAX_READERS", "SLOT_WORKERS"}:
                    os.environ.pop(name, None)
            os.environ[performance_profile.PROFILE] = profile
            deferred, proof = _check_publication(
                career, request.editions, saved, record["week"], set(record["matches"]), compare=True,
            )
        assert deferred == (profile == "fast"), "requested history mode was not active"
        _saved_root(career, record)
        return canonical_hash(record), proof


def compare_reads(previous, *, two_seasons=False, fast_first=False):
    if not __debug__:
        raise RuntimeError("Enable assertions for the ATP comparison")
    _, request, _ = campaign(two_seasons=two_seasons)
    planned = preflight(request)
    source = canonical_hash(request.model_dump(mode="json"))
    stops = TWO_SEASON_STOPS if two_seasons else STOPS
    profiles = ("fast", "off") if fast_first else ("off", "fast")
    a, first = _read_copy(previous, request, planned, source, stops, profiles[0])
    b, second = _read_copy(previous, request, planned, source, stops, profiles[1])
    assert a == b, "the input checkpoint changed between copies"
    assert first["checkpoint"] == second["checkpoint"], "sporting checkpoint differs"
    assert first["ranking"] == second["ranking"], "official ranking differs"
    assert first["editions"] == second["editions"], "completed tournament evidence differs"
    print("Verified both profiles on the same Saved publication", len(first["editions"]), "editions", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path, help="Trusted directory from dense_w52_stage")
    parser.add_argument("--two-seasons", action="store_true")
    parser.add_argument("--fast-first", action="store_true")
    args = parser.parse_args()
    compare_reads(args.checkpoint, two_seasons=args.two_seasons, fast_first=args.fast_first)
