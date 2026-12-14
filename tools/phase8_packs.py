"""Immutable packed transport for an already verified Phase 6 checkpoint.

Retain the v1 block codec and engine checks. A v2 index is self-contained.
All working paths must be on a private, local, non-synchronised filesystem.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import zlib

from tools import phase7_blocks as v1
from tools.phase7_reference import _unique

cp = v1.checkpoint
FORMAT = "squash.reference.packs.v2"
MAGIC = b"SQP2"
MIB = 1024 * 1024
MAX_PACK = 32 * MIB
MAX_INDEX = 32 * MIB
MAX_PLAIN = 64 * MIB
MAX_DB = 12 * 1024 * MIB
DEFAULT = 4 * MIB


def encoded(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def private(path):
    """Reject symlinks, Windows reparse points, traversal and the source checkout."""
    path = Path(path)
    if ".." in path.parts or not path.name or (os.name == "nt" and ":" in path.name):
        raise ValueError("Unsafe path")
    path = path.absolute()
    for part in (*reversed(path.parents), path):
        if os.path.lexists(part):
            info = part.lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
                raise ValueError("Linked storage")
    return v1.private_path(path)


def separate(left, right):
    if left.is_relative_to(right) or right.is_relative_to(left):
        raise ValueError("Separate the archive, staging area and playing copy")


def space(directory, required):
    if shutil.disk_usage(directory).free < required:
        raise OSError("Insufficient local working space")


def _number(value, lower, upper):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError("Invalid size or offset")
    return value


def _index_bytes(recipe, packs, locations):
    # First occurrence in the v1 recipe determines the row in the location table.
    table = sorted({locations[k][0] for k in recipe["blocks"]})
    numbers = {key: i for i, key in enumerate(table)}
    rows = [[numbers[p], off, n] for p, off, n in
            (locations[k] for k in dict.fromkeys(recipe["blocks"]))]
    plain = encoded(dict(format=FORMAT, recipe=recipe, packs=[[k, packs[k]] for k in table], rows=rows))
    _number(len(plain), 1, MAX_PLAIN)
    data = MAGIC + zlib.compress(plain, 1)
    _number(len(data), 1, MAX_INDEX)
    return data


def _decode(data):
    if not data.startswith(MAGIC) or len(data) > MAX_INDEX:
        raise ValueError("Unknown or oversized packed index")
    decoder = zlib.decompressobj()
    raw = decoder.decompress(data[len(MAGIC):], MAX_PLAIN + 1)
    if not decoder.eof or decoder.unused_data or len(raw) > MAX_PLAIN:
        raise ValueError("Invalid packed index stream")
    value = json.loads(raw, object_pairs_hook=_unique)
    if value.keys() != {"format", "recipe", "packs", "rows"} or value["format"] != FORMAT:
        raise ValueError("Wrong packed schema")
    return value


def _locations(keys, table, rows):
    unique = dict.fromkeys(keys)
    if not isinstance(table, list) or not 1 <= len(table) <= len(unique):
        raise ValueError("Invalid pack table")
    if not isinstance(rows, list) or len(rows) != len(unique):
        raise ValueError("Incomplete block locations")
    packs = {}
    for key, n in table:
        if v1.checked_id(key) in packs:
            raise ValueError("Duplicate pack")
        packs[key] = _number(n, 1, MAX_PACK)
    names = list(packs)
    intervals = {p: [] for p in names}
    locations = {}
    for key, (i, off, n) in zip(unique, rows, strict=True):
        p = names[_number(i, 0, len(names)-1)]
        _number(n, 1, v1.MAX_PACKED)
        _number(off, 0, packs[p]-n)
        intervals[p].append((off, off+n))
        locations[key] = (p, off, n)
    for slices in intervals.values():
        slices.sort()
        if not slices or any(a[1] > b[0] for a, b in zip(slices, slices[1:])):
            raise ValueError("Unreferenced pack or overlapping block")
    return packs, locations


class Index:
    def __init__(self, data, pin, manifest):
        if v1.digest(data) != v1.checked_id(pin):
            raise ValueError("Untrusted packed index")
        value = _decode(data)
        recipe = value["recipe"]
        self.manifest = recipe["manifest"]
        if v1.digest(cp._encode(self.manifest)) != v1.checked_id(manifest):
            raise ValueError("Wrong checkpoint manifest")
        self.size = _number(self.manifest["database"]["size"], 1, MAX_DB)
        v1.checked_id(self.manifest["database"]["sha256"])
        keys = recipe["blocks"]
        if recipe["format"] != v1.FORMAT or not isinstance(keys, list) or len(keys) != (
                self.size + v1.BLOCK - 1) // v1.BLOCK:
            raise ValueError("Invalid block count or version")
        for key in keys:
            v1.checked_id(key)
        self.packs, self.locations = _locations(keys, value["packs"], value["rows"])
        self.recipe = cp._encode(recipe)
        _number(len(self.recipe), 1, v1.MAX_RECIPE)
        self.recipe_pin = v1.digest(self.recipe)
        self.manifest_pin = manifest
        self.objects = {**self.packs, pin: len(data)}

    def require(self, identity):
        if self.manifest["format"] != cp.FORMAT or self.manifest["engine"] != cp._engine():
            raise ValueError("Incompatible engine")
        if encoded(identity) != encoded(self.manifest["scope"]):
            raise ValueError("Different checkpoint identity")


def load(store, pin, manifest):
    return Index(store.get(v1.checked_id(pin), MAX_INDEX), pin, manifest)


def _check_pack(store, key, size):
    if len(v1._verified(store, key, size)) != size:
        raise ValueError("Incorrect pack length")


class Reader:
    """Expose just the v1 recipe and the exact slices it needs from a local cache."""

    def __init__(self, store, index):
        self.store = store
        self.index = index

    def get(self, key, limit):
        if key == self.index.recipe_pin:
            return self.index.recipe
        p, off, n = self.index.locations[v1.checked_id(key)]
        path = private(self.store.path / p)
        if not path.is_file() or n > limit:
            raise ValueError("Missing or oversized block")
        with path.open("rb") as stream:
            stream.seek(off)
            data = stream.read(n)
        if len(data) != n or v1.digest(data) != key:
            raise ValueError("Different block bytes")
        return data


class Writer:
    def __init__(self, store, cap, previous):
        self.store = store
        self.cap = _number(cap, v1.MAX_PACKED, MAX_PACK)
        self.buffer = bytearray()
        self.pending = {}
        self.locations = {}
        self.packs = {}
        self.written = 0
        self.previous = previous
        self.reader = Reader(store, previous)
        self.checked = set()
        self.prior_bytes = 0

    def flush(self):
        if self.buffer:
            pack, added = self.store.put(bytes(self.buffer))
            self.written += added
            self.packs[pack] = len(self.buffer)
            for key, (off, size) in self.pending.items():
                self.locations[key] = (pack, off, size)
            self.pending.clear()
            self.buffer.clear()

    def put(self, data):
        key = v1.digest(data)
        if key in self.pending or key in self.locations:
            return key, 0
        if self.previous and key in self.previous.locations:
            p, off, n = self.previous.locations[key]
            if p not in self.checked:
                _check_pack(self.store, p, self.previous.packs[p])
                self.checked.add(p)
            if self.reader.get(key, n) != data:
                raise ValueError("Conflicting prior block")
            self.packs[p] = self.previous.packs[p]
            self.locations[key] = (p, off, n)
            self.prior_bytes += n
            return key, 0
        if len(self.buffer) + len(data) > self.cap:
            self.flush()
        self.pending[key] = len(self.buffer), len(data)
        self.buffer.extend(data)
        return key, len(data)


def pack(archive, directory, manifest, *, previous=None, cap=DEFAULT):
    archive = private(archive)
    store = v1.LocalObjects(private(directory))
    separate(archive, store.path)
    for name in (cp.MANIFEST, cp.DATABASE):
        path = private(archive / name)
        if not path.is_file():
            raise ValueError("Invalid checkpoint file")
    _number((archive / cp.MANIFEST).stat().st_size, 1, v1.MAX_RECIPE)
    record = cp._read_manifest(archive, v1.checked_id(manifest))
    if v1.digest(cp._encode(record)) != manifest:
        raise ValueError("Unexpected checkpoint encoding")
    raw = _number(record["database"]["size"], 1, MAX_DB)
    writer = Writer(store, cap, load(store, *previous) if previous else None)
    if writer.previous:
        for key in ("run", "branch"):
            if writer.previous.manifest["scope"][key] != record["scope"][key]:
                raise ValueError("Reuse requires the same career and timeline")
    keys, compressed, fresh = v1._pack_database(archive / cp.DATABASE, writer, record["database"])
    writer.flush()
    recipe = dict(format=v1.FORMAT, manifest=record, blocks=keys)
    data = _index_bytes(recipe, writer.packs, writer.locations)
    pin = v1.digest(data)
    index = Index(data, pin, manifest)
    cp._sync_directory(store.path)
    _, added = store.put(data)
    cp._sync_directory(store.path)
    return dict(index=pin, manifest=manifest, database_bytes=raw, index_bytes=len(data),
                packs=len(index.packs), blocks=len(keys), transport_bytes=sum(index.objects.values()),
                new_bytes=writer.written + added, reused_block_bytes=writer.prior_bytes,
                within_checkpoint_bytes=compressed - fresh - writer.prior_bytes)


def populate(index, cache, source=None, workers=2):
    """Resume at verified pack boundaries. Do not repair corrupt files in place."""
    def ensure(pair):
        key, size = pair
        if os.path.lexists(cache.path / key) or source is None:
            _check_pack(cache, key, size)
            return 0
        data = v1._verified(source, key, size)
        if len(data) != size:
            raise ValueError("Wrong downloaded size")
        return cache.put(data)[1]

    with ThreadPoolExecutor(max_workers=_number(workers, 1, 4)) as pool:
        added = sum(pool.map(ensure, index.packs.items()))
    cp._sync_directory(cache.path)
    return added


def restore(index, directory, target, identity, *, source=None, workers=2):
    """Stage only this reference. Always require unanchored replay for migrated L5."""
    target = private(target)
    cache = v1.LocalObjects(private(directory))
    separate(cache.path, target)
    cp._absent([target, *cp._sidecars(target)])
    index.require(identity)
    missing = sum(n for k, n in index.packs.items() if not os.path.lexists(cache.path / k))
    required = 3 * index.size + 16 * MIB
    common = target.parent.stat().st_dev == cache.path.stat().st_dev
    space(target.parent, required + (missing if common else 0))
    space(cache.path, missing)
    populate(index, cache, source, workers)
    return v1.restore(Reader(cache, index), target, index.recipe_pin, index.manifest_pin,
                      replay=not identity["native"])
