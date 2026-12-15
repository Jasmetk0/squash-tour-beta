"""Measure an isolated FAX artifact and optionally continue its outstanding commands.

Run only on a disposable working copy. A second request is diagnostic. Any
missed HTTP deadline still fails this job, even when the proof is complete.
"""

import json
import sqlite3
import sys
import threading
import time
from collections import Counter
from pathlib import Path

from tests.api.test_fax_native_following import FOUR_WEEKS, _verify_saved
from tests.api.test_fax_native_opening import _execute, _http, _restart, _save, _tour
from tests.api.test_fax_native_seven import DRAW, PLAY


class _Measure:
    """Observe actual ASGI completion independently of the HTTP client."""

    def __init__(self, app, done):
        self.app = app
        self.done = done

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        self.done.clear()
        start = time.monotonic()
        try:
            return await self.app(scope, receive, send)
        finally:
            print(
                "Server", scope["path"], round(time.monotonic() - start, 2), flush=True
            )
            self.done.set()


def _active_modules():
    active = set()
    for frame in sys._current_frames().values():
        while frame:
            filename = frame.f_code.co_filename
            if "/beta_engine/" in filename:
                active.add(Path(filename).stem)
            frame = frame.f_back
    return active


def _sample(stop, samples):
    """Estimate inclusive module times. Nested times must not be added."""
    last = time.monotonic()
    while not stop.wait(0.05):
        now = time.monotonic()
        for name in _active_modules():
            samples[name] += now - last
        last = now


def _adopt_draws(url, view, week, save, execute):
    adopted = {a["edition"]["edition_id"] for a in view["state"]["editions"]}
    for eid in DRAW[week - 1]:
        if eid not in adopted:
            path = url.removesuffix("/calendar-tour") + "/packages/fax-opening/"
            plans = _http(
                path
                + "adoptions?expected_revision_id="
                + view["saved_head_revision_id"]
            )
            assert plans[0]["event_id"] == eid
            view = save(
                execute(view, "adopt-saved-draw", "adopt-" + eid, data=plans[0])
            )
    return view


def _play_slots(view, week, execute):
    while view["next_slot"]:
        n = view["next_slot"]["number"]
        view = execute(view, "next-slot", f"slot-{week}-{n}")
        ids = view["state"]["receipts"][-1]["result"]["match_ids"]
        assert ids and all(mid.split(":")[0] in PLAY[week - 1] for mid in ids)
    return view


def _confirm_editions(view, week, save, execute):
    for eid in PLAY[week - 1]:
        if not next(
            a
            for a in view["state"]["editions"]
            if a["edition"]["edition_id"] == eid
        )["result_confirmed"]:
            view = save(
                execute(view, "confirm-result", "confirm-" + eid, edition_id=eid)
            )
    return view


def _continue(url, view, read, done, failed):
    """Use only the original HTTP commands, IDs and seed after a mid-week stop."""

    def save(view):
        try:
            head = _save(url, view)
        except TimeoutError:
            failed("save")
            done.wait()
            head = None
        fresh = read()
        assert fresh["saved"] and fresh["tour_fingerprint"] == view["tour_fingerprint"]
        if head:
            assert head == fresh["saved_head_revision_id"]
        else:
            assert fresh["saved_head_revision_id"] != view["saved_head_revision_id"]
        print("Saved", fresh["saved_head_revision_id"], flush=True)
        return fresh

    def execute(view, action, name, **kwargs):
        print("Command", name, flush=True)
        try:
            return _execute(url, view, action, name, **kwargs)
        except TimeoutError:
            failed(name)
            done.wait()
            fresh = read()
            # Never repeat a timed-out mutation or infer success from a cursor.
            assert fresh["state"]["receipts"][-1]["command_id"] == name
            return fresh

    if not view["saved"] and (
        not view["next_slot"] or not view["state"]["slot_cursor"]
    ):
        view = save(view)
    for week in range(view["state"]["week"]["week"], 6):
        assert view["state"]["week"]["week"] == week
        view = _adopt_draws(url, view, week, save, execute)
        view = _play_slots(view, week, execute)
        if not view["saved"]:
            view = save(view)
        view = _confirm_editions(view, week, save, execute)
        assert not view["transition_blockers"]
        view = save(execute(view, "transition", f"transition-{week}"))
    return view


def _print_points(publications):
    for publication in publications:
        totals = Counter()
        for row in publication["rows"]:
            for result in row["counted_results"]:
                totals[result["edition_id"]] += (
                    result["qualification_points"] + result["main_points"]
                )
        print(
            "Official",
            publication["week"],
            sum(totals.values()),
            totals,
            flush=True,
        )


def probe(root, scenario, resume):
    (db,) = root.glob("test_native_*0/pair.db")
    weeks = {"following": FOUR_WEEKS, "seven": PLAY}[scenario]
    with sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True) as conn:
        (
            run,
            branch,
            head,
        ) = conn.execute(
            "SELECT run_id,branch_id,revision_id FROM branch_saved_revisions ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
    scope = {"run_id": run, "branch_id": branch}
    print("Physical input", scope, head, flush=True)
    config = json.loads((db.parent / "fax-test-points-v1.json").read_text())
    tables = {
        r["category"]: r["ranking_points_table"] for r in config["seasons"]["2000/2001"]
    }
    done, stop = threading.Event(), threading.Event()
    errors = []

    def failed(request):
        errors.append(request)
        print("FAILED original HTTP bound", request, flush=True)

    def read():
        try:
            return _http(url)
        except TimeoutError:
            failed("GET")
            done.wait()
            stop.set()
            return _http(url)

    api = _restart(db.parent)
    api.app.add_middleware(_Measure, done=done)
    with api as server:
        url = _tour(server, scope)
        samples = Counter()
        sampler = threading.Thread(target=_sample, args=(stop, samples), daemon=True)
        sampler.start()
        try:
            view = read()
        finally:
            stop.set()
            sampler.join()
            print(
                "Inclusive seconds, first GET",
                [(k, round(v, 1)) for k, v in samples.most_common(24)],
                flush=True,
            )
        assert view["saved_head_revision_id"] == head
        print(
            "Resume",
            view["state"]["week"],
            view["state"]["slot_cursor"],
            view["transition_blockers"],
            flush=True,
        )
        if resume and scenario == "seven":
            view = _continue(url, view, read, done, failed)
        assert view["saved"] and view["state"]["week"]["week"] == len(weeks) + 1
        blockers = ["008"] if scenario == "seven" else ["005", "006"]
        assert view["transition_blockers"] == [
            "saved_draw_required:FAX-ACCEPT-WT-" + eid for eid in blockers
        ]
        head = view["saved_head_revision_id"]
        _verify_saved(server, scope, head, view, tables, weeks)
        _print_points(view["state"]["rankings"])
        print("Verified", head, view["tour_fingerprint"], flush=True)
    assert not errors, errors


if __name__ == "__main__":
    probe(Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3] == "continue")
