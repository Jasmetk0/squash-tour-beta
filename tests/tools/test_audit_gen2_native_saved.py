"""Run the private audit against actual native Gen II SQLite, not mocked receipts."""

import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest

from tests.support.gen2_native import NativeScenario

pytestmark = pytest.mark.pr_critical


def _digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


@pytest.fixture(scope="module")
def saved(tmp_path_factory):
    path = tmp_path_factory.mktemp("private-native-audit") / "source.sqlite"
    career = NativeScenario().create(path)
    with career.serve() as tour:
        tour.step("transition", "advance-week")
        saved_view = tour.save()
    # This writable connection is only to prepare the disposable test fixture.
    with closing(sqlite3.connect(path)) as db:
        head, root = db.execute(
            "SELECT head_revision_id, head_root FROM l5_branches WHERE branch_id=?",
            (career.source,),
        ).fetchone()
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
    assert head == saved_view["saved_head_revision_id"]
    assert sorted(p.name for p in path.parent.iterdir()) == [path.name]
    return path, career.run, career.source, head, root


def _run(saved, *, path=None, digest=None, revision=None, root=None, extra=()):
    original, run, branch, expected_head, expected_root = saved
    path = path or original
    return subprocess.run(
        [sys.executable, "-m", "tools.audit_gen2_native_saved", "--db", str(path),
         "--sha256", digest or _digest(path), "--run", run, "--branch", branch,
         "--revision", revision or expected_head, "--root", root or expected_root, *extra],
        capture_output=True, text=True, timeout=120,
    )


@pytest.mark.parametrize("replay", [False, True])
def test_actual_native_saved_audit_is_query_only(saved, replay):
    path, _, _, head, root = saved
    before = _digest(path)
    result = _run(saved, extra=("--replay",) if replay else ())
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert (report["head"], report["root"], report["input_sha256"]) == (head, root, before)
    assert report["authenticated_revisions"] == 2
    assert report["checkpoint"]["revision_id"] == head
    assert report["sqlite_quick_check"] == "ok"
    if replay:
        assert report["scope"] == "checkpoint-and-replay"
        assert report["sporting_replay"]["steps"] == 1
        assert report["sporting_replay"]["anchor"] == "not-used"
    else:
        assert report["scope"] == "checkpoint-only"
        assert report["sporting_replay"] is None
    assert before == _digest(path)
    assert sorted(p.name for p in path.parent.iterdir()) == [path.name]


@pytest.mark.parametrize("change", [{"digest": "0"*64}, {"root": "0"*64}, {"revision": "wrong"}])
def test_refuse_unreviewed_pin(saved, change):
    result = _run(saved, **change)
    assert result.returncode == 2 and "Audit failed:" in result.stderr


@pytest.mark.parametrize("suffix", ["-wal", "-shm", "-journal"])
def test_any_live_sidecar_refused(saved, tmp_path, suffix):
    path = tmp_path / "source.sqlite"
    shutil.copyfile(saved[0], path)
    path.with_name(path.name + suffix).touch()
    before = _digest(path)
    result = _run(saved, path=path)
    assert result.returncode == 2 and "closed SQLite" in result.stderr
    assert before == _digest(path)


def test_dirty_draft_cannot_be_audited_as_closed(saved, tmp_path):
    path = tmp_path / "source.sqlite"
    shutil.copyfile(saved[0], path)
    with closing(sqlite3.connect(path)) as db:
        db.execute("INSERT INTO l5_drafts VALUES (?, ?, ?, ?, ?, ?)",
                   (saved[2], 1, saved[4], "parent", "link", b"uncommitted"))
        db.commit()
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
    before = _digest(path)
    result = _run(saved, path=path)
    assert result.returncode == 2 and "without drafts" in result.stderr
    assert before == _digest(path)


def test_restored_native_saved_preserves_reviewed_checkpoint(tmp_path):
    """The reference career was rewound; audit the Restore head, not its target."""
    path = tmp_path / "restored.sqlite"
    career = NativeScenario().create(path)
    with career.serve() as tour:
        tour.step("transition", "advance-to-w2")
        target = tour.save()
        target_head = target["saved_head_revision_id"]
        tour.step("transition", "advance-to-w3")
        later = tour.save()
        assert later["saved_head_revision_id"] != target_head
        receipt = tour.restore(target_head)
        restored = tour.view()
        assert restored["saved_head_revision_id"] == receipt["saved_revision"]["revision_id"]
        assert restored["checkpoint_fingerprint"] == target["checkpoint_fingerprint"]
    with closing(sqlite3.connect(path)) as db:
        head, root = db.execute(
            "SELECT head_revision_id, head_root FROM l5_branches WHERE branch_id=?",
            (career.source,),
        ).fetchone()
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
    assert head == restored["saved_head_revision_id"] != target_head
    before = _digest(path)
    result = _run((path, career.run, career.source, head, root), extra=("--replay",))
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["authenticated_revisions"] == 4
    assert report["checkpoint"]["fingerprint"] == target["checkpoint_fingerprint"]
    assert report["sporting_replay"]["revisions"] == 3
    assert report["sporting_replay"]["steps"] == 2
    assert report["head"] == head
    assert _digest(path) == before
