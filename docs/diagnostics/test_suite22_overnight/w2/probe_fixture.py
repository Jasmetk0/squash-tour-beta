"""Diagnostic only. Exercise the real session fixture against disposable HTTP/SQLite inputs."""
import json
import os
import resource
import sqlite3
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import file_digest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from beta_engine.infrastructure.db.saved_v2_store import FORMAT
from tests.api import conftest
from tests.api import test_calendar_continuation_flow as flow


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read(path, query="PRAGMA user_version"):
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as db:
        return db.execute(query).fetchall()


def session(folder):
    folder.mkdir()
    factory = SimpleNamespace(mktemp=lambda prefix: folder)
    return conftest.saved_followup_week_two.__wrapped__(factory)


def retry(root, guarded):
    original = flow.save_continuation
    stops = [RuntimeError, KeyboardInterrupt] if guarded else [RuntimeError]
    pending = iter(stops)
    source = root / "retry"
    path = root / "retry.db"
    report = []

    def interrupted(*args, **kwargs):
        stop = next(pending, None)
        if stop:
            raise stop("injected immediately before W2 Save")
        return original(*args, **kwargs)

    fixture = session(source)
    with closing(fixture), patch.object(flow, "save_continuation", interrupted):
        clone = next(fixture)
        for error in stops:
            with pytest.raises(error, match="injected immediately before W2 Save"):
                clone(52, path)
            assert not path.exists()
            files = sorted(p.name for p in source.iterdir())
            report.append({"stop": error.__name__, "remaining": files})
            if guarded:
                assert not files
        if guarded:
            result = clone(52, path)
            assert result.inspection["saved_head_revision_id"] == result.week_id
            assert read(path) == [(0,)] and not list(source.iterdir())
            outcome = "passed"
        else:
            with pytest.raises(Exception) as failed:
                clone(52, path)
            outcome = type(failed.value).__name__
            assert outcome == "RunIdentityConflictError" and not path.exists()
        assert list(fixture) == []
    return {"attempts": report, "retry": outcome}


def isolate(root, guarded):
    source = root / "isolation"
    fixture = session(source)
    first, second, third = [root / f"{n}.db" for n in (1, 2, 3)]
    before = {}
    with closing(fixture):
        clone = next(fixture)
        result = clone(52, first)
        assert read(first) == [(0,)]
        if guarded:
            # Exercise a separate interpreter as well as an ApiServer restart.
            fresh = root / "new-process.db"
            assert clone(52, fresh) == result
            script = """
import json, sys
from tests.api.test_calendar_continuation_flow import ApiServer, _request, root
with ApiServer(database_url=f"sqlite:///{sys.argv[1]}") as server:
    status, view = _request("GET", root(server))
    assert status == 200 and view["saved"]
    repo = server.app.state.runtime.repository
    assert repo.verify_branch_saved_revision_hash(revision_id=view["saved_head_revision_id"])
    print(json.dumps(view))
"""
            response = subprocess.check_output([sys.executable, "-c", script, str(fresh)], timeout=180)
            assert json.loads(response) == result.inspection
            before["new_process_inspection_and_hash"] = "passed"
        before["clone_bytes"] = first.stat().st_size
        before["clone_sha256"] = sha(first)
        with closing(sqlite3.connect(first)) as db:
            db.execute("PRAGMA user_version=121")
        assert clone(52, second) == result
        assert read(first) == [(121,)] and read(second) == [(0,)]
        before["first_after_write"] = 121
        before["next_after_write"] = 0

        def consume(name, fail):
            path = root / name
            assert clone(52, path) == result
            server = flow.ApiServer(database_url=f"sqlite:///{path}")
            try:
                with server:
                    status, inspection = flow._request("GET", flow.root(server))
                    assert status == 200 and inspection == result.inspection
            finally:
                server.app.state.runtime.repository._engine.dispose()
            if fail:
                with closing(sqlite3.connect(path)) as db:
                    db.execute("PRAGMA user_version=123")
                raise RuntimeError("consumer stopped")
            return inspection

        if guarded:
            assert not list(source.iterdir())
            with ThreadPoolExecutor(max_workers=2) as pool:
                failed = pool.submit(consume, "failed.db", True)
                good = pool.submit(consume, "parallel.db", False)
                assert good.result() == result.inspection
                with pytest.raises(RuntimeError, match="consumer stopped"):
                    failed.result()
            assert read(root / "failed.db") == [(123,)]
            assert read(root / "parallel.db") == [(0,)]
            before["parallel_versions"] = [123, 0]

        marker = "SELECT storage_format FROM run_saved_storage_formats WHERE run_id='run'"
        assert read(second, marker) == []
        with patch.dict(os.environ, {ENVIRONMENT_VARIABLE: "saved_v2"}):
            clone(52, root / "opt-in.db")
        selected = read(root / "opt-in.db", marker)
        assert selected == ([(FORMAT,)] if guarded else [])
        assert clone(52, root / "back.db") == result
        assert read(root / "back.db", marker) == []
        before["formats"] = ["v1", selected[0][0] if selected else "v1", "v1"]

        seed = source / "52.seed"
        before["seed_path_present"] = seed.exists()
        assert seed.exists() != guarded
        if guarded:
            # There is no on-disk seed. Simulate a stray writer at the old location.
            assert not list(source.iterdir())
            seed.write_bytes(second.read_bytes())
        baseline = sha(seed)
        with closing(sqlite3.connect(seed)) as writer:
            assert writer.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
            writer.execute("PRAGMA user_version=122")
            assert read(seed) == [(122,)]
            assert clone(52, third) == result
            observed = read(third)[0][0]
            assert observed == (0 if guarded else 122)
            assert sha(seed) == baseline
            assert list(fixture) == []  # teardown while the WAL is still attached
            before["writer"] = {
                "location": "decoy" if guarded else "cached seed",
                "main_sha256_while_open": baseline, "version": 122, "clone_version": observed,
                "wal_bytes": Path(f"{seed}-wal").stat().st_size,
            }
        before["writer"]["main_sha256_after_close"] = sha(seed)
        assert sha(seed) != baseline
    return before


if __name__ == "__main__":
    assert sys.argv[1:] in (["guarded"], ["replay"])
    assert ENVIRONMENT_VARIABLE not in os.environ
    guarded = sys.argv[1] == "guarded"
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    start = time.perf_counter()
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        report = {"commit": commit, "mode": sys.argv[1], "retry": retry(root, guarded),
                  "isolation": isolate(root, guarded)}
    usage = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    report["probe_only"] = {
        "wall_after_import_s": time.perf_counter() - start, "self_user_s": usage.ru_utime,
        "self_sys_s": usage.ru_stime, "self_maxrss_kib": usage.ru_maxrss,
        "self_inblock": usage.ru_inblock, "self_oublock": usage.ru_oublock,
        "child_user_s": children.ru_utime, "child_sys_s": children.ru_stime,
        "child_peak_kib": children.ru_maxrss,
    }
    print(json.dumps(report, sort_keys=True))
