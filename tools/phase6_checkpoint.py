"""Create or restore a private reference SQLite archive. Use a fresh process."""

from __future__ import annotations

import argparse
from contextlib import closing
from dataclasses import asdict
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import shutil
import sqlite3
import ssl
import subprocess
from tempfile import TemporaryDirectory
import time
import tomllib

from tools.phase6_checkpoint_verify import Scope, audit_copy, check_boundary, inspect_copy


ROOT = Path(__file__).resolve().parents[1]
FORMAT = "squash.reference.sqlite.v1"
DATABASE = "career.sqlite"
MANIFEST = "manifest.json"


def _git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True, timeout=30).strip()


def _engine():
    from beta_engine.experiment_gen2 import internal
    from beta_engine.experiment_gen2.attest import validator_manifest
    from beta_engine.experiment_gen2.l5hash import STATE_KIND

    src = ROOT / "src/beta_engine"
    if not Path(internal.__file__).resolve().is_relative_to(src):
        raise ValueError("Use the checkout's own PYTHONPATH=src:.")
    if _git("status", "--porcelain", "--untracked-files=all", "--",
            "src/beta_engine", "pyproject.toml", "tools/phase6_checkpoint*.py"):
        raise ValueError("Use a clean checkout for the reference engine and archive tool")
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    return {
        "commit": _git("rev-parse", "HEAD"),
        "version": project["version"],
        "source_and_runtime_sha256": validator_manifest(),
        "python": platform.python_version(),
        "system": platform.system(),
        "machine": platform.machine(),
        "sqlite": sqlite3.sqlite_version,
        "openssl": ssl.OPENSSL_VERSION,
        "checkpoint_hash_state": STATE_KIND,
        "requires": project["dependencies"],
        "packages": {name: version(name) for name in (
            "fastapi", "pydantic", "pydantic-core", "SQLAlchemy", "uvicorn",
        )},
    }


def _sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _outside_checkout(path):
    if path.resolve().is_relative_to(ROOT):
        raise ValueError("Use a private location outside the repository")
    return path.parent.resolve(strict=True) / path.name


def _sidecars(path):
    return [Path(str(path) + suffix) for suffix in ("-wal", "-shm", "-journal")]


def _absent(paths):
    for path in paths:
        if os.path.lexists(path):
            raise FileExistsError(path)


def _sync(path):
    with path.open("r+b") as file:
        os.fsync(file.fileno())


def _sync_directory(path):
    if os.name == "posix":
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _backup(source, target, scope):
    source = source.resolve(strict=True)
    identity = source.stat()
    deadline = time.monotonic() + 300

    def progress(_status, _remaining, _total):
        if time.monotonic() > deadline:
            raise TimeoutError("Timed out copying the pinned SQLite snapshot")

    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as reader:
        reader.execute("PRAGMA trusted_schema=OFF")
        reader.execute("BEGIN")
        check_boundary(reader, scope)  # pin the source snapshot before backup
        with closing(sqlite3.connect(target)) as writer:
            reader.backup(writer, pages=512, progress=progress)
        reader.rollback()
        check_boundary(reader, scope)
        if not os.path.samestat(identity, source.stat()):
            raise ValueError("Source database was replaced during backup")
    _absent(_sidecars(target))
    target.chmod(0o600)
    _sync(target)


def _description(path):
    return {"size": path.stat().st_size, "sha256": _sha(path)}


def _copy_verified(source, target, description):
    if source.is_symlink() or not source.is_file():
        raise ValueError("Expected a regular SQLite archive file")
    _absent(_sidecars(source))
    with source.open("rb") as src, target.open("xb") as dst:
        shutil.copyfileobj(src, dst, length=1024 * 1024)
    target.chmod(0o600)
    if _description(target) != description:
        raise ValueError("SQLite archive digest or size mismatch")


def _encode(data):
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def create(source, archive, scope):
    archive = _outside_checkout(archive)
    _absent([archive])
    engine = _engine()
    with TemporaryDirectory(dir=archive.parent) as temp:
        stage = Path(temp)
        db = stage / DATABASE
        _backup(source, db, scope)
        description = _description(db)
        # Reopen an independent restored copy. SQLite may create sidecars or
        # initialize its runtime here. The original backup remains unopened.
        probe = stage / "probe.sqlite"
        _copy_verified(db, probe, description)
        evidence = inspect_copy(probe, scope)
        manifest = stage / MANIFEST
        manifest.write_bytes(_encode({
            "format": FORMAT,
            "engine": engine,
            "scope": asdict(scope),
            "database": description,
            "verification": evidence,
            "restore": "python -m tools.phase6_checkpoint restore DIR NEW_DB --manifest-sha256 TRUSTED_SHA256",
        }))
        manifest.chmod(0o600)
        _sync(manifest)
        digest = _sha(manifest)
        # Reserve a fresh directory, then publish the manifest last. An
        # interrupted capture has no valid receipt and can never be restored.
        archive.mkdir(mode=0o700)
        os.link(db, archive / DATABASE)
        _sync_directory(archive)
        os.link(manifest, archive / MANIFEST)
        _sync_directory(archive)
        _sync_directory(archive.parent)
    return {"manifest_sha256": digest, "saved_head": scope.saved_head, "root": scope.root}


def _read_manifest(archive, digest):
    if archive.is_symlink() or {p.name for p in archive.iterdir()} != {DATABASE, MANIFEST}:
        raise ValueError("Incomplete archive or unexpected files")
    path = archive / MANIFEST
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular manifest file")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Manifest does not match the independent receipt")
    record = json.loads(data)
    if record["format"] != FORMAT or record["engine"] != _engine():
        raise ValueError("Wrong archive format, engine revision or dependencies")
    return record


def restore(archive, target, digest, *, replay=False):
    target = _outside_checkout(target)
    _absent([target, *_sidecars(target)])
    record = _read_manifest(archive, digest)
    scope = Scope(**record["scope"])
    if replay and scope.native:
        raise ValueError("Unanchored L5 replay requires a migrated career")
    if target.parent == archive.resolve():
        raise ValueError("Restore outside the archive")
    with TemporaryDirectory(dir=target.parent) as temp:
        db = Path(temp) / DATABASE
        probe = Path(temp) / "probe.sqlite"
        _copy_verified(archive / DATABASE, db, record["database"])
        _copy_verified(db, probe, record["database"])
        evidence = inspect_copy(probe, scope)
        if _encode(evidence) != _encode(record["verification"]):
            raise ValueError("Restored data differs from the verified manifest")
        audit = audit_copy(probe, scope, evidence["saved"]) if replay else None
        _sync(db)
        _absent([target, *_sidecars(target)])
        os.link(db, target)
        _sync_directory(target.parent)
    return {"manifest_sha256": digest, "saved_head": scope.saved_head, "root": scope.root, "replay": audit}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    capture = commands.add_parser("create")
    capture.add_argument("database", type=Path)
    capture.add_argument("archive", type=Path)
    capture.add_argument("--run", required=True)
    capture.add_argument("--branch", required=True)
    capture.add_argument("--saved-head", required=True)
    capture.add_argument("--root", required=True, help="L5 head root or native Saved payload_json SHA-256")
    capture.add_argument("--native", action="store_true", help="Native pre-migration reference")
    recover = commands.add_parser("restore")
    recover.add_argument("archive", type=Path)
    recover.add_argument("database", type=Path)
    recover.add_argument("--manifest-sha256", required=True)
    recover.add_argument("--replay", action="store_true", help="Require a complete unanchored L5 replay")
    args = parser.parse_args()
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    os.environ["SQUASH_GEN2_CPP_CANONICAL"] = "off"
    # Its proof mode needs the compiled writer that this reference tool switches off.
    os.environ.pop("SQUASH_GEN2_TERMINAL_DIGEST_REUSE", None)
    configure_internal_runtime()
    if args.action == "create":
        scope = Scope(args.run, args.branch, args.saved_head, args.root, args.native)
        result = create(args.database, args.archive, scope)
    else:
        result = restore(args.archive, args.database, args.manifest_sha256, replay=args.replay)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
