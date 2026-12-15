"""Constrain inventory reads and writes to the reviewed workspace."""

import os
import sys
from argparse import Namespace
from pathlib import Path

import pytest

from tools.suite_inventory.__main__ import (
    check_frontend_tools,
    create,
    main,
)
from tools.suite_inventory.paths import Workspace

pytestmark = pytest.mark.pr_critical


def test_inventory_creation_rejects_nonlocal_paths_before_collection(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["inventory", "build", "--output", "../outside"])
    with pytest.raises(SystemExit) as invalid:
        main()
    assert invalid.value.code == 2
    assert "outside the allowed directory" in capsys.readouterr().err
    project = tmp_path / "project"
    project.mkdir()
    workspace = Workspace(project)
    destination = Path("work/new")
    args = {"root": project, "output": destination, "review": None, "timings": None}
    for change in (
        {"root": tmp_path},
        {"root": Path("work/../work/source")},
        {"timings": project / "timing.json"},
        {"timings": Path("work/../timing.json")},
        {"review": workspace.committed / "summary.json"},
        {"output": tmp_path / "outside"},
        {"output": Path("work/../../outside")},
        {"output": Path("work/source/.git/objects/inventory")},
        {"output": Path("work/source/.GIT/new")},
        {"output": workspace.committed},
        {"output": workspace.scratch},
    ):
        with pytest.raises(ValueError):
            create(Namespace(**{**args, **change}), workspace)
    assert not workspace.scratch.exists()
    assert not (tmp_path / "outside").exists()
    clone = workspace.scratch / "source"
    clone.mkdir(parents=True)
    nested = Namespace(**{**args, "root": clone, "output": clone / "tests/new"})
    with pytest.raises(ValueError, match="outside the audited clone"):
        create(nested, workspace)
    assert not (clone / "tests").exists()


def test_committed_inputs_are_read_only_and_scratch_inputs_are_confined(tmp_path):
    workspace = Workspace(tmp_path)
    committed = workspace.committed
    committed.mkdir(parents=True)
    (committed / "review.json").write_text('{"records": {}}', encoding="utf-8")
    (committed / "summary.json").write_bytes(b"{}")
    (committed / "inventory.json.gz").write_bytes(b"data")
    assert workspace.load(committed) == ({}, b"data")
    assert workspace.review(committed / "review.json") == {"records": {}}
    with pytest.raises(ValueError, match="inside work/"):
        workspace.save(committed, b"tampered", b"{}")
    assert workspace.load(committed) == ({}, b"data")
    target = workspace.scratch / "nested/report"
    workspace.save(target, b"archive", b"{}")
    assert workspace.load(target.relative_to(tmp_path)) == ({}, b"archive")
    assert workspace.source(Path("work/nested")) == target.parent
    assert workspace.review(target / "summary.json") == {}
    assert workspace.timings(target / "summary.json") == {}
    with pytest.raises(ValueError, match="regular file"):
        workspace.review(target)
    with pytest.raises(ValueError, match="checkout directory"):
        workspace.source(target / "summary.json")


def test_symlinks_and_special_files_are_rejected_before_io(tmp_path):
    workspace = Workspace(tmp_path)
    scratch = workspace.scratch
    scratch.mkdir()
    (scratch / "web").mkdir()
    with pytest.raises(ValueError, match="regular file"):
        workspace.timings(scratch / "web")
    with pytest.raises(ValueError, match="frontend dependencies"):
        check_frontend_tools(scratch)
    if hasattr(os, "mkfifo"):
        pipe = scratch / "pipe"
        os.mkfifo(pipe)
        with pytest.raises(ValueError, match="regular file"):
            workspace.timings(pipe)
    if os.name == "nt":
        return  # Unprivileged Windows cannot reliably create symbolic links.
    outside = tmp_path / "private"
    outside.mkdir()
    (scratch / "web/node_modules").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="symlinks"):
        check_frontend_tools(scratch)
    original = outside / "evidence.json"
    original.write_bytes(b"{}")
    linked = scratch / "linked"
    linked.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="symlinks"):
        workspace.save(linked / "nested", b"invalid", b"invalid")
    assert not (outside / "nested").exists()
    with pytest.raises(ValueError, match="symlinks"):
        workspace.source(linked)
    source = scratch / "input.json"
    source.symlink_to(original)
    with pytest.raises(ValueError, match="symlinks"):
        workspace.timings(source)
    (scratch / "summary.json").write_bytes(b"{}")
    report = scratch / "report"
    report.mkdir()
    (report / "summary.json").symlink_to(scratch / "summary.json")
    with pytest.raises(ValueError, match="symlinks"):
        workspace.load(report)
