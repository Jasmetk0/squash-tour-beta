"""Issue 2006. Run a real native worker on a frozen production Saved-draw database."""

import argparse
import functools
import hashlib
import inspect
import json
import resource
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path
from urllib import error, request

from scripts import repro_w16_draw_save as repro
from tests.api import test_calendar_tour_flow as tour
from tests.api import test_native_full_simulation_tasks as task

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("fixture", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--profile", action="store_true")
parser.add_argument("--timeout", type=int, default=120)
parser.add_argument("--pressure", choices=("normal", "pause"), default="normal")
parser.add_argument(
    "--phase", choices=("all", "before-restart", "after-restart"), default="all"
)
args = parser.parse_args()
args.fixture = args.fixture.resolve()
args.output = args.output.resolve()
database = args.output / "work.sqlite"
meta = json.loads((args.fixture / "input.json").read_text())
week = meta["week"]
calls = []
phase = args.phase
active = ""


def emit(label, result):
    with (args.output / f"{phase}.jsonl").open("a") as out:
        line = json.dumps({"label": label, **result}, ensure_ascii=False)
        out.write(line + "\n")
        print(line, flush=True)


@contextmanager
def section(label):
    global active
    active = label
    wall, cpu = time.perf_counter(), time.process_time()
    start = len(calls)
    try:
        yield
    finally:
        emit(
            label,
            {
                "wall": time.perf_counter() - wall,
                "cpu": time.process_time() - cpu,
                "rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "requests": calls[start:],
            },
        )


def http(method, url, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = request.Request(
        url, data=data, method=method, headers={"content-type": "application/json"}
    )
    start, status = time.perf_counter(), None
    try:
        try:
            response = request.urlopen(req, timeout=args.timeout)
        except error.HTTPError as exc:
            response = exc
        with response:
            status = response.status
            raw = response.read()
        return status, json.loads(raw) if raw else {}
    except (TimeoutError, OSError) as exc:
        status = type(exc).__name__
        raise
    finally:
        calls.append(
            {
                "method": method,
                "path": req.selector.rsplit("/branch/", 1)[-1],
                "status": status,
                "wall": time.perf_counter() - start,
            }
        )


tour._request = task._request = http


def close_wait(server, task_id):
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        status, result = http("GET", task.scope(server) + "/tasks/" + task_id)
        assert status == 200, result
        current = result["tasks"][0]
        if (
            current["state"]
            in {"awaiting_operator", "paused", "failed", "target_reached"}
            and current["lease_expires_at_unix"] is None
        ):
            assert current["state"] != "failed", current
            return current
        time.sleep(2)
    raise RuntimeError(f"Task did not reach an operator boundary: {current}")


task.wait = close_wait


def pause(server, current):
    command = current["original_command"]
    code, response = http(
        "POST",
        task.scope(server) + "/control",
        {
            "target_command_id": command["command_id"],
            "control_command_id": "issue-2006-pause",
            "action": "pause",
            "operator_label": "Admin",
            "audit_reason": "Exercise normal pause between slots",
        },
    )
    assert code == 200, response
    result = close_wait(server, current["task_id"])
    assert result["state"] == "paused", result
    return result


def raw_history():
    # Report the canonical project digest and every physical table. Timestamps
    # and the SHA chain that includes wall-clock task-event timestamps differ.
    physical = {}
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as db:
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        tables = [
            t[0]
            for t in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
        ]
        for table in tables:
            columns = [
                c[1]
                for c in db.execute(f'PRAGMA table_info("{table}")')
                if c[1] not in {"created_at", "updated_at"}
            ]
            names = ", ".join(f'"{c}"' for c in columns)
            order = ", ".join(str(i) for i in range(1, len(columns) + 1))
            digest = hashlib.sha256()
            count = 0
            for raw in db.execute(f'SELECT {names} FROM "{table}" ORDER BY {order}'):
                row = dict(zip(columns, raw, strict=True))
                if table == "full_simulation_tasks":
                    data = json.loads(row["payload_json"])
                    for event in data["events"]:
                        for key in ("at_unix", "fingerprint", "previous"):
                            event.pop(key, None)
                    data.pop("heartbeat_unix", None)
                    row["payload_json"] = data
                    row.pop("payload_fingerprint", None)
                if table == "full_simulation_execution_leases":
                    row.pop("expires_at_unix", None)
                digest.update(repr(row).encode("utf-8"))
                digest.update(b"\n")
                count += 1
            physical[table] = {"rows": count, "sha256": digest.hexdigest()}
    return {"tables": physical, **repro.history(database)}


def profile(server):
    if not args.profile:
        return
    from sqlalchemy import event

    from beta_engine.application import (
        calendar_global_slot_service,
        calendar_native_tour_context,
    )
    from beta_engine.application import (
        calendar_tour_appended_slot_verification as appended,
    )
    from beta_engine.application import (
        full_simulation_tasks as tasks,
    )
    from beta_engine.application import (
        native_full_simulation as native,
    )
    from beta_engine.application.calendar_tour_service import CalendarTourService
    from beta_engine.application.run_working_draft_service import RunWorkingDraftService
    from beta_engine.infrastructure.db import (
        calendar_sporting_checkpoint as cp,
    )
    from beta_engine.infrastructure.db import (
        calendar_tour,
        saved_v2_store,
    )
    from beta_engine.infrastructure.db import (
        native_fork_source_projection as projections,
    )
    from beta_engine.infrastructure.db.repositories import (
        SimulationPersistenceRepository as Repo,
    )
    from scripts.profile_native_full_simulation_metrics import measure_fetches

    engine = server.app.state.runtime.repository._session_factory.kw["bind"]
    engine.dispose()  # Install cursor observer before the first measured connection.
    fetches = measure_fetches(engine)
    stack = threading.local()
    totals = defaultdict(Counter)
    lock = threading.Lock()
    installs = []
    anchors = []
    exact_texts = Counter()
    worker_phase = threading.local()

    def watch(owner, name, label):
        original = getattr(owner, name)
        descriptor = inspect.getattr_static(owner, name)

        @functools.wraps(original)
        def wrapper(*pos, **kw):
            frame = [time.thread_time(), time.perf_counter(), 0.0]
            frames = getattr(stack, "frames", None)
            if frames is None:
                stack.frames = frames = []
            frames.append(frame)
            stage = active
            group = getattr(worker_phase, "name", None)
            if label in ("read-step", "install-step", "full-path", "poll", "Save"):
                worker_phase.name = label
            bucket = f"{stage}/{getattr(worker_phase, 'name', None) or 'HTTP'}"
            fetched = fetches.copy() if label == "worker" else None
            try:
                result = original(*pos, **kw)
                if label == "context" and group in (
                    "read-step",
                    "install-step",
                    "full-path",
                ):
                    ctx, state, _signed = result
                    revision = ctx[1]
                    anchors.append(
                        {
                            "stage": bucket,
                            "head": revision.saved_head_revision_id,
                            "draft": revision.working_draft.draft_version,
                            "checkpoint": state.checkpoint_fingerprint
                            if state
                            else None,
                        }
                    )
                if label in ("live-decode", "live-checkpoint-hash") and group in (
                    "read-step",
                    "install-step",
                    "full-path",
                ):
                    raw = kw["raw"]
                    observer_start = time.thread_time()
                    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
                    observer_cpu = time.thread_time() - observer_start
                    exact_texts[(bucket, kw["kind"], digest, len(raw))] += 1
                    totals[(bucket, "identity-observer")]["cpu"] += observer_cpu
                if label == "task-checkpoint-projection" and result is not None:
                    totals[(bucket, label)]["hits"] += 1
                if label == "Saved-materialize" and isinstance(result, str):
                    totals[(bucket, label)]["logical_chars_returned"] += len(result)
                if label == "install-step":
                    installs.append(
                        {
                            "stage": bucket,
                            "action": pos[6]["child"].action,
                            "installed": result is not None,
                        }
                    )
                return result
            finally:
                frames.pop()
                elapsed = time.thread_time() - frame[0]
                if frames:
                    frames[-1][2] += elapsed
                worker_phase.name = group
                with lock:
                    row = totals[(bucket, label)]
                    row.update(
                        {
                            "calls": 1,
                            "wall": time.perf_counter() - frame[1],
                            "cpu": elapsed,
                            "own_cpu": elapsed - frame[2],
                        }
                    )
                    if fetched is not None:
                        row.update(
                            {
                                f"parallel_fetch_{k}": v
                                for k, v in (fetches - fetched).items()
                            }
                        )

        setattr(
            owner,
            name,
            staticmethod(wrapper) if isinstance(descriptor, staticmethod) else wrapper,
        )
        # Match production's direct imports without changing unrelated objects.
        for module in list(sys.modules.values()):
            if getattr(module, "__name__", "").startswith("beta_engine."):
                for key, value in tuple(vars(module).items()):
                    if value is original:
                        setattr(module, key, wrapper)

    entries = [
        (tasks.FullSimulationTaskWorker, "_execute", "worker"),
        (tasks.FullSimulationTaskWorker, "_finish", "finish"),
        (tasks.FullSimulationTaskWorker, "_heartbeat", "heartbeat"),
        (tasks, "inspect_tasks", "poll"),
        (native, "validate_native_parent", "parent"),
        (native, "read_native_task_progress", "poll-state"),
        (native.NativeFullSimulationDriver, "_read_prepared_step", "read-step"),
        (native.NativeFullSimulationDriver, "_install_prepared_step", "install-step"),
        (native.NativeFullSimulationDriver, "_simulate_full_path", "full-path"),
        (CalendarTourService, "_context", "context"),
        (CalendarTourService, "_verify_installed", "post-state"),
        (CalendarTourService, "_prepare_from_context", "prepare"),
        (CalendarTourService, "_apply", "apply"),
        (calendar_global_slot_service, "prepare_global_slot", "matches"),
        (appended, "verify_appended_slot", "append-verifier"),
        (calendar_native_tour_context, "native_working_context", "native-working"),
        (Repo, "_validated_branch_revision_lineage_in_session", "lineage"),
        (saved_v2_store, "materialize", "Saved-materialize"),
        (projections, "decoded_live_calendar_component", "live-decode"),
        (projections, "known_live_value_fingerprint", "live-checkpoint-hash"),
        (cp, "load_checkpoint", "load-checkpoint"),
        (calendar_tour, "load_tour", "load-tour"),
        (RunWorkingDraftService, "save_calendar_tour", "Save"),
    ]
    for name in (
        "_checkpoint_progress_facts",
        "verified_revision_calendar",
        "_verified_saved_calendar",
    ):
        entries.append((native, name, name))
    if hasattr(cp, "task_checkpoint_progress"):
        entries.append((cp, "task_checkpoint_progress", "task-checkpoint-projection"))
    for owner, name, label in entries:
        watch(owner, name, label)

    started = {}
    statements = Counter()
    held = defaultdict(list)

    def cursor_done(conn, cursor, statement, params, ctx, many):
        category = (
            getattr(worker_phase, "name", None) or threading.current_thread().name
        )
        statements[category] += 1
        if statement.strip().upper() == "BEGIN IMMEDIATE":
            started[id(conn.connection.dbapi_connection)] = (
                time.perf_counter(),
                active,
                category,
            )

    def release(conn):
        value = started.pop(id(conn.connection.dbapi_connection), None)
        if value is not None:
            now, section, category = value
            held[(section, category)].append(time.perf_counter() - now)

    event.listen(engine, "after_cursor_execute", cursor_done)
    event.listen(engine, "commit", release)
    event.listen(engine, "rollback", release)

    def results():
        emit(
            "profile",
            {
                "phases": [
                    {"stage": stage, "function": name, **r}
                    for (stage, name), r in sorted(totals.items())
                ],
                "statements": statements,
                "fetches": fetches,
                "locks": [
                    {
                        "stage": stage,
                        "group": group,
                        "total": sum(v),
                        "max": max(v),
                        "n": len(v),
                    }
                    for (stage, group), v in sorted(held.items())
                ],
                "installed": installs,
                "anchors": anchors,
                "exact_live_texts": [
                    {
                        "stage": stage,
                        "kind": kind,
                        "sha256": sha,
                        "chars": n,
                        "calls": count,
                    }
                    for (stage, kind, sha, n), count in sorted(exact_texts.items())
                ],
            },
        )

    return results


if phase == "all":
    args.output.mkdir(parents=True, exist_ok=False)
    repro.copy_input(args.fixture / "input.sqlite", meta["sha256"], database)
    cmd = [
        sys.executable,
        __file__,
        str(args.fixture),
        str(args.output),
        "--timeout",
        str(args.timeout),
        "--pressure",
        args.pressure,
    ]
    if args.profile:
        cmd.append("--profile")
    start = time.perf_counter()
    for part in ("before-restart", "after-restart"):
        subprocess.run([*cmd, "--phase", part], check=True)
    stats = resource.getrusage(resource.RUSAGE_CHILDREN)
    emit(
        "whole",
        {
            "wall": time.perf_counter() - start,
            "cpu": stats.ru_utime + stats.ru_stime,
            "rss_kib": stats.ru_maxrss,
            "commit": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
            "input": meta,
            "timeout": args.timeout,
            "pressure": args.pressure,
            "profile": args.profile,
        },
    )
    emit("history", raw_history())
    database.unlink()
    sys.exit()


def deterministic_uuids():
    from beta_engine.application import full_simulation_tasks
    from beta_engine.infrastructure.db import full_simulation_invocation_lease

    counters = Counter()
    lock = threading.Lock()

    def factory(scope):
        def generate():
            with lock:
                counters[scope] += 1
                value = hashlib.sha256(
                    f"{week}:{phase}:{scope}:{counters[scope]}".encode()
                ).digest()
            return uuid.UUID(bytes=value[:16], version=4)

        return generate

    for module in (full_simulation_tasks, full_simulation_invocation_lease):
        module.uuid4 = factory(module.__name__)


repro.deterministic_ids(f"full-2006:run:{week}:{phase}")
deterministic_uuids()
server = repro.start(database)
with server:
    report = profile(server)
    try:
        if phase == "before-restart":
            with section("review"):
                command = task.reviewed(
                    server,
                    {"season_index": 0, "week": week + 1},
                    name=f"issue-2006-W{week}",
                )
            with section("start-and-slot-1"):
                current = task.start(server, command)
                assert current["checkpoint"] == "native_manual_save_required", current
            with section("slot-1-save"):
                tour.save_tour(server)
            if args.pressure == "pause":
                with section("pause"):
                    current = pause(server, current)
            (args.output / "task-id").write_text(current["task_id"])
        else:
            with section("restart-Inspect"):
                before = tour.inspect(server)
                assert before["saved"] and before["next_slot"], before["state"]["week"]
            with section("restart-task-read"):
                current = close_wait(server, (args.output / "task-id").read_text())
            view = before
            slot = 1
            while view["next_slot"] is not None:
                slot += 1
                assert (
                    slot <= 16
                    and view["next_slot"]["matches"]
                    and not view["next_slot"]["conflicts"]
                )
                with section(f"slot-{slot}"):
                    current = task.resume(server, current, f"continue-slot-{slot}")
                    assert current["checkpoint"] == "native_manual_save_required", (
                        current
                    )
                with section(f"slot-{slot}-save"):
                    tour.save_tour(server)
                with section(f"slot-{slot}-inspect"):
                    view = tour.inspect(server)
            with section("result-review-checkpoint"):
                current = task.resume(server, current, "continue-result-review")
                assert current["checkpoint"] == "native_result_review_required", current
            for index, (edition_id, entrants) in enumerate(meta["editions"].items(), 1):
                with section(f"confirm-{index}"):
                    tour.execute(
                        server,
                        tour.command(
                            view,
                            "confirm-result",
                            name=f"{edition_id}:confirm",
                            edition_id=edition_id,
                        ),
                    )
                with section(f"confirm-{index}-save"):
                    tour.save_tour(server)
                with section(f"confirm-{index}-inspect"):
                    view = tour.inspect(server)
                    assert (
                        len(view["edition_evidence"][edition_id]["matches"])
                        == entrants - 1
                    )
            with section("transition"):
                current = task.resume(server, current, "continue-transition")
                assert current["checkpoint"] == "native_manual_save_required", current
            with section("transition-save"):
                tour.save_tour(server)
            with section("target-reached"):
                current = task.resume(server, current, "continue-target")
                assert current["state"] == "target_reached", current
            with section("final-inspect"):
                final = tour.inspect(server)
                assert final["saved"] and final["state"]["week"]["week"] == week + 1
                executed = [
                    r
                    for r in final["state"]["receipts"]
                    if r["command_id"].startswith("nfs-")
                ]
                assert [r["request"]["command"]["action"] for r in executed] == [
                    "next-slot"
                ] * slot + ["transition"]
                emit(
                    "work",
                    {
                        "slots": slot,
                        "matches": sum(n - 1 for n in meta["editions"].values()),
                        "editions": meta["editions"],
                        "final_head": final["saved_head_revision_id"],
                    },
                )
    finally:
        if report:
            report()
