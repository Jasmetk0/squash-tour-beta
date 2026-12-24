"""Shared safe filesystem output helpers for Gen II diagnostic CLI tools."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def reject_bad_path_text(raw: str, label: str) -> None:
    """Reject empty paths, NUL bytes, and parent-directory traversal segments."""
    if not raw or "\x00" in raw:
        raise ValueError(f"{label} must be a non-empty path without NUL bytes")
    if ".." in Path(raw).parts:
        raise ValueError(f"{label} must not contain '..' path segments")


def reject_symlinks(path: Path, label: str) -> None:
    """Reject symlinks on the target path or any ancestor directory."""
    current = path
    while True:
        if os.path.islink(current):
            raise ValueError(f"{label} must not traverse or target a symlink: {current}")
        parent = current.parent
        if parent == current:
            return
        current = parent


def resolve_safe_output_dir(raw_dir: str, *, repo_root: Path) -> Path:
    """Return a validated absolute non-symlink directory strictly outside ``repo_root``."""
    reject_bad_path_text(raw_dir, "output directory")
    abs_path = Path(os.path.abspath(raw_dir))
    reject_symlinks(abs_path, "output directory")
    resolved = Path(os.path.realpath(abs_path))
    repo_resolved = repo_root.resolve()
    if resolved == repo_resolved or resolved.is_relative_to(repo_resolved):
        raise ValueError("output directory must be outside the repository checkout")
    return resolved


def ensure_safe_dir_fd(parent_dir: Path) -> int:
    """Create ``parent_dir`` if needed and open it with ``O_DIRECTORY | O_NOFOLLOW``."""
    parent_dir.mkdir(parents=True, exist_ok=True)
    reject_symlinks(parent_dir, "output directory")
    dir_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    return os.open(parent_dir, dir_flags)


def write_safe_json(raw_path: str, payload: dict[str, Any], *, repo_root: Path) -> Path:
    """Write JSON strictly to a validated non-symlink file outside ``repo_root``."""
    reject_bad_path_text(raw_path, "output JSON path")
    raw_dir, raw_name = os.path.split(raw_path)
    match = SAFE_FILENAME_RE.fullmatch(raw_name)
    if match is None:
        raise ValueError(f"Invalid output JSON filename: {raw_name!r}")
    safe_name = match.group(0)
    parent_dir = resolve_safe_output_dir(raw_dir or ".", repo_root=repo_root)
    if os.path.islink(parent_dir / safe_name):
        raise ValueError(f"output JSON path must not target a symlink: {safe_name}")
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    open_flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    dir_fd = ensure_safe_dir_fd(parent_dir)
    try:
        file_fd = os.open(safe_name, open_flags, 0o600, dir_fd=dir_fd)
    finally:
        os.close(dir_fd)
    with os.fdopen(file_fd, "w", encoding="utf-8") as handle:
        handle.write(text)
    return parent_dir / safe_name
