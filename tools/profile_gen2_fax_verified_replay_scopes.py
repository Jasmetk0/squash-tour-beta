"""Coarse phase counters for the existing fresh-process FAX replay probe.

Apply the same passive timings to both ABBA arms. These inclusive scopes
describe the probe path only; they need not add to wall/CPU time.
"""

import argparse
import json
import time
from contextlib import ExitStack
from functools import wraps
from pathlib import Path
from unittest.mock import patch

from tools.probe_gen2_verified_fax_replay import measure


def _timer(target, name, totals):
    fn = getattr(target, name)
    value = {"count": 0, "wall_s": 0.0, "cpu_s": 0.0}
    totals[name] = value

    @wraps(fn)
    def measured(*args, **kwargs):
        wall, cpu = time.monotonic(), time.process_time()
        try:
            return fn(*args, **kwargs)
        finally:
            value["count"] += 1
            value["wall_s"] += time.monotonic() - wall
            value["cpu_s"] += time.process_time() - cpu

    return patch.object(target, name, measured)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--stage", choices=("w3-publication", "w3-completion"), required=True)
    parser.add_argument("--memo", action="store_true")
    args = parser.parse_args()
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2 import fax_neutral_setup, k27, l5audit
    from beta_engine.experiment_gen2.fax_four_w3_continue import (
        FaxFourW3CompletionRuntime,
    )

    scopes = {}
    with ExitStack() as stack:
        for obj, func in (
            (fax_neutral_setup, "_audit_setup_prefix"),
            (l5audit, "_check_fax_pilot_blobs"),
            (l5audit, "audit_checkpoint"),
            (FaxFourW3CompletionRuntime, "execute"),
            (FaxFourW3CompletionRuntime, "replay_check"),
            (FaxFourW3CompletionRuntime, "_bind_opening"),
            (k27, "audit_history"),
        ):
            stack.enter_context(_timer(obj, func, scopes))
        report = measure(args.stage, args.db, args.review, args.sha256, args.memo)
    for value in scopes.values():
        for key in ("wall_s", "cpu_s"):
            value[key] = round(value[key], 3)
    print(json.dumps({**report, "scopes": scopes}, sort_keys=True))


if __name__ == "__main__":
    main()
