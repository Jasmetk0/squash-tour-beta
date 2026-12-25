"""Read-only source audit of neighboring fixtures. Only freshly generated temporary DBs may be written."""
import gc
import json
import os
import resource
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from collections import Counter
from contextlib import closing
from hashlib import file_digest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

CONTROL = "642e209574408af660c8c44713e6e6133812aad9"
V1 = "GLOBAL_SLOT_PREPARED_DATABASE"
V2 = "GLOBAL_SLOT_PREPARED_V2_DATABASE"
STORAGE = "BETA_ENGINE_NEW_RUN_SAVED_STORAGE"


def consumers(rows):
    results = {}
    for fixture in ("storage_fault_seed", "prepared_slots_v2"):
        selected = [(node, markers) for node, names, markers in rows if fixture in names]
        ids = [node for node, _markers in selected]
        assert ids and len(ids) == len(set(ids))
        results[fixture] = {
            "count": len(ids),
            "modules": dict(Counter(node.split("::")[0] for node in ids)),
            "markers": dict(Counter(m for _, markers in selected for m in sorted(set(markers)))),
            "nodes": ids,
        }
    return {"all_api_cases": len(rows), "consumers": results}


class Consumers:
    def pytest_collection_finish(self, session):
        self.report = consumers([
            (item.nodeid, item.fixturenames, [m.name for m in item.iter_markers()])
            for item in session.items
        ])


def collect():
    plugin = Consumers()
    result = pytest.main(["-o", "addopts=", "--collect-only", "-qq", "tests/api"], plugins=[plugin])
    assert result == 0
    return plugin.report


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read(path, query="PRAGMA user_version"):
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as db:
        return db.execute(query).fetchall()


def sidecars(path):
    return {suffix: p.stat().st_size for suffix in ("-wal", "-shm", "-journal")
            if (p := Path(str(path) + suffix)).exists()}


def isolate(root, source, copy, check):
    assert source.resolve(strict=True).is_relative_to(root)
    report = {"initial_sidecars_bytes": sidecars(source)}
    gc.collect()
    report["after_gc_sidecars_bytes"] = sidecars(source)
    mode, = read(source, "PRAGMA journal_mode")
    report["journal_mode"] = mode[0]
    assert read(source) == [(0,)]
    metadata, = read(source, "SELECT metadata_json FROM runs WHERE run_id='run'")
    report["calendar"] = json.loads(metadata[0])["run_calendar"]
    report["storage"] = read(source, "SELECT storage_format FROM run_saved_storage_formats WHERE run_id='run'")
    report["saved_revisions"] = read(source, "SELECT COUNT(*) FROM branch_saved_revisions")[0][0]
    assert report["saved_revisions"] > 1

    first = root / "consumer-1.db"
    copy(source, first)
    with closing(sqlite3.connect(first)) as db:
        db.execute("PRAGMA user_version=121")
    second = root / "consumer-2.db"
    copy(source, second)
    assert read(first) == [(121,)] and read(second) == read(source) == [(0,)]
    report["private_write_versions"] = [121, 0, 0]

    # The only injected value is non-sporting SQLite metadata on this temporary source.
    # Never switch journal mode to manufacture the WAL condition.
    assert report["journal_mode"] == "wal"
    with closing(sqlite3.connect(source)) as writer:
        main = sha(source)
        report["before_writer_sidecars_bytes"] = sidecars(source)
        writer.execute("PRAGMA user_version=122")
        assert read(source) == [(122,)]
        after = root / "consumer-3.db"
        copy(source, after)
        assert read(after) == [(122,)]
        assert read(after, "PRAGMA quick_check") == [("ok",)]
        assert read(second) == [(0,)]
        assert sha(source) == main
        assert sidecars(source)["-wal"] > 0
        report["writer"] = {
            "main_sha256_before": main, "main_sha256_while_open": sha(source),
            "sidecars_bytes": sidecars(source), "new_clone_user_version": 122,
            "previous_clone_user_version": 0, "new_clone_quick_check": "ok",
            "checks": check(source),
        }
        assert sha(source) == main
    gc.collect()
    report["main_sha256_after_close_and_gc"] = sha(source)
    report["main_bytes"] = source.stat().st_size
    return report


def factory(root):
    return SimpleNamespace(
        mktemp=lambda name: Path(tempfile.mkdtemp(dir=root, prefix=name + "-"))
    )


def storage_faults(root):
    from beta_engine.api import deps
    from beta_engine.infrastructure.db.saved_v2_store import SavedV2IntegrityError
    from tests.api import conftest
    from tests.api import test_saved_v2_bounded_cold_lineage as v2
    from tests.api import test_storage_fault_resilience_http as faults
    from tests.support.storage_faults import compact_copy

    original = deps.uuid4
    f = factory(root)
    with closing(conftest.storage_fault_seed.__wrapped__(f)) as session:
        seed = next(session)
        assert deps.uuid4 is original and seed.resolve(strict=True).is_relative_to(root)
        assert not read(seed, "SELECT storage_format FROM run_saved_storage_formats WHERE run_id='run'")
        assert faults.prepared.__wrapped__(seed) == seed
        # Both environment paths below are our own generated W6 inline-v1 source.
        with patch.dict(os.environ, {V2: str(seed), V1: str(seed), "GLOBAL_SLOT_CALENDAR": "80"}):
            assert conftest.prepared_slots_v2.__wrapped__(f) == seed
            assert conftest.prepared_slots.__wrapped__(f, None) == seed
            with pytest.raises(SavedV2IntegrityError, match="no valid storage envelope"):
                v2.test_saved_v2_fixture_is_a_long_native_lineage(seed)

        def check(source):
            faults.test_storage_health_endpoint_is_read_only_and_reports_integrity(source, root)
            assert read(root / "health.db") == [(122,)]
            assert list(session) == []  # tear down while the committed WAL is still attached
            return {"storage_health_test_body": "passed", "clone_user_version": 122,
                    "session_teardown_accepted": True}

        isolation = isolate(root, seed, compact_copy, check)
        assert isolation["calendar"]["weeks_per_year"] == 6
        return {
            "preparation": "Real HTTP ready(server, 6), fixed identity sequence, VACUUM copy.",
            "id_factory_restored": deps.uuid4 is original,
            "v1_override": "A supplied W6 path takes precedence over GLOBAL_SLOT_CALENDAR=80.",
            "wrong_v2_override": "W6 v1 accepted by fixture. The explicit lineage test rejected it with SavedV2IntegrityError.",
            "isolation": isolation,
        }


def slots_v2(root):
    from beta_engine.infrastructure.db.saved_v2_store import FORMAT
    from tests.api import conftest
    from tests.api import test_calendar_global_slots as slots
    from tests.api import test_saved_v2_bounded_cold_lineage as lineage

    f = factory(root)
    get = conftest.prepared_slots_v2.__wrapped__
    assert STORAGE not in os.environ
    for invalid in (root, root / "absent.db"):
        with patch.dict(os.environ, {V2: str(invalid)}), pytest.raises(AssertionError):
            get(f)
    wrong = root / "not-sqlite.db"
    wrong.write_bytes(b"synthetic invalid input")
    with patch.dict(os.environ, {V2: str(wrong)}):
        assert get(f) == wrong
        with pytest.raises(sqlite3.DatabaseError, match="not a database"):
            lineage.lineage(wrong)
    assert wrong.read_bytes() == b"synthetic invalid input"

    def interrupt(server, width):
        assert width == 52 and os.environ[STORAGE] == "saved_v2"
        raise KeyboardInterrupt

    with patch.object(slots, "ready", interrupt), pytest.raises(KeyboardInterrupt):
        get(f)
    assert STORAGE not in os.environ
    with patch.dict(os.environ, {V2: "", STORAGE: "v1"}):
        source = get(f)
        assert os.environ[STORAGE] == "v1"
    assert STORAGE not in os.environ
    assert source.resolve(strict=True).is_relative_to(root)
    assert read(source, "SELECT storage_format FROM run_saved_storage_formats WHERE run_id='run'") == [(FORMAT,)]
    lineage.test_saved_v2_fixture_is_a_long_native_lineage(source)
    rows = lineage.lineage(source)

    def check(seed):
        with patch.dict(os.environ, {V2: str(seed), STORAGE: "v1"}):
            assert get(f) == seed and os.environ[STORAGE] == "v1"
            lineage.test_saved_v2_fixture_is_a_long_native_lineage(seed)
            slots.copy_database(get(f), root / "override.db")
        assert read(root / "override.db") == [(122,)]
        return {"explicit_lineage_test_body": "passed", "override_clone_user_version": 122,
                "fixture_teardown": "none"}

    isolation = isolate(root, source, slots.copy_database, check)
    assert isolation["calendar"]["weeks_per_year"] == 52
    return {
        "preparation": "Real HTTP W52 parallel slots through W6. Empty override falls back to the builder.",
        "lineage_entries": len(rows),
        "large_entries": sum(chars >= lineage.LARGE for _, chars, _ in rows),
        "selected_overrides": {
            "missing_or_directory": "rejected before consumer",
            "invalid_sqlite_file": "accepted by fixture, rejected by lineage with DatabaseError",
            "local_v2_path": "same path returned without a new build",
        },
        "new_storage_environment": {
            "interruption_before_ready": "restored absence", "normal_build": "restored v1",
            "valid_override": "remained v1",
        },
        "isolation": isolation,
    }


if __name__ == "__main__":
    mode, = sys.argv[1:]
    assert mode in ("collect", "storage", "slots")
    assert not any(key.startswith(("GLOBAL_SLOT_", "BETA_ENGINE_", "PYTEST_")) for key in os.environ)
    assert shutil.disk_usage(".").free > 3 * 1024**3
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() == CONTROL
    assert not subprocess.check_output(["git", "status", "--porcelain"])
    start = time.perf_counter()
    if mode == "collect":
        result = collect()
    else:
        with tempfile.TemporaryDirectory() as folder:
            result = (storage_faults if mode == "storage" else slots_v2)(Path(folder).resolve())
    usage = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    assert not subprocess.check_output(["git", "status", "--porcelain"])
    print(json.dumps({
        "commit": CONTROL, "mode": mode, "sqlite": sqlite3.sqlite_version, "result": result,
        "diagnostic_only": {
            "wall_after_import_s": time.perf_counter() - start,
            "self_user_s": usage.ru_utime, "self_sys_s": usage.ru_stime,
            "self_maxrss_kib": usage.ru_maxrss, "self_inblock": usage.ru_inblock,
            "self_oublock": usage.ru_oublock, "child_user_s": children.ru_utime,
            "child_sys_s": children.ru_stime, "child_peak_kib": children.ru_maxrss,
        },
    }, sort_keys=True))
