"""EXPERIMENT — DO NOT MERGE. Observe, never substitute, the actual HTTP population preview.

Loaded only in the pinned paired workflow. Keep the two recalculated hashes
below in diagnostics. Neither hash is supplied to the engine or persisted in a Run.
"""

import contextlib
import io
import json
from pathlib import Path
import platform
import sys
from unittest.mock import patch

from beta_engine.application.run_calendar_initial_pool_preview_service import RunCalendarInitialPoolPreviewService
from beta_engine.domain.run_packages import canonical_hash


def main():
    from experiment_gen2_fax_seed import bootstrap

    method = RunCalendarInitialPoolPreviewService.preview
    observed = []

    def observe(*args, **kwargs):
        result = method(*args, **kwargs)
        raw = result.model_dump(mode="json")
        actual = raw.pop("python_runtime")
        assert actual == platform.python_version()
        hashes = {version: canonical_hash({**raw, "python_runtime": version})
                  for version in ("3.11.16", "3.11.18")}
        assert actual in hashes and hashes[actual] == result.preview_fingerprint
        observed.append({"python": actual, "pool": result.preview_fingerprint,
                         "excluding_runtime": canonical_hash(raw), "predicted_pool": hashes,
                         "generated_players": canonical_hash(raw["result"]["players"])})
        return result

    captured = io.StringIO()
    with patch.object(RunCalendarInitialPoolPreviewService, "preview", observe), contextlib.redirect_stdout(captured):
        bootstrap(Path(sys.argv[1]), 1040, True)
    source = json.loads(captured.getvalue().strip().splitlines()[-1])
    assert len(observed) >= 2 and all(r == observed[0] for r in observed)
    print(json.dumps({**source, "provenance": observed[0]}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
