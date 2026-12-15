"""Private reference checkpoint acceptance on actual production HTTP and SQLite."""

from contextlib import closing
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from tests.api.test_calendar_global_slots import ready
from tests.api.test_calendar_tour_flow import command, inspect
from tests.api.test_gen2_internal import TOUR, call, gen2_save, invoke, serve
from tests.api.test_saved_revision_history_api import ApiServer
from tools.phase6_checkpoint_verify import Scope, check_boundary


pytestmark = pytest.mark.smoke
OWNER = ("--run", "run", "--branch", "branch")


def cli(*args, reject=None):
    child = subprocess.run(
        [sys.executable, "-m", "tools.phase6_checkpoint", *map(str, args)],
        capture_output=True, text=True, timeout=120,
    )
    if reject is not None:
        assert child.returncode != 0 and reject in child.stderr, child.stderr
        return None
    assert child.returncode == 0, child.stderr
    return json.loads(child.stdout.splitlines()[-1])


def _native(tmp_path):
    source, archive, restored = (tmp_path / n for n in ("original.db", "native", "native-copy.db"))
    with ApiServer(database_url=f"sqlite:///{source}") as server:
        ready(server)
        head = inspect(server)["saved_head_revision_id"]
    with closing(sqlite3.connect(source)) as db:
        raw, = db.execute("SELECT payload_json FROM branch_saved_revisions WHERE revision_id=?", (head,)).fetchone()
    root = hashlib.sha256(raw.encode() if isinstance(raw, str) else raw).hexdigest()
    receipt = cli("create", source, archive, *OWNER, "--native", "--saved-head", head, "--root", root)
    cli("restore", archive, restored, "--manifest-sha256", receipt["manifest_sha256"])
    target = tmp_path / "career.db"
    subprocess.run(invoke("migrate", restored, target, *OWNER, "--saved-head", head), timeout=120, check=True)
    return target


def _play(url, name):
    current = call("GET", url, 200)
    assert current["saved"]
    cmd = command(current, "next-slot", name=name)
    preview = call("POST", url + "/preview", 200, cmd)
    result = call("POST", url + "/execute", 201, {
        "command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    })
    assert result["impact"]["selected_match_ids"]
    assert not call("GET", url, 200)["saved"]


def _pointer(db):
    return db.execute("SELECT head_revision_id, head_root FROM l5_branches").fetchone()


def _capture_live(source, archive):
    with serve(source, *OWNER) as (base, _), closing(sqlite3.connect(source)) as snapshot:
        url = base + TOUR
        # Pin the old head so the subsequent Save cannot be checkpointed out of WAL.
        snapshot.execute("BEGIN")
        before, root = _pointer(snapshot)
        _play(url, "before-archive")
        cli("create", source, archive, *OWNER, "--saved-head", before, "--root", root, reject="Working Draft")
        assert not archive.exists()
        head = gen2_save(url, call("GET", url, 200))
        with closing(sqlite3.connect(source)) as current:
            saved, root = _pointer(current)
        assert before != saved == head and _pointer(snapshot)[0] == before
        assert Path(str(source) + "-wal").stat().st_size > 0
        receipt = cli("create", source, archive, *OWNER, "--saved-head", head, "--root", root)
        assert receipt["saved_head"] == head and receipt["root"] == root
    return receipt


def _continue(restored, receipt):
    with serve(restored, *OWNER) as (base, _):
        url = base + TOUR
        assert call("GET", url, 200)["saved_head_revision_id"] == receipt["saved_head"]
        _play(url, "after-archive")
        next_head = gen2_save(url, call("GET", url, 200))
        assert next_head != receipt["saved_head"]
    with serve(restored, *OWNER) as (base, _):
        current = call("GET", base + TOUR, 200)
        assert current["saved"] and current["saved_head_revision_id"] == next_head


def _reject_changes(archive, restored, digest):
    target = restored.with_name("blocked.db")
    cli("restore", archive, restored, "--manifest-sha256", digest, reject="FileExistsError")
    wal = Path(str(target) + "-wal")
    wal.write_bytes(b"existing")
    cli("restore", archive, target, "--manifest-sha256", digest, reject="FileExistsError")
    assert wal.read_bytes() == b"existing"
    wal.unlink()
    cli("restore", archive, target, "--manifest-sha256", "0" * 64, reject="independent receipt")
    payload = archive / "career.sqlite"
    with payload.open("ab") as stream:
        stream.write(b"changed")
    cli("restore", archive, target, "--manifest-sha256", digest, reject="digest or size")
    assert not target.exists()


def test_reference_backup_restore_real_continuation(tmp_path):
    source = _native(tmp_path)
    archive, restored = tmp_path / "slot", tmp_path / "copy.db"
    receipt = _capture_live(source, archive)
    digest = receipt["manifest_sha256"]
    assert {p.name for p in archive.iterdir()} == {"manifest.json", "career.sqlite"}
    manifest = json.loads((archive / "manifest.json").read_bytes())
    assert manifest["verification"]["saved"]["command_seed_values"] == [231]
    report = cli("restore", archive, restored, "--manifest-sha256", digest, "--replay")
    assert report["replay"]["steps"] == 1 and report["replay"]["anchor"] == "not-used"
    assert hashlib.sha256(restored.read_bytes()).hexdigest() == manifest["database"]["sha256"]
    _continue(restored, receipt)
    assert hashlib.sha256((archive / "career.sqlite").read_bytes()).hexdigest() == manifest["database"]["sha256"]
    with closing(sqlite3.connect(source)) as db:
        assert _pointer(db) == (receipt["saved_head"], receipt["root"])
        db.execute("UPDATE l5_blobs SET body=X'00' WHERE rowid=(SELECT min(rowid) FROM l5_blobs)")
        db.commit()
    rejected = tmp_path / "damaged"
    cli("create", source, rejected, *OWNER, "--saved-head", receipt["saved_head"],
        "--root", receipt["root"], reject="is truncated or has trailing bytes")
    assert not rejected.exists()
    _reject_changes(archive, restored, digest)


def test_scope_and_extra_timelines_fail_closed():
    from beta_engine.experiment_gen2.l5store import FORMAT_L5, SCHEMA_L5

    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(SCHEMA_L5)
        db.executemany("INSERT INTO l5_meta VALUES (?, ?)", [("format", FORMAT_L5), ("run_id", "run")])
        db.execute("INSERT INTO l5_branches VALUES ('branch','saved','root')")
        scope = Scope("run", "branch", "saved", "root", False)
        check_boundary(db, scope)
        for key in ("run", "branch", "saved_head", "root"):
            with pytest.raises(ValueError):
                check_boundary(db, replace(scope, **{key: "foreign"}))
        db.execute("INSERT INTO l5_branches VALUES ('another','saved','root')")
        with pytest.raises(ValueError):
            check_boundary(db, scope)
