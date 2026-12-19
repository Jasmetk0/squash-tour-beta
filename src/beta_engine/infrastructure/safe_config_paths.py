"""Safe JSON configuration file loading with strict boundary checks."""

from __future__ import annotations

import errno
import json
import os
import stat
from pathlib import Path
from typing import Any


def _has_symlink_component(path: Path) -> bool:
    return any(component.is_symlink() for component in (path, *path.parents))


def _is_json_file_name(source: Path) -> bool:
    return source.suffix.lower() == ".json"


def _has_unsafe_path_text(source: Path) -> bool:
    return ".." in source.parts or "\x00" in str(source)


def _validate_source_path(source: Path) -> None:
    if not _is_json_file_name(source):
        raise ValueError("configuration must be a regular JSON file without traversal")
    if _has_unsafe_path_text(source):
        raise ValueError("configuration must be a regular JSON file without traversal")
    if _has_symlink_component(source):
        raise ValueError("configuration must be a regular JSON file, not a symlink")


def _relative_components(source: Path, trusted_root: Path) -> tuple[Path, tuple[str, ...]]:
    if ".." in trusted_root.parts or _has_symlink_component(trusted_root):
        raise ValueError("configuration trusted root must not be a symlink or contain traversal")
    base = trusted_root.absolute()
    try:
        components = source.absolute().relative_to(base).parts
    except ValueError as exc:
        raise ValueError("configuration path must be within its trusted root") from exc
    if not components:
        raise ValueError("configuration must be a regular JSON file")
    return base, components


def _find_child_entry(directory: Path, name: str, source: Path) -> Path:
    child = next((entry for entry in directory.iterdir() if entry.name == name), None)
    if child is None:
        raise FileNotFoundError(f"configuration file is unavailable: {source}")
    return child


def _require_real_directory(child: Path) -> None:
    if child.is_symlink() or not child.is_dir():
        raise ValueError("configuration directory must not be a symlink")


def _walk_trusted_parents(base: Path, parents: tuple[str, ...], source: Path) -> Path:
    directory = base
    for component in parents:
        child = _find_child_entry(directory, component, source)
        _require_real_directory(child)
        directory = child
    return directory


def _readonly_nofollow_flags() -> int:
    return os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)


def _reraise_symlink_error(exc: OSError) -> None:
    if exc.errno == errno.ELOOP:
        raise ValueError("configuration must be a regular JSON file, not a symlink") from exc
    raise exc


def _open_nofollow(selected: Path, source: Path) -> int:
    try:
        return os.open(selected, _readonly_nofollow_flags())
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"configuration file is unavailable: {source}") from exc
    except OSError as exc:
        _reraise_symlink_error(exc)
        raise AssertionError("unreachable") from exc


def _require_regular_fd(handle: int) -> None:
    if not stat.S_ISREG(os.fstat(handle).st_mode):
        raise ValueError("configuration must be a regular JSON file")


def _close_if_open(handle: int) -> None:
    if handle != -1:
        os.close(handle)


def _read_regular_json_file(selected: Path, source: Path) -> Any:
    handle = _open_nofollow(selected, source)
    try:
        _require_regular_fd(handle)
        with os.fdopen(handle, "r", encoding="utf-8") as fh:
            handle = -1
            return json.load(fh)
    finally:
        _close_if_open(handle)


def _require_not_symlink_file(selected: Path) -> None:
    if selected.is_symlink():
        raise ValueError("configuration must be a regular JSON file, not a symlink")


def open_trusted_json_config(source: str | Path, trusted_root: str | Path) -> Any:
    """Open and parse a regular JSON file contained inside ``trusted_root``.

    Rejects non-JSON suffixes, null bytes, traversal segments, symlinks on the
    source or trusted-root ancestry, non-directory intermediate entries, and
    non-regular targets. Final directory entries are matched by equality via
    ``iterdir()`` and opened with ``O_NOFOLLOW`` where supported.
    """
    source_path = Path(source)
    root_path = Path(trusted_root)
    _validate_source_path(source_path)
    base, components = _relative_components(source_path, root_path)
    directory = _walk_trusted_parents(base, components[:-1], source_path)
    selected = _find_child_entry(directory, components[-1], source_path)
    _require_not_symlink_file(selected)
    return _read_regular_json_file(selected, source_path)


def load_trusted_json_object(source: str | Path, trusted_root: str | Path) -> dict[str, Any]:
    """Load a trusted JSON configuration file and verify its root is an object."""
    payload = open_trusted_json_config(source, trusted_root)
    if not isinstance(payload, dict):
        raise ValueError("configuration must contain a JSON object")  # noqa: TRY004 - preserve loader error contract
    return payload
