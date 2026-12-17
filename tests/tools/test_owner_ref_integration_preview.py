"""Reproduce the owner-ref diagnostic against a real disposable Git repository."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[2] / "tools" / "owner_ref_integration_preview.py"


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.name", "Integration preview tests")
    git(tmp_path, "config", "user.email", "preview@example.invalid")
    path = tmp_path / "conflicting file\ttab"
    path.write_text("shared\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "base")
    base = git(tmp_path, "rev-parse", "HEAD")
    git(tmp_path, "branch", "ancestor")
    git(tmp_path, "switch", "-qc", "candidate")
    path.write_text("candidate\n")
    git(tmp_path, "commit", "-qam", "candidate")
    candidate = git(tmp_path, "rev-parse", "HEAD")
    git(tmp_path, "switch", "-qc", "owner", base)
    path.write_text("owner\n")
    git(tmp_path, "commit", "-qam", "owner")
    owner = git(tmp_path, "rev-parse", "HEAD")
    return tmp_path, path, base, candidate, owner


def preview(tmp, candidate, *owners):
    return subprocess.run(
        [sys.executable, str(TOOL), "--repo", str(tmp), "--candidate", candidate, *owners],
        capture_output=True, check=False, text=True,
    )


def test_cli_records_conflict_without_altering_head_or_checkout(repo):
    tmp, path, base, candidate, owner = repo
    path.write_text("uncommitted owner work")
    before = git(tmp, "status", "--porcelain=v1")
    out = preview(tmp, candidate,
                  "--owner", f"refs/heads/owner={owner}",
                  "--owner", f"refs/heads/ancestor={base}")
    assert out.returncode == 0, out.stderr
    ancestor, conflict = json.loads(out.stdout)["owners"]
    assert ancestor["status"] == "clean_tree_only"
    assert ancestor["conflict_paths"] == []
    assert conflict["status"] == "conflict"
    assert conflict["merge_base"] == base
    assert conflict["conflict_paths"] == conflict["overlap_paths"] == [path.name]
    assert conflict["candidate_only_commits"] == conflict["owner_only_commits"] == 1
    assert git(tmp, "rev-parse", "HEAD") == owner
    assert git(tmp, "status", "--porcelain=v1") == before
    assert path.read_text() == "uncommitted owner work"


def test_cli_emits_no_report_after_ref_drift(repo):
    tmp, _, base, candidate, _ = repo
    out = preview(tmp, candidate, "--owner", f"refs/heads/owner={base}")
    assert out.returncode == 2
    assert "Ref drift" in out.stderr
    assert not out.stdout
