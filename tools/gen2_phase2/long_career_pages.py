"""Time what a user reads in the Admin of a long career: the page, older seasons, Saved history and old positions.

    PYTHONPATH=src:. SQUASH_GEN2_PROFILE=fast python tools/gen2_phase2/long_career_pages.py \\
        career.sqlite RUN_ID BRANCH_ID

It reads only. Every page is read twice, a digest shows whether two versions
show the same. The positions are the last ones of the first, the middle and the
last season with confirmed Editions.
"""

import json
import resource
import sys
import time

from tools.gen2_phase2.player_season import Player
from tools.gen2_phase2.saved_pages import Pages, _digest


def _seasons(view):
    """The catalogue of closed Editions, wherever this version of the page carries it."""
    if isinstance(view, dict):
        if isinstance(view.get("seasons"), list) and all("editions" in row for row in view["seasons"]):
            return view["seasons"]
        return next(filter(None, map(_seasons, view.values())), None)
    return None


def main(database, run_id, branch_id):
    from fastapi.testclient import TestClient

    from beta_engine.api.gen2_admin import create_gen2_admin_app
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    base = f"/admin/runs/{run_id}/branches/{branch_id}/calendar-tour"
    started = time.perf_counter()
    app = create_gen2_admin_app(database, run_id, branch_id)
    with TestClient(app) as client:
        player = Player(client, app, base)

        def twice(label, path=""):
            page, first = player.call("get", path)
            again, second = player.call("get", path)
            print(json.dumps({"page": label, "first": round(first, 3), "again": round(second, 3),
                              "kb": len(json.dumps(page)) // 1024, "equal": page == again, "digest": _digest(page)[:16]}),
                  flush=True)
            return page

        view = twice("admin")
        print(json.dumps({"opened_with_two_pages": round(time.perf_counter() - started, 1)}), flush=True)
        last = view["state"]["week"]["season_index"]
        seasons = _seasons(view)
        for season in (seasons[0], seasons[len(seasons) // 2], seasons[-1]):
            edition = season["editions"][-1]["edition_id"]
            twice(f"closed Edition, season {season['season_index']}", f"/closed-history?edition_id={edition}")
        listed = twice("saved revisions, newest", "/saved-revisions?limit=50")
        chain = [revision for revision, _ in client.portal.call(app.state.gen2.ancestors)]  # newest first
        oldest = chain[-60]
        twice("saved revisions, oldest", f"/saved-revisions?limit=50&before_revision_id={oldest}")
        twice("one old revision", f"/saved-revisions/{oldest}")
        twice("restore review, old", f"/saved-revisions/{oldest}/restore-preflight")
        twice("restore review, recent", f"/saved-revisions/{chain[5]}/restore-preflight")
        pages = Pages(client, app.state.gen2)
        for position in (len(chain) - 1 - len(chain) // (last + 1), len(chain) // 2, 0):
            pages.revision(chain[position])
    print(json.dumps({"total": listed["total_count"], "peak_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024}))


if __name__ == "__main__":
    main(*sys.argv[1:4])
