"""One disposable leg. Read no live database or user settings."""

import json
import os
from pathlib import Path
import sys
import platform

from .prepare import PACKAGE, require, sha


def run(plan, output):
    home = Path.cwd()
    package = home / PACKAGE
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2 import (
        inspection_budget as ib,
        match_workers as mw,
        native_target,
    )
    from beta_engine.experiment_gen2.match_rng import configured_match_rng
    from beta_engine.experiment_gen2.performance_profile import values
    from . import cup
    from .probe import Probe

    mode = plan["mode"]
    expected = values("fast")
    expected[mw.FLAG] = "0" if mode == "serial" else "verify" if plan["verify"] else "1"
    require(all(os.environ[k] == v for k, v in expected.items()), "profile discrepancy")
    require(Path(mw.__file__).resolve().parent == package, "foreign engine")
    require(
        native_target.source_digest(package) == plan["sources"],
        "foreign native sources",
    )
    module_hash = None
    if plan["backend"] == "zig":
        from beta_engine.experiment_gen2.native_module import native_module

        module = native_module()
        origin = Path(module.__file__).resolve()
        module_hash = sha(origin)
        record = plan["build"]["record"]
        require(
            origin == package / record["module"]
            and module_hash == record["sha256"]
            and configured_match_rng() is module.match_rng
            and module.encode({"r": 1}) == b'{"r":1}',
            "native activation failed",
        )
    else:
        require(configured_match_rng() is None, "foreign generator")
    before = ib._available()
    with Probe(plan["profile"]) as probe:
        row = cup.run(output.parent / "leg.db", plan["case"], plan["seed"], probe)
        require(not mw._WORKERS, "store left pool open")
        row.update(probe.report())
    if module_hash is None:
        require(
            "beta_engine.experiment_gen2._g2_canonical" not in sys.modules,
            "unexpected binary",
        )
    row.update(
        status="PASS",
        native_sha256=module_hash,
        free_before_mib=before // 2**20 if before else None,
        os=platform.platform(),
        cpu=platform.processor(),
        logical_cpus=os.cpu_count(),
        python=platform.python_version(),
    )
    with output.open("x", encoding="utf-8") as file:
        json.dump(row, file, allow_nan=False)


if __name__ == "__main__":
    run(json.loads(sys.argv[1]), Path(sys.argv[2]))
