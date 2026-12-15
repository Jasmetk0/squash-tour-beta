"""Inputs and outputs for a private, reproducible FIFA measurement series."""

from __future__ import annotations

import os
from pathlib import Path

from scripts.profile_native_week_ab import require

LABELS = ("a1", "b1", "b2", "a2", "ae", "be")


def workspace():
    """Use one private directory across both clean checkouts and all six runs."""
    name = os.environ.get("TMPDIR")
    require(name and Path(name).is_absolute(), "Set TMPDIR to a private absolute path")
    base = Path(name).resolve(strict=True)
    require(base.is_dir() and base.stat().st_uid == os.getuid(), "Use a directory you own")
    require(base.stat().st_mode & 0o077 == 0, "TMPDIR must be private")
    require(not base.is_relative_to(Path.cwd()), "Keep results outside the checkout")
    root = base / "fifa-fixtures"
    root.mkdir(mode=0o700, exist_ok=True)
    require(not root.is_symlink() and root.is_dir(), "Invalid results directory")
    return root


def capture(root, label):
    require(label in LABELS, "Unknown measurement")
    path = root / f"fx-{label}"
    require(not path.is_symlink(), "Invalid measurement directory")
    return path


def read_artifact(root, name):
    require(name in {"measurements.json", "run.json", "events.jsonl"}, "Unknown file")
    path = root / name
    require(not path.is_symlink() and path.is_file(), f"Expected a regular {name}")
    return path.read_text(encoding="utf-8")
