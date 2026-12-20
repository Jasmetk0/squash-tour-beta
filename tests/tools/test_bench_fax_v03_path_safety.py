"""Path safety for the full-season diagnostic runner (never touch real career data)."""
import json
import sqlite3

import pytest

from tools import bench_fax_v03_full_season as bench

pytestmark = pytest.mark.pr_critical


def test_database_without_metadata_survives_actual_runner(tmp_path):
    db = tmp_path / "career.sqlite"
    with sqlite3.connect(db) as connection:
        connection.execute("CREATE TABLE career (name TEXT)")
        connection.execute("INSERT INTO career VALUES ('keep me')")
    before = db.read_bytes()
    with pytest.raises(FileExistsError, match="preserve all files"):
        bench.run_benchmark(db_path=db, verbose=False)
    assert db.read_bytes() == before
    assert not db.with_suffix(".meta.json").exists()


@pytest.mark.parametrize("suffix", ["-wal", "-journal", "-shm"])
def test_stale_sidecar_is_never_unlinked(tmp_path, suffix):
    db = tmp_path / "career.sqlite"
    occupied = db.with_name(db.name + suffix)
    occupied.write_bytes(b"valuable recovery bytes")
    with pytest.raises(FileExistsError, match="preserve all files"):
        bench._resume_metadata(db)
    assert occupied.read_bytes() == b"valuable recovery bytes"
    assert not db.exists()


def test_orphan_metadata_is_preserved(tmp_path):
    db = tmp_path / "career.sqlite"
    meta = db.with_suffix(".meta.json")
    meta.write_text('{"run_id":"old","branch_id":"old"}', encoding="utf-8")
    before = meta.read_bytes()
    with pytest.raises(FileExistsError):
        bench._resume_metadata(db)
    assert meta.read_bytes() == before


def test_fresh_path_and_valid_resume(tmp_path):
    db = tmp_path / "career.sqlite"
    assert bench._resume_metadata(db) is None
    db.write_bytes(b"sqlite sentinel")
    meta = db.with_suffix(".meta.json")
    expected = {"run_id": "run", "branch_id": "branch"}
    meta.write_text(json.dumps(expected), encoding="utf-8")
    assert bench._resume_metadata(db) == expected
    assert db.read_bytes() == b"sqlite sentinel"


@pytest.mark.parametrize("metadata", ['{}', '[]', '{"run_id":"r","branch_id":""}', 'not JSON'])
def test_invalid_metadata_never_causes_fresh_creation(tmp_path, metadata):
    db = tmp_path / "career.sqlite"
    db.write_bytes(b"existing career")
    meta = db.with_suffix(".meta.json")
    meta.write_text(metadata, encoding="utf-8")
    with pytest.raises(ValueError):
        bench._resume_metadata(db)
    assert db.read_bytes() == b"existing career"
    assert meta.read_text(encoding="utf-8") == metadata


@pytest.mark.parametrize("suffix", ["db", "meta", "-wal", "-journal", "-shm"])
def test_report_cannot_alias_any_sqlite_path(tmp_path, suffix):
    db = tmp_path / "career.sqlite"
    path = db if suffix == "db" else db.with_suffix(".meta.json") if suffix == "meta" else db.with_name(db.name + suffix)
    with pytest.raises(ValueError, match="must not alias"):
        bench._check_json_destination(path, db)


def test_dangling_symlink_blocks_fresh_creation(tmp_path):
    db = tmp_path / "career.sqlite"
    db.symlink_to(tmp_path / "missing.sqlite")
    with pytest.raises(FileExistsError):
        bench._resume_metadata(db)
    assert db.is_symlink()


def test_hardlinked_copy_cannot_modify_original(tmp_path):
    original = tmp_path / "reference.sqlite"
    original.write_bytes(b"private reference career")
    db = tmp_path / "career.sqlite"
    db.hardlink_to(original)
    db.with_suffix(".meta.json").write_text('{"run_id":"r","branch_id":"b"}', encoding="utf-8")
    with pytest.raises(FileExistsError, match="hard-linked"):
        bench._resume_metadata(db)
    assert original.read_bytes() == b"private reference career"


def test_report_collision_stops_before_running(tmp_path, monkeypatch):
    destination = tmp_path / "report.json"
    destination.write_text("previous evidence", encoding="utf-8")
    monkeypatch.setattr(bench.sys, "argv", ["bench", "--json-out", str(destination)])
    monkeypatch.setattr(bench, "run_benchmark", lambda **kw: pytest.fail("simulation must not start"))
    with pytest.raises(FileExistsError, match="already exists"):
        bench.main()
    assert destination.read_text(encoding="utf-8") == "previous evidence"


def test_report_is_written_exclusively(tmp_path, monkeypatch):
    destination = tmp_path / "report.json"
    monkeypatch.setattr(bench.sys, "argv", ["bench", "--json-out", str(destination)])

    def simulate(**kw):
        # Another process occupies the destination after preflight.
        destination.write_text("keep concurrent evidence", encoding="utf-8")
        return {"weeks": []}

    monkeypatch.setattr(bench, "run_benchmark", simulate)
    with pytest.raises(FileExistsError):
        bench.main()
    assert destination.read_text(encoding="utf-8") == "keep concurrent evidence"


@pytest.mark.parametrize("settings,match", [
    ({"planned_seasons": 0}, "planned seasons"),
    ({"planned_seasons": 50}, "planned seasons"),
    ({"planned_seasons": True}, "planned seasons"),
    ({"planned_seasons": 2, "run_finals": False}, "requires native Finals"),
    ({"chronological_closure": True, "run_finals": False}, "requires native Finals"),
    ({"planned_seasons": 2, "target_ordinal": 184}, "outside the configured Run"),
])
def test_invalid_multi_season_configuration_does_not_create_database(tmp_path, settings, match):
    db = tmp_path / "career.sqlite"
    with pytest.raises(ValueError, match=match):
        bench.run_benchmark(db_path=db, verbose=False, **settings)
    assert not db.exists() and not db.with_suffix(".meta.json").exists()
