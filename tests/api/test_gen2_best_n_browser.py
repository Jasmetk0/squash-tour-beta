"""Real loopback Admin with synthetic input and the production browser build."""
import os
from pathlib import Path
import subprocess

import pytest

from tests.api.test_gen2_publication_timeline import publication
from tests.api.test_gen2_ranking_change_review import saved_before_amendment
from tests.support.gen2_http import serve_process


@pytest.mark.smoke
@pytest.mark.skipif(os.environ.get("SQUASH_BEST_N_BROWSER") != "1", reason="Explicit real local Chromium smoke")
def test_best_n_in_active_admin(tmp_path):
    career, before = saved_before_amendment(tmp_path)
    publication(before, 4)
    env = dict(os.environ, SQUASH_GEN2_READ_V2="0")
    script = Path(__file__).resolve().parents[2] / "web/scripts/gen2-best-n-browser.mjs"
    with serve_process(career.database, *career.owner(), "--ranking-web", env=env) as (base, _, _):
        subprocess.run(["node", str(script), base, career.run, career.source], check=True, timeout=160)
    with career.serve() as tour:
        after = tour.view()
        publication(after, 1)
    assert career.audit()["head"] == after["saved_head_revision_id"]
