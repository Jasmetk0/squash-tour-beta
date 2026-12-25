"""One real pytest node in a fresh process. Run from the checkout being measured."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sqlite3
import sys
import tempfile
import time
from collections import Counter
from contextlib import closing, contextmanager, nullcontext
from functools import wraps
from itertools import count
from pathlib import Path
from threading import Event, Thread
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5

import observe
import pytest

from scripts import process_measurement as process
from scripts.profile_native_week_ab import (
    digest,
    file_sha,
    git,
    metadata,
    require,
    sql_stats,
    write,
)
from tools.check_fast_ci_python_lock import main as verify_lock
from tools.pytest_telemetry import PytestTelemetry

FIFA = (
    "tests/application/test_earth_world_package_run_integration.py"
    "::test_fifa_earth_small_run_can_fork_and_continue_independently"
)
CLOSURE = (
    "tests/api/test_calendar_native_tournament_result_closure_flow.py"
    "::test_close_native_eight_results_from_signed_saved_player_history"
)
PREVIEW = (
    "tests/api/test_calendar_initial_pool_preview.py"
    "::test_real_earth_package_generates_1000_players_under_its_52_week_clock"
)
ADOPT = (
    "tests/api/test_calendar_initial_world_adoption.py"
    "::test_actual_atp_earth_1000_players_adopt_save_and_reopen"
)
FIFA_STAGES = (
    "_server_state",
    "copy_builtin_world_packages",
    "_remove_first_three_source_events",
    "_apply_source_package",
    "_advance_empty_week",
)
CLOSURE_STAGES = (
    "prepare",
    "play",
    "save",
    "advance",
    "save_continuation",
    "_dump",
    "restore",
    "load_saved_calendar_match",
)
CASES = {
    "fifa": (FIFA, "fifa_earth/api.sqlite", FIFA_STAGES),
    "w52": (CLOSURE + "[52]", "result-close.db", CLOSURE_STAGES),
    "w80": (CLOSURE + "[80]", "result-close.db", CLOSURE_STAGES),
    "atp_preview": (PREVIEW + "[atp_earth]", "earth.db", ("_world", "_dump")),
    "atp_adopt": (ADOPT, "atp-1000.db", ("_world", "request", "review", "confirm")),
}
# Exclude wall-clock timestamps only across processes, never within one branch audit.
TIMESTAMPS = {
    "branch_revision_audit_events": "created_at",
    "branch_saved_revisions": "created_at",
    "branch_saved_revision_checkpoints": "created_at",
    "branch_working_drafts": "updated_at",
}


def text_digest(raw):
    # Bound memory for Saved rows over 60 MiB. Keep TEXT and BLOB distinct.
    return ("text", hashlib.sha256(raw).hexdigest())


def evidence(path, branch=None):
    """Fingerprint every populated table, or every branch-scoped table for one branch."""
    with closing(
        sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)
    ) as db:
        db.execute("BEGIN")
        tables = [
            t
            for (t,) in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
        ]
        require(
            all(re.fullmatch(r"[a-zA-Z0-9_]+", t) for t in tables),
            "Unexpected table name",
        )
        db.text_factory = text_digest
        result = {}
        for table in tables:
            query = f'SELECT * FROM "{table}"'
            names = [c[0] for c in db.execute(query + " LIMIT 0").description]
            if branch:
                if not {"run_id", "branch_id"} <= set(names):
                    continue
                query += " WHERE run_id=? AND branch_id=?"
            omit = (
                names.index(TIMESTAMPS[table])
                if not branch and table in TIMESTAMPS
                else None
            )
            records = []
            for row in db.execute(query, branch or ()):
                records.append(
                    digest(
                        [
                            ("blob", hashlib.sha256(value).hexdigest())
                            if isinstance(value, bytes)
                            else value
                            for i, value in enumerate(row)
                            if i != omit
                        ]
                    )
                )
            if records or table == "run_saved_storage_formats":
                result[table] = {
                    "count": len(records),
                    "sha256": digest([names, sorted(records)]),
                }
    require(result["branch_saved_revisions"]["count"] > 0, "Empty Saved history")
    if not branch:
        require(
            result["run_saved_storage_formats"]["count"] == 0,
            "Expected inline Saved v1",
        )
    return result


def saved_kinds(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        return [
            {"schema": schema, "kind": kind, "rows": count}
            for schema, kind, count in db.execute(
                "SELECT payload_schema_version,kind,COUNT(*) FROM branch_saved_revisions "
                "GROUP BY payload_schema_version,kind ORDER BY payload_schema_version,kind"
            )
        ]


def io_counters():
    path = Path("/proc/self/io")
    if not path.is_file():
        return {}
    fields = dict(line.split(": ", 1) for line in path.read_text().splitlines())
    return {
        key: int(fields[key]) for key in ("read_bytes", "write_bytes", "rchar", "wchar")
    }


@contextmanager
def elapsed(record):
    before = io_counters()
    start, cpu = time.perf_counter(), time.process_time()
    try:
        yield
    finally:
        record.update(
            wall_s=round(time.perf_counter() - start, 6),
            cpu_s=round(time.process_time() - cpu, 6),
        )
        record.update(process.memory_kib())
        record["io"] = {k: v - before[k] for k, v in io_counters().items()} or None


def engine_frames():
    """Inclusive stack observations, never a CPU estimate or an additive cost."""
    for frame in sys._current_frames().values():
        active = set()
        leaf = None
        while frame is not None:
            code = frame.f_code
            _, _, suffix = code.co_filename.replace("\\", "/").partition(
                "/beta_engine/"
            )
            if suffix:
                name = f"{suffix}:{code.co_firstlineno}:{code.co_name}"
                leaf = leaf or name
                active.add(name)
            frame = frame.f_back
        if active:
            yield active, leaf


@contextmanager
def samples(enabled, report):
    if not enabled:
        yield
        return
    done = Event()
    seen = Counter()
    leaves = Counter()

    def sample():
        while not done.wait(0.025):
            for active, leaf in engine_frames():
                leaves[leaf] += 1
                seen.update(active)
                seen["observations"] += 1

    thread = Thread(target=sample, daemon=True)
    thread.start()
    try:
        yield
    finally:
        done.set()
        thread.join()
        report["sampled_engine_stacks"] = seen.pop("observations", 0)
        report["inclusive_top_frames"] = dict(seen.most_common(10))
        report["deepest_top_frames"] = dict(leaves.most_common(8))


class Calls:
    """Observe test helpers, including their imported aliases and body decoding."""

    def __init__(self, case, sample, fixed):
        self.case = case
        self.sample = sample
        self.fixed = fixed
        self.requests = []
        self.stages = []
        self.database = None
        self.observations = observe.Observations() if sample else None

    def stage(self, original):
        @wraps(original)
        def timed(*args, **kwargs):
            row = {"name": original.__name__, "start_index": len(self.requests)}
            if original.__name__ == "_advance_empty_week":
                row["week"] = kwargs["week"]
            self.stages.append(row)
            try:
                with elapsed(row):
                    result = original(*args, **kwargs)
            except Exception as exc:
                row["exception"] = type(exc).__name__
                raise
            finally:
                row["stop_index"] = len(self.requests)
            if original.__name__ == "_world":
                row["world"] = kwargs["world_id"]
                row["state_fingerprint"] = result[1]
                row["saved_tables_sha256"] = digest(evidence(self.database))
            return result

        return timed

    def observe(self, original):
        @wraps(original)
        def timed(*args, **kwargs):
            if original.__name__ == "_request":
                method, url, *payload = args
            else:
                method = "POST"
                url, *payload = args
            parsed = urlsplit(url)
            path = re.sub(r"-[a-f0-9]{32}(?=/|$)", "-id", parsed.path)
            row = {
                "method": method,
                "path": path,
                "status": None,
                "request_sha256": digest(
                    [method, parsed.path, parsed.query, payload, kwargs]
                ),
            }
            self.requests.append(row)
            checks = self.observations.request(row) if self.sample else nullcontext()
            with checks, samples(self.sample, row), elapsed(row):
                result = original(*args, **kwargs)
                row["status"] = result[0]
                if isinstance(result[1], dict):
                    evidence = {
                        k: v
                        for k, v in result[1].items()
                        if k.endswith(("_fingerprint", "revision_id"))
                        or k in {"current_week", "fingerprint", "draft_version"}
                    }
                    if evidence:
                        row["identity_sha256"] = digest(evidence)
                return result

        return timed

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_call(self, item):
        from beta_engine.api import deps

        node, database, stages = CASES[self.case]
        require(item.nodeid == node, "Unexpected pytest selection")
        self.database = item.funcargs["tmp_path"] / database
        with pytest.MonkeyPatch.context() as patch:
            if self.fixed:
                ids = count()
                patch.setattr(
                    deps, "uuid4", lambda: uuid5(NAMESPACE_URL, f"suite22:{next(ids)}")
                )
            targets = {"_request": item.module._request}
            if self.case == "fifa":
                targets.update(
                    _post_headers=item.module._post_headers, confirm=item.module.confirm
                )
            for module in list(sys.modules.values()):
                namespace = getattr(module, "__dict__", {})
                if not namespace.get("__name__", "").startswith(("test_", "tests.")):
                    continue
                for name, original in targets.items():
                    if namespace.get(name) is original:
                        patch.setattr(module, name, self.observe(original))
            for name in stages:
                patch.setattr(item.module, name, self.stage(getattr(item.module, name)))
            checks = self.observations.install(patch) if self.sample else nullcontext()
            with checks:
                return (yield)


def run(args):
    import beta_engine

    require(sys.flags.optimize == 0, "Assertions required")
    require(not git("status", "--porcelain"), "Use a clean checkout")
    require(
        Path(beta_engine.__file__).resolve().is_relative_to(Path.cwd() / "src"),
        "The engine must come from the measured checkout",
    )
    verify_lock()
    out = args.output.resolve()
    out.mkdir()
    details = metadata()
    details["native_week_helpers_sha256"] = details.pop("runner_sha256")
    details.update(
        driver_sha256=file_sha(Path(__file__)),
        observer_sha256=file_sha(Path(observe.__file__)),
        sqlite=sqlite3.sqlite_version,
        lock_sha256=file_sha(Path(".github/requirements/fast-ci-linux.lock.txt")),
        config_tree=git("rev-parse", "HEAD:config"),
        affinity=sorted(os.sched_getaffinity(0))
        if hasattr(os, "sched_getaffinity")
        else None,
    )
    node = CASES[args.case][0]
    calls = Calls(args.case, args.sample, args.fixed_ids)
    report = {
        "metadata": details,
        "node": node,
        "fixed_ids": args.fixed_ids,
        "sampling": args.sample,
        "requests": calls.requests,
        "stages": calls.stages,
        "passed": False,
    }
    telemetry = PytestTelemetry(out, partition=0, partitions=1, audit=False)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            with elapsed(report):
                status = telemetry.run(
                    [
                        node,
                        "-s",
                        "-vv",
                        "--durations=0",
                        "--basetemp",
                        str(Path(tmp) / "pytest"),
                    ],
                    plugins=[calls],
                )
            report["pytest_exit"] = int(status)
            if args.sample:
                payloads = calls.observations.payload_counts
                report["large_materializations"] = {
                    "distinct_payloads": len(payloads),
                    "calls": sum(payloads.values()),
                    "characters": sum(k[1] * v for k, v in payloads.items()),
                    "histogram": sorted(payloads.values(), reverse=True),
                }
            report["phases"] = dict(telemetry.phase_seconds)
            if status:
                return int(status)
            require(
                telemetry.selected == 1
                and telemetry.torn_down == {node}
                and telemetry.outcomes
                == Counter({"setup:passed": 1, "call:passed": 1, "teardown:passed": 1}),
                "Incomplete pytest run",
            )
            require(
                calls.requests
                and all(r["status"] or r["path"] == "/health" for r in calls.requests),
                "Missing HTTP response",
            )
            report["sqlite"] = sql_stats(calls.database)
            report["tables"] = evidence(calls.database)
            report["saved_kinds"] = saved_kinds(calls.database)
            if args.keep_seed:
                seed = out / "seed.sqlite"
                seed.touch(exist_ok=False)
                with (
                    closing(
                        sqlite3.connect(calls.database.as_uri() + "?mode=ro", uri=True)
                    ) as src,
                    closing(sqlite3.connect(seed)) as dst,
                ):
                    src.backup(dst)
                    require(
                        dst.execute("PRAGMA journal_mode=DELETE").fetchone()
                        == ("delete",),
                        "Expected standalone SQLite backup",
                    )
                require(
                    evidence(out / "seed.sqlite") == report["tables"],
                    "Changed during backup",
                )
                report["seed_sha256"] = file_sha(out / "seed.sqlite")
            require(
                git("rev-parse", "HEAD") == details["commit"]
                and not git("status", "--porcelain"),
                "Checkout changed during execution",
            )
            report["passed"] = True
    finally:
        write(out / "report.json", report)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES)
    parser.add_argument(
        "output", type=Path, help="new directory outside the measured checkout"
    )
    parser.add_argument(
        "--fixed-ids", action="store_true", help="paired experiments only"
    )
    parser.add_argument(
        "--sample", action="store_true", help="separate diagnostic pass"
    )
    parser.add_argument(
        "--keep-seed", action="store_true", help="private disposable SQLite backup"
    )
    sys.exit(run(parser.parse_args()))
