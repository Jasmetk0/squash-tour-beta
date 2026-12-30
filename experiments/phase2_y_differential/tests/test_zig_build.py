"""Compiler safety checks without invoking a toolchain or importing a binary."""

import sys
from pathlib import Path

import pytest

from experiments.phase2_y_differential import zig_build


@pytest.mark.parametrize(
    "root",
    [Path("relative"), zig_build.WORK, zig_build.WORK / ".." / "outside"],
)
def test_requires_resolved_private_scratch_root(root):
    with pytest.raises(ValueError, match="lab work"):
        zig_build.build(root, Path(sys.executable))


@pytest.mark.parametrize(
    "variable", ["TMP", "TEMP", "TMPDIR", "ZIG_LOCAL_CACHE_DIR", "ZIG_GLOBAL_CACHE_DIR"]
)
def test_refuses_foreign_cache_or_temporary_directory(monkeypatch, variable):
    root = zig_build.WORK / "fixture"
    monkeypatch.setattr(Path, "cwd", staticmethod(lambda: root))
    for key in ("TMP", "TEMP", "TMPDIR", "ZIG_LOCAL_CACHE_DIR", "ZIG_GLOBAL_CACHE_DIR"):
        monkeypatch.setenv(key, str(root / key))
    monkeypatch.setenv(variable, str(zig_build.WORK.parent))
    with pytest.raises(ValueError, match="lab work"):
        zig_build.build(root, Path(sys.executable))
