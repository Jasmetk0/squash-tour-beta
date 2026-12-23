"""CLI audit must replay the committed WAL without checkpointing it on close."""

import shutil
from hashlib import file_digest

import pytest

from tests.api.test_gen2_native_sporting import _head, _save, _step
from tests.support.gen2_http import run_cli, serve_process
from tests.support.gen2_native import NativeScenario


def _sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


@pytest.mark.smoke
def test_cli_audit_reads_pending_wal_without_checkpoint(tmp_path):
    path = tmp_path / "generated.sqlite"
    opening = NativeScenario().create(path).opening
    run, branch = opening["run_id"], opening["branch_id"]
    owner = ("--run", run, "--branch", branch)
    with serve_process(path, *owner) as (base, _, child):
        url = f"{base}/admin/runs/{run}/branches/{branch}/calendar-tour"
        _step(url, "transition", "audit-wal")
        saved = _save(url)["saved_head_revision_id"]
        # Only this owned test process. Stop after acknowledged Save, before
        # SQLite can checkpoint on normal shutdown (including on POSIX).
        child.kill()
        child.wait(timeout=10)

    wal = path.with_name(path.name + "-wal")
    assert wal.stat().st_size > 32
    # Prove that ignoring the WAL would read a stale head.
    stale = tmp_path / "main-only.sqlite"
    shutil.copyfile(path, stale)
    assert _head(stale, branch)[0] == opening["revision_id"] != saved
    head = _head(path, branch)
    assert head[0] == saved
    before = _sha(path), _sha(wal)
    report = run_cli("audit", path, *owner)
    assert report["started_at"] == opening["revision_id"]
    assert report["head"] == saved and report["steps"] == 1
    assert report["anchor"] == "not-used"
    assert _head(path, branch) == head
    assert (_sha(path), _sha(wal)) == before
