"""Fresh-process FAX HTTP measurements on isolated copies, including expired calls."""

import json
import resource
import shutil
import sqlite3
import sys
import threading
import time
from collections import Counter
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import patch

from tests.api.fax_checkpoint_probe import _continue
from tests.api.test_fax_native_following import _verify_saved
from tests.api.test_fax_native_opening import _http, _restart, _review, _save, _tour
from tests.api.test_fax_native_seven import PLAY
from tests.api.test_fax_opening_competition import _prepared_pair


def inspect_copy(root):
    with sqlite3.connect((root / "pair.db").as_uri() + "?mode=ro", uri=True) as db:
        db.execute("PRAGMA query_only=ON")
        ((run, branch, head, status, version),) = db.execute(
            "SELECT run_id,branch_id,base_revision_id,status,draft_version FROM branch_working_drafts"
        )
        (saved,) = db.execute(
            "SELECT json_extract(payload_json,'$.content.calendar_tour_authority.state.week.week'),"
            "json_extract(payload_json,'$.content.calendar_tour_authority.state.slot_cursor') "
            "FROM branch_saved_revisions WHERE run_id=? AND branch_id=? AND revision_id=?",
            (run, branch, head),
        )
        ((raw,),) = db.execute(
            "SELECT payload_json FROM calendar_tour_authorities WHERE run_id=? AND branch_id=?",
            (run, branch),
        )
        state = json.loads(raw)
        print(
            "READ ONLY",
            run,
            branch,
            head,
            "Saved",
            saved,
            "Working",
            status,
            version,
            state["week"]["week"],
            state["slot_cursor"],
            "last",
            state["receipts"][-1]["command_id"],
            "slot-4-8",
            [
                r["command_id"]
                for r in state["receipts"]
                if r["command_id"] == "slot-4-8"
            ],
            flush=True,
        )
        return {"run_id": run, "branch_id": branch}, head


@contextmanager
def phases():
    """Charge elapsed time to one active phase at a time, including recursive calls."""
    from starlette.responses import JSONResponse

    from beta_engine.application.calendar_tour_service import (
        CalendarTourService as Tour,
    )
    from beta_engine.domain.matches.match_engine import MatchEngine
    from beta_engine.infrastructure.db import calendar_native_competition
    from beta_engine.infrastructure.db.repositories import (
        SimulationPersistenceRepository,
    )

    elapsed, calls, stacks = Counter(), Counter(), Counter()
    local = threading.local()
    stop = threading.Event()

    def sample():
        while not stop.wait(0.03):
            for frame in sys._current_frames().values():
                path = []
                while frame and len(path) < 4:
                    name = frame.f_code.co_filename
                    if "/beta_engine/" in name:
                        path.append(Path(name).stem + "." + frame.f_code.co_name)
                    frame = frame.f_back
                if path and not path[0].startswith("full_simulation_tasks"):
                    stacks["/".join(path)] += 1

    def wrap(original, label):
        def measured(*args, **kwargs):
            parent = getattr(local, "parent", None)
            current = [label, 0]
            local.parent = current
            key = label
            if label == "simulation":
                key += " in " + (parent[0] if parent else "request")
            calls[key] += 1
            start = time.monotonic()
            try:
                return original(*args, **kwargs)
            finally:
                duration = time.monotonic() - start
                elapsed[key] += duration - current[1]
                if parent:
                    parent[1] += duration
                local.parent = parent

        return measured

    with ExitStack() as stack:
        for cls, method, label in (
            (JSONResponse, "render", "response JSON"),
            (Tour, "inspect", "inspect"),
            (Tour, "execute", "execute"),
            (Tour, "_context", "context"),
            (Tour, "_prepare", "prepare"),
            (Tour, "_install_prepared", "write"),
            (Tour, "_verify_installed", "verify write"),
            (Tour, "_project_inspection", "inspection"),
            (
                SimulationPersistenceRepository,
                "_validated_branch_revision_state_in_session",
                "history",
            ),
            (calendar_native_competition, "verify_competition_payload", "replay"),
            (MatchEngine, "simulate", "simulation"),
        ):
            stack.enter_context(
                patch.object(cls, method, wrap(getattr(cls, method), label))
            )
        sampler = threading.Thread(target=sample, daemon=True)
        sampler.start()
        try:
            yield
        finally:
            stop.set()
            sampler.join()
            print(
                "EXCLUSIVE",
                {k: (round(v, 3), calls[k]) for k, v in elapsed.items()},
                flush=True,
            )
            print("SELF SAMPLES", stacks.most_common(24), flush=True)


class Clock:
    def __init__(self, app, done):
        self.app, self.done = app, done

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        self.done.clear()
        start, cpu = time.monotonic(), time.process_time()
        try:
            return await self.app(scope, receive, send)
        finally:
            print(
                "SERVER",
                scope["path"].split("/")[-1],
                round(time.monotonic() - start, 3),
                "CPU",
                round(time.process_time() - cpu, 3),
                "RSS KiB",
                resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                flush=True,
            )
            self.done.set()


def measure(done, errors, label, request):
    start = time.monotonic()
    try:
        return request()
    except TimeoutError:
        errors.append(label)
        return None
    finally:
        print(
            "CLIENT",
            label,
            round(time.monotonic() - start, 3),
            "TIMEOUT" if label in errors else "OK",
            flush=True,
        )
        done.wait()


def capture(root, target):
    """Use a new unmodified history-seven Run. Back up the quiescent pre-command DB."""
    from tests.api import fax_checkpoint_probe as probe

    done = threading.Event()
    errors = []
    original = probe._execute

    def execute(url, view, action, name, **kwargs):
        if name not in ("slot-4-8", "slot-5-8"):
            return original(url, view, action, name, **kwargs)
        folder = target / name
        folder.mkdir(parents=True)
        shutil.copytree(root / "world-packages", folder / "world-packages")
        shutil.copy2(root / "fax-test-points-v1.json", folder)
        with (
            sqlite3.connect((root / "pair.db").as_uri() + "?mode=ro", uri=True) as src,
            sqlite3.connect(folder / "pair.db") as dst,
        ):
            src.backup(dst)
        inspect_copy(folder)
        request = _review(url, view, action, name, **kwargs)
        with phases():
            try:
                return _http(url + "/execute?include_inspection=true", request, 201)[
                    "inspection"
                ]
            finally:
                done.wait()

    with _prepared_pair(root, history_stage="history-seven") as (
        server,
        scope,
        _,
        health,
        stage,
        *_,
    ):
        url = _tour(server, scope)
        _save(url, stage("native", health["saved_revision_id"]))
        server.app.middleware_stack = Clock(server.app.middleware_stack, done)
        with patch.object(probe, "_execute", execute):
            _continue(url, _http(url), lambda: _http(url), done, errors.append)
    assert not errors, errors


def run(root, case, profile):
    scope, head = inspect_copy(root)
    if case == "audit":
        return
    done = threading.Event()
    errors = []
    api = _restart(root)
    api.app.add_middleware(Clock, done=done)
    with api as server:
        url = _tour(server, scope)

        def read():
            return _http(url)

        with phases() if profile else ExitStack():
            view = measure(done, errors, "cold", read)
        if case == "W6":
            cold = view
            with phases() if profile else ExitStack():
                view = measure(done, errors, "repeat", read)
            if cold is not None:
                assert cold["tour_fingerprint"] == view["tour_fingerprint"]
                assert cold["saved"] and cold["saved_head_revision_id"] == head
            assert (
                view["saved"]
                and view["saved_head_revision_id"]
                == head
                == "saved-revision-0b52b223ac0b452a99427f2adf8b8fc2"
            )
            assert (
                view["tour_fingerprint"]
                == "7dcf0571ae3932c23cbc4bfb8c8e0bf6db91043197bacb4b54399d58de2d1b70"
            )
            assert (
                sum(r["points"] for r in view["state"]["rankings"][5]["rows"]) == 65179
            )
            config = json.loads((root / "fax-test-points-v1.json").read_text())
            tables = {
                r["category"]: r["ranking_points_table"]
                for r in config["seasons"]["2000/2001"]
            }
            _verify_saved(server, scope, head, view, tables, PLAY)
            print(
                "VERIFIED W6",
                head,
                view["tour_fingerprint"],
                293,
                300,
                65179,
                flush=True,
            )
        else:
            if view is None:
                view = read()
            assert (
                view["state"]["slot_cursor"] == 7 and view["next_slot"]["number"] == 8
            )
            assert case == f"slot-{view['state']['week']['week']}-8"
            assert not any(r["command_id"] == case for r in view["state"]["receipts"])
            request = _review(url, view, "next-slot", case)

            def execute():
                return _http(url + "/execute?include_inspection=true", request, 201)[
                    "inspection"
                ]

            with phases() if profile else ExitStack():
                post = measure(done, errors, case, execute)
            if post is None:
                post = read()
            assert post["state"]["receipts"][-1]["command_id"] == case
            assert post["state"]["slot_cursor"] == 8
            assert sum(r["command_id"] == case for r in post["state"]["receipts"]) == 1
            print("VERIFIED", case, post["tour_fingerprint"], flush=True)
    if errors:
        print("MISSED HTTP LIMIT", errors, flush=True)


if __name__ == "__main__":
    folder = Path(sys.argv[1]).resolve()
    if sys.argv[2] == "capture":
        folder.mkdir()
        capture(folder, Path(sys.argv[3]).resolve())
    else:
        run(folder, sys.argv[2], sys.argv[3] == "profile")
