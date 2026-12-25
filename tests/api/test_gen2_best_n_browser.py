"""Real loopback Admin with synthetic input and the production browser build."""
import os
from pathlib import Path
import subprocess

import pytest

from tests.api.test_gen2_ordinary_template_best_n import _play_segment
from tests.api.test_gen2_ordinary_template_package import _play
from tests.api.test_gen2_publication_timeline import _create, plan, publication, selection
from tests.support.gen2_http import serve_process


@pytest.mark.smoke
@pytest.mark.skipif(os.environ.get("SQUASH_BEST_N_BROWSER") != "1", reason="Explicit real local Chromium smoke")
def test_best_n_in_active_admin(tmp_path):
    request = selection()
    first, _, third, fourth = request.ranking_timeline.changes
    request = request.model_copy(update={"ranking_timeline": plan(first, third, fourth)})
    career = _create(tmp_path, request)
    assert len(_play_segment(career, request, 1, 10, career.root)["matches"]) == 11
    edition = request.editions[-1].source
    with career.serve() as tour:
        matches = _play(tour, (*edition.schedule.qualification, *edition.schedule.main))
        assert sum(map(len, matches)) == 11
        tour.step("confirm-result", "confirm-second", edition_id=edition.edition_id)
        publication(tour.save(), 4)
    env = dict(os.environ, SQUASH_GEN2_READ_V2="0")
    script = Path(__file__).resolve().parents[2] / "web/scripts/gen2-best-n-browser.mjs"
    with serve_process(career.database, *career.owner(), "--ranking-web", env=env) as (base, _, _):
        subprocess.run(["node", str(script), base, career.run, career.source], check=True, timeout=160)
    with career.serve() as tour:
        after = tour.view()
        publication(after, 1)
    assert career.audit()["head"] == after["saved_head_revision_id"]
