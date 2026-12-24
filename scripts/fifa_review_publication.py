"""Staged publication into a dedicated local FIFA review directory."""

from contextlib import contextmanager
from pathlib import Path
import shutil


def _contents(directory: Path, expected: frozenset[str]):
    if directory.is_symlink():
        raise ValueError("A FIFA review directory cannot be a symbolic link")
    if not directory.exists():
        return None
    files = {}
    for entry in directory.iterdir():
        if entry.name not in expected or entry.is_symlink() or not entry.is_file():
            raise ValueError(f"Unexpected file in FIFA review directory: {entry.name}")
        files[entry.name] = entry.read_bytes()
    return files


def _write(directory: Path, documents: dict[str, bytes]):
    directory.mkdir()
    for name, payload in documents.items():
        if Path(name).name != name or not name.endswith(".json"):
            raise ValueError("Invalid FIFA report filename")
        with (directory / name).open("xb") as stream:
            stream.write(payload)


def _install(target, stage, backup, original, expected):
    if _contents(target, expected) != original:
        raise ValueError("FIFA report destination changed during export")
    if original is None:
        stage.rename(target)
        return
    target.rename(backup)
    try:
        # A concurrent edit between the last check and rename must survive.
        if _contents(backup, expected) != original:
            raise ValueError("FIFA report destination changed during export")
        stage.rename(target)
    except BaseException:
        if not target.exists() and not target.is_symlink():
            backup.rename(target)
        raise
    shutil.rmtree(backup)


@contextmanager
def publish_bundle(target: Path, expected: frozenset[str]):
    """Reserve one destination before work, then install only the complete set.

    A retained workspace can contain the only previous copy following a crash
    or a failed rollback. Never steal the reservation or erase that backup.
    """
    target = target.absolute()
    if target.name in {"", ".", ".."}:
        raise ValueError("A dedicated FIFA report directory is required")
    target.parent.mkdir(parents=True, exist_ok=True)
    workspace = target.with_name(f".{target.name}.fifa-export")
    workspace.mkdir(mode=0o700)
    stage, backup = workspace / "next", workspace / "previous"
    try:
        original = _contents(target, expected)
        documents = {}

        def write(payloads):
            if documents or payloads.keys() != expected:
                raise ValueError("Expected one complete FIFA report bundle")
            documents.update(payloads)
            _write(stage, documents)

        yield write
        if not documents or _contents(stage, expected) != documents:
            raise ValueError("Incomplete or damaged staged FIFA report bundle")
        _install(target, stage, backup, original, expected)
    finally:
        if not backup.exists() and not backup.is_symlink():
            shutil.rmtree(workspace)


def read_bundle(target: Path, expected: frozenset[str]) -> dict[str, bytes]:
    """Take a complete snapshot under the same reservation as the exporter.

    Cooperating callers retry FileExistsError after the owner has finished.
    Never steal the workspace, including when a previous recovery is pending.
    """
    target = target.absolute()
    if target.name in {"", ".", ".."}:
        raise ValueError("A dedicated FIFA report directory is required")
    workspace = target.with_name(f".{target.name}.fifa-export")
    workspace.mkdir(mode=0o700)
    try:
        documents = _contents(target, expected)
        if documents is None or documents.keys() != expected:
            raise ValueError("Incomplete FIFA report bundle")
        return documents
    finally:
        workspace.rmdir()
