"""Private, immutable, content-addressed transport for verified Phase 6 backups.

A local directory is the staging area, never a live database. Keep the receipt
out of band. No network writes, cleanup of old objects or changes to game data.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zlib

from tools import phase6_checkpoint as checkpoint

BLOCK = 64 * 1024
MAX_PACKED = BLOCK + 1024
MAX_RECIPE = 16 * 1024 * 1024
FORMAT = "squash.reference.blocks.v1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value):
        raise ValueError("Invalid object digest")
    return value


def private_path(path):
    if path.is_symlink():
        raise ValueError("Refuse linked storage")
    return checkpoint._outside_checkout(path)


def bounded_file(path, limit):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing or linked object")
    with path.open("rb") as stream:
        return bounded_read(stream, limit)


def bounded_read(stream, limit):
    data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Object exceeds size bound")
    return data


def _inflate(data):
    decoder = zlib.decompressobj()
    raw = decoder.decompress(data, BLOCK + 1)
    if not decoder.eof or decoder.unused_data or not 0 < len(raw) <= BLOCK:
        raise ValueError("Invalid or oversized compressed block")
    return raw


class LocalObjects:
    """Object names are digests of the exact transport bytes."""

    def __init__(self, path):
        self.path = private_path(path)
        if not self.path.is_dir():
            raise ValueError("Prepare a private staging directory")

    def get(self, key, limit):
        return bounded_file(self.path / checked_id(key), limit)

    def put(self, data):
        key = digest(data)
        dest = self.path / key
        added = 0
        if not os.path.lexists(dest):
            with tempfile.TemporaryDirectory(dir=self.path) as working:
                stage = Path(working) / "pending"
                stage.write_bytes(data)
                stage.chmod(0o600)
                checkpoint._sync(stage)
                try:
                    os.link(stage, dest)
                    added = len(data)
                except FileExistsError:
                    pass  # Another publisher won. Verify those bytes below.
        if self.get(key, len(data)) != data:
            raise ValueError("Different bytes for an immutable object")
        return key, added


def _pack_database(path, store, description):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected an isolated checkpoint file")
    sha = hashlib.sha256()
    chunks = []
    size = packed = written = 0
    with path.open("rb") as source:
        while raw := source.read(BLOCK):
            size += len(raw)
            if size > description["size"]:
                raise ValueError("Database grew during packing")
            sha.update(raw)
            data = zlib.compress(raw, 6)
            if len(data) > MAX_PACKED or _inflate(data) != raw:
                raise ValueError("Invalid compressed block")
            key, added = store.put(data)
            chunks.append(key)
            packed += len(data)
            written += added
    if {"size": size, "sha256": sha.hexdigest()} != description or not chunks:
        raise ValueError("Database changed during packing")
    return chunks, packed, written


def pack(archive, directory, trusted_manifest):
    archive = private_path(archive)
    record = checkpoint._read_manifest(archive, checked_id(trusted_manifest))
    store = LocalObjects(directory)
    if store.path.is_relative_to(archive):
        raise ValueError("Store must be separate from the archive")
    blocks, compressed, written = _pack_database(archive / checkpoint.DATABASE, store, record["database"])
    if digest(checkpoint._encode(record)) != trusted_manifest:
        raise ValueError("Unexpected manifest encoding")
    recipe = checkpoint._encode({"format": FORMAT, "manifest": record, "blocks": blocks})
    if len(recipe) > MAX_RECIPE:
        raise ValueError("Index exceeds size bound")
    checkpoint._sync_directory(store.path)
    key, added = store.put(recipe)
    checkpoint._sync_directory(store.path)
    return dict(recipe_sha256=key, manifest_sha256=trusted_manifest,
                database_bytes=record["database"]["size"], blocks=len(blocks),
                compressed_bytes=compressed, recipe_bytes=len(recipe),
                new_bytes=written + added, reused_bytes=compressed - written)


def _verified(store, key, limit):
    data = store.get(checked_id(key), limit)
    if len(data) > limit or digest(data) != key:
        raise ValueError("Transport bytes differ from trusted digest")
    return data


def _recipe(store, recipe_hash, manifest_hash):
    recipe = json.loads(_verified(store, recipe_hash, MAX_RECIPE))
    if recipe["format"] != FORMAT:
        raise ValueError("Unknown block format")
    manifest = checkpoint._encode(recipe["manifest"])
    if digest(manifest) != checked_id(manifest_hash):
        raise ValueError("Wrong checkpoint manifest")
    size = recipe["manifest"]["database"]["size"]
    blocks = recipe["blocks"]
    if type(size) is not int or size < 1:
        raise ValueError("Invalid database size")
    if not isinstance(blocks, list) or len(blocks) != (size + BLOCK - 1) // BLOCK:
        raise ValueError("Missing or extra blocks")
    return manifest, recipe["manifest"]["database"], blocks


def _assemble(dest, store, description, blocks):
    sha = hashlib.sha256()
    remaining = description["size"]
    with dest.open("xb") as stream:
        for key in blocks:
            raw = _inflate(_verified(store, key, MAX_PACKED))
            if len(raw) != min(BLOCK, remaining):
                raise ValueError("Wrong restored block length")
            sha.update(raw)
            stream.write(raw)
            remaining -= len(raw)
    if remaining or sha.hexdigest() != description["sha256"]:
        raise ValueError("Restored database differs from its manifest")


def restore(store, target, recipe_hash, manifest_hash, *, replay=False):
    target = private_path(target)
    checkpoint._absent([target, *checkpoint._sidecars(target)])
    manifest, description, blocks = _recipe(store, recipe_hash, manifest_hash)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        archive = Path(temp)
        (archive / checkpoint.MANIFEST).write_bytes(manifest)
        _assemble(archive / checkpoint.DATABASE, store, description, blocks)
        # Reuse the original engine, owner, HEAD, root, dependency and WAL checks.
        # The canonical CLI configures G2_INCR, L5 and K27 before importing
        # the runtime. Never mutate the caller's process-wide engine profile.
        args = [sys.executable, "-m", "tools.phase6_checkpoint", "restore",
                str(archive), str(target), "--manifest-sha256", manifest_hash]
        if replay:
            args.append("--replay")
        clean = {k: v for k, v in os.environ.items() if not k.startswith(
            ("SQUASH_DRIVE_", "SQUASH_REFERENCE_", "SQUASH_CATALOG_"))}
        result = subprocess.run(args, cwd=checkpoint.ROOT, env=clean,
                                capture_output=True, check=True, text=True)
        return json.loads(result.stdout.splitlines()[-1])
