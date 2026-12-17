"""Private subprocess entry point for native_scale's opt-in history counters."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
import sys


def request_kind(path, method, prefix):
    relative = path.removeprefix(prefix)
    if method == "POST" and path in (prefix + "/preview", prefix + "/execute", prefix + "/save"):
        return relative[1:]
    if path == prefix:
        return "inspect"
    if relative == "/saved-revisions":
        return "saved_history"
    if relative.endswith("/restore-preflight"):
        return "restore_review"
    if method == "POST" and relative.endswith("/restore"):
        return "restore"
    if method == "GET" and relative.startswith("/saved-revisions/"):
        return "old_head_retained"
    raise ValueError(f"Unexpected benchmark method/path: {method} {relative}")


class _ClosedWorkerReports(logging.Handler):
    def __init__(self):
        super().__init__()
        self.calls = []

    def emit(self, record):
        if record.msg == "Gen II closed prefix: requested=%d actual=%d segments=%d complete=%s":
            requested, actual, segments, complete = record.args
            self.calls.append(dict(requested=requested, actual=actual, segments=segments, complete=complete))


def run(database, port, run_id, branch_id):
    # This subprocess is for the generated fixture only. It cannot attach to
    # an existing Run path selected by the benchmark CLI.
    if (database.is_symlink() or database.name != "synthetic.sqlite"
            or not database.parent.name.startswith("gen2-native-scale-")):
        raise ValueError("This profiler requires a generated benchmark career")
    database = database.resolve(strict=True)
    os.environ.update(SQUASH_ENGINE_MODE="gen2", SQUASH_GEN2_DATABASE=str(database),
                      SQUASH_GEN2_RUN_ID=run_id, SQUASH_GEN2_BRANCH_ID=branch_id)
    from beta_engine.main import app
    import uvicorn

    reports = _ClosedWorkerReports()
    workers = logging.getLogger("beta_engine.experiment_gen2.inspection_workers")
    workers.setLevel(logging.INFO)
    workers.addHandler(reports)
    prefix = f"/admin/runs/{run_id}/branches/{branch_id}/calendar-tour"
    with (database.parent / "ledger-profile.jsonl").open("x", encoding="utf-8", buffering=1) as output:
        first = True

        async def measured(scope, receive, send):
            nonlocal first
            if scope["type"] != "http" or scope["path"] == "/health":
                await app(scope, receive, send)
                return
            operation = request_kind(scope["path"], scope["method"], prefix)
            counters = app.state.gen2.counters
            before = counters.as_dict()
            worker_cursor = len(reports.calls)
            if first:
                print(json.dumps({"operation": "server_startup", "counters": before}), file=output)
                first = False
            await app(scope, receive, send)
            after = counters.as_dict()
            reader = app.state.edition_history
            print(json.dumps({
                "operation": operation,
                "counters": {key: value - before[key] for key, value in after.items()},
                "worker_runs": reports.calls[worker_cursor:],
                "closed_projection": {
                    "editions": len(reader.editions),
                    "events": len(reader.events),
                    "rows": len(reader.rows),
                },
            }), file=output)

        uvicorn.run(measured, host="127.0.0.1", port=port, workers=1, lifespan="on")


if __name__ == "__main__":
    path, port, run_id, branch_id = sys.argv[1:]
    run(Path(path), int(port), run_id, branch_id)
