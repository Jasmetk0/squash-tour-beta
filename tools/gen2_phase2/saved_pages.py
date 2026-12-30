"""Time the history pages of Saved positions and print a digest of what each of them shows.

    PYTHONPATH=src:. SQUASH_GEN2_PROFILE=fast python tools/gen2_phase2/saved_pages.py \\
        career.sqlite RUN_ID BRANCH_ID [--save 3] [REVISION_ID ...]

Every page is read twice. Equal digests of two versions mean equal pages.
``--save N`` also plays and saves N next actions and reads the results of the
first player after each, then once more without any kept evidence. It writes to
the career, so use a copy.
"""

import argparse
import hashlib
import json
import time


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class Pages:
    def __init__(self, client, runtime):
        self.client, self.runtime = client, runtime

    def read(self, revision, kind, **options):
        """``(page, seconds)`` as the server thread would read it."""
        from beta_engine.api.gen2_managed_history import saved_sport_history

        started = time.perf_counter()
        page = self.client.portal.call(
            lambda: saved_sport_history(self.runtime, revision, kind=kind, **options))
        return page, round(time.perf_counter() - started, 3)

    def twice(self, revision, kind, **options):
        page, first = self.read(revision, kind, **options)
        again, second = self.read(revision, kind, **options)
        if page != again:
            raise SystemExit(f"{kind} differs when it is opened again")
        print(json.dumps({"revision": revision, "page": kind, "first": first, "again": second,
                          "digest": _digest(page)}), flush=True)
        return page

    def revision(self, revision):
        self.twice(revision, "entry-editions")
        player = self.twice(revision, "players")["rows"][0]["player_id"]
        self.twice(revision, "player-results", player_id=player)
        confirmed = [row["edition_id"] for row in self.twice(revision, "editions")["rows"] if row["confirmed"]]
        for edition in confirmed[-1:]:
            self.twice(revision, "results", edition_id=edition)
            self.twice(revision, "entry-applications", edition_id=edition)


def _after_saves(pages, player, view, count):
    from tools.gen2_phase2.player_season import _action

    runtime = pages.runtime
    chosen = pages.read(runtime.head_id, "players")[0]["rows"][0]["player_id"]

    def results(label):
        page, seconds = pages.read(runtime.head_id, "player-results", player_id=chosen)
        print(json.dumps({"after": label, "page": "player-results", "s": seconds,
                          "digest": _digest(page["rows"])}), flush=True)

    results("open")
    for index in range(count):
        action = _action(view, index, view["state"]["week"], runtime, float("inf"))
        view, _ = player.step(action)
        results("save of " + action["action"])
    runtime.closed_history = runtime.shown_facts = runtime.shown_at = None
    results("strict reading")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("database")
    parser.add_argument("run_id")
    parser.add_argument("branch_id")
    parser.add_argument("revisions", nargs="*")
    parser.add_argument("--save", type=int, default=0)
    args = parser.parse_args()

    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from fastapi.testclient import TestClient

    from beta_engine.api.gen2_admin import create_gen2_admin_app
    from tools.gen2_phase2.player_season import Player

    app = create_gen2_admin_app(args.database, args.run_id, args.branch_id)
    with TestClient(app) as client:
        player = Player(client, app, f"/admin/runs/{args.run_id}/branches/{args.branch_id}/calendar-tour")
        view, _ = player.call("get")
        pages = Pages(client, app.state.gen2)
        for revision in args.revisions:
            pages.revision(revision)
        if args.save:
            _after_saves(pages, player, view, args.save)


if __name__ == "__main__":
    main()
