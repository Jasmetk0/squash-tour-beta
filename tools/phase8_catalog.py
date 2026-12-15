"""Single-writer private publisher and read-only recovery, independent of file names.

Use a separate trusted, durable state directory shared by all publishers, plus a
private disposable workspace. Never set up the empty namespace over an existing
project. No automatic discovery, cloud authorization, retention or cleanup.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import tempfile

from tools import phase8_budget as budget
from tools import phase8_packs as packs
from tools.phase8_inventory import Snapshot
from tools.phase7_reference import _identifier, _unique, MAX_CATALOG

v1 = packs.v1
FORMAT = "squash.private.reference-catalog.v2"
HEAD = "trusted-head.json"


def _key(value):
    if (not isinstance(value, str) or not 1 <= len(value) <= 256
            or any(not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", s) for s in value.split("/"))):
        raise ValueError("Invalid reference key")
    return value


def _entry(entry):
    if set(entry) != {"status", "manifest", "index", "scope", "engine", "needs"}:
        raise ValueError("Invalid reference")
    v1.checked_id(entry["manifest"])
    v1.checked_id(entry["index"])
    scope = entry["scope"]
    if (entry["status"] != "verified" or not re.fullmatch("[0-9a-f]{40}", entry["engine"])
            or set(scope) != {"run", "branch", "saved_head", "root", "native"}
            or type(scope["native"]) is not bool
            or any(not isinstance(scope[k], str) or not scope[k] for k in scope if k != "native")):
        raise ValueError("Incomplete checkpoint identity")
    needs = entry["needs"]
    if (not isinstance(needs, list) or not needs or entry["index"] not in needs
            or len(needs) != len(set(needs))):
        raise ValueError("Incomplete dependencies")
    return {v1.checked_id(k) for k in needs}


def _validate(catalog, folder):
    if (catalog.keys() != {"schema", "folder", "objects", "entries"}
            or catalog["schema"] != FORMAT or catalog["folder"] != _identifier(folder)):
        raise ValueError("Unexpected catalog namespace")
    objects, entries = catalog["objects"], catalog["entries"]
    if not isinstance(entries, dict) or not entries or not isinstance(objects, dict):
        raise ValueError("Empty catalog")
    needed = set()
    for name, entry in entries.items():
        _key(name)
        needed.update(_entry(entry))
    if needed != objects.keys() or len(set(objects.values())) != len(objects):
        raise ValueError("Incomplete or ambiguous object map")
    for item in objects.values():
        _identifier(item)
    return catalog


def catalog_at(remote, pin):
    """The ID and digest must come from the trusted launcher, never from Drive."""
    file_id, expected = _identifier(pin["id"]), v1.checked_id(pin["sha256"])
    data = remote.get(file_id, MAX_CATALOG)
    if len(data) > MAX_CATALOG or v1.digest(data) != expected:
        raise ValueError("Wrong pinned catalog")
    return _validate(json.loads(data, object_pairs_hook=_unique), remote.folder_id)


class _Source:
    def __init__(self, remote, objects):
        self.remote, self.objects = remote, objects

    def get(self, key, limit):
        return self.remote.get(self.objects[v1.checked_id(key)], limit)


def _recover(remote, catalog, name, cache, target):
    entry = catalog["entries"][_key(name)]
    if entry["engine"] != packs.cp._git("rev-parse", "HEAD"):
        raise ValueError("Use the pinned engine checkout")
    source = _Source(remote, catalog["objects"])
    index = packs.load(source, entry["index"], entry["manifest"])
    if index.objects.keys() != set(entry["needs"]):
        raise ValueError("Index and catalog disagree")
    return packs.restore(index, cache, target, entry["scope"], source=source)


def recover(remote, pin, name, cache, target):
    """Read only one index and its referenced packs. An empty cache forces a cold read."""
    return _recover(remote, catalog_at(remote, pin), name, cache, target)


def _write(path, value, *, replace=False):
    """Crash leaves at most a private temporary file, never a partial pointer."""
    packs.private(path)
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        stage = Path(temp) / "new"
        stage.write_bytes(packs.encoded(value))
        stage.chmod(0o600)
        packs.cp._sync(stage)
        if replace:
            os.replace(stage, path)
        else:
            os.link(stage, path)
        packs.cp._sync_directory(path.parent)


def _read(path):
    return json.loads(v1.bounded_file(packs.private(path), MAX_CATALOG), object_pairs_hook=_unique)


def initialize(state, folder):
    """Explicit, one-time bootstrap. The entire directory must be new."""
    state = packs.private(state)
    state.mkdir(mode=0o700)
    _write(state / HEAD, {"folder": _identifier(folder), "pin": None})
    packs.cp._sync_directory(state.parent)


def trusted(state, folder):
    config = _read(packs.private(state) / HEAD)
    if config.keys() != {"folder", "pin"} or config["folder"] != _identifier(folder):
        raise ValueError("Different trusted namespace")
    return config["pin"]


@contextmanager
def _exclusive(state):
    # A process crash leaves a lock. Investigate it before manual recovery.
    lock = state / "writing"
    lock.mkdir(mode=0o700)
    try:
        yield
    finally:
        lock.rmdir()


def _base(remote, expected):
    if expected is not None:
        return catalog_at(remote, expected)
    return dict(schema=FORMAT, folder=_identifier(remote.folder_id), objects={}, entries={})


def _add(catalog, name, receipt, index):
    entries = catalog["entries"]
    if _key(name) in entries:
        raise FileExistsError("Reference already published")
    entries[name] = dict(status="verified", index=receipt["index"], manifest=receipt["manifest"],
                         scope=index.manifest["scope"], engine=index.manifest["engine"]["commit"],
                         needs=sorted(index.objects))


def _plan(inventory, candidates, index, reused):
    if getattr(inventory.source, "local_only", False):
        # The local copy uses local free space, never the global project quota.
        totals, _, files = budget._count(inventory["files"])
        delta, reused_bytes = budget._changes(candidates, reused, files)
        if delta > budget._amount(inventory["account_free_bytes"]):
            raise OSError("Insufficient local vault space")
        return dict(projected_bytes=sum(totals.values()) + delta, delta_bytes=delta,
                    reused_bytes=reused_bytes)
    report = budget.plan(inventory, candidates, logical_bytes=index.size,
                         local_bytes=sum(index.objects.values()), reuse_ids=reused)
    if not report["allowed"]:
        raise PermissionError("Blocked by project accounting")
    return report


def _preflight(evidence, index, catalog, new):
    # Reserve worst-case space in the calculation only, before requesting IDs.
    # No cloud object is created and there is no permission to transfer yet.
    width = 32 if getattr(evidence.source, "local_only", False) else 256
    placeholders = {k: "X"*width for k in new}
    upper = packs.encoded({**catalog, "objects": {**catalog["objects"], **placeholders}})
    packs._number(len(upper), 1, MAX_CATALOG)
    candidates = {**index.objects, v1.digest(upper): len(upper)}
    reuse = {k: catalog["objects"][k] for k in index.objects if k not in new}
    report = _plan(evidence, candidates, index, reuse)
    report.update(catalog_bytes=len(upper), upper_bound=width != 32,
                  new_objects=len(new)+1, dry_run=True)
    return report


def _reconcile(expected, catalog, evidence):
    # A complete-looking inventory is not enough if any previously published
    # dependency has disappeared, changed, or moved to trash.
    rows = {r["id"]: r for r in evidence.get("files", [])}
    if expected:
        for digest, item in [*catalog["objects"].items(), (expected["sha256"], expected["id"])]:
            row = rows.get(item)
            if (item not in evidence.direct_ids or row is None or row.get("sha256") != digest or row.get("kind") == "trash"
                    or not row.get("size")):
                raise ValueError("Earlier generation missing or changed")
    return rows


def _baseline(sample):
    # All fields are scalar values after validation by budget.plan.
    return {r["id"]: r.copy() for r in sample["files"]}, sample.direct_ids


def _check_transfer(before, after, added, candidates):
    """Only our new immutable objects may appear between observations."""
    old, direct = before
    rows = {r["id"]: r for r in after["files"]}
    extra = set(added.values())
    if (extra & old.keys() or rows.keys() != old.keys() | extra
            or after.direct_ids != direct | extra
            or any(rows[item] != row for item, row in old.items())):
        raise ValueError("Project changed during publication")
    for key, item in added.items():
        row = rows[item]
        if (row["kind"] == "trash" or row["size"] != candidates[key]
                or row.get("sha256") != key or row["previous_bytes"]):
            raise ValueError("Unexpected staged object")


def _refresh(remote, inventory, before, added, candidates, remaining, index):
    after = Snapshot.observe(remote, inventory)
    cost = _plan(after, remaining, index, {})
    _check_transfer(before, after, added, candidates)
    return after, cost


def _dense(index, new):
    # Older packs can contain unrelated slices. Never send such bytes to a
    # destination where that pack is not already in the trusted namespace.
    covered = dict.fromkeys(index.packs, 0)
    for p, _, n in index.locations.values():
        covered[p] += n
    for p in index.packs.keys() & new:
        if covered[p] != index.packs[p]:
            raise ValueError("Repack locally without unrelated slices")


def _reservations(state, remote, expected, name, index, new, receipt, evidence, catalog):
    # The journal is out of band. On retry reuse the same IDs, even if a PUT timed out.
    request = dict(parent=expected, name=name, index=receipt["index"], manifest=receipt["manifest"])
    path = state / ("reserved-" + v1.digest(packs.encoded(request)))
    if not os.path.lexists(path):
        _preflight(evidence, index, catalog, new)
        record = dict(ids={k: remote.reserve() for k in sorted(new)}, catalog=remote.reserve())
        packs._number(len(packs.encoded(record)), 1, MAX_CATALOG)
        _write(path, record)
    record = _read(path)
    if (set(record["ids"]) != new or record["catalog"] in record["ids"].values()
            or record["catalog"] in catalog["objects"].values()):
        raise ValueError("Different reservation")
    return record["ids"], _identifier(record["catalog"])


def _pending(remote, rows, ids, candidates, direct):
    """Credit only reserved IDs found in the refreshed inventory and re-read."""
    pending = set()
    for key, item in ids.items():
        if item not in rows:
            pending.add(key)
            continue
        row = rows[item]
        size = candidates[key]
        if (item not in direct or row.get("kind") == "trash" or row.get("size") != size
                or row.get("sha256") != key or row["previous_bytes"]
                or v1.digest(remote.get(item, size)) != key):
            raise ValueError("Conflicting staged bytes")
    return pending


def _send(remote, local, index, catalog, new):
    for key, n in index.objects.items():
        data = v1._verified(local, key, n)
        item = catalog["objects"][key]
        if key in new and remote.put(data, file_id=item) != item:
            raise ValueError("Different uploaded ID")
        # On reuse the remote payload is checked by the cold restore below.


def _verify_source(local, index, temp):
    packs.restore(index, local.path, temp / "checked.sqlite", index.manifest["scope"])


def _promote(state, remote, expected, pin):
    if trusted(state, remote.folder_id) != expected:
        raise ValueError("Concurrent publication")
    record = {"folder": remote.folder_id, "pin": pin}
    # Recovery of a previous generation never depends on the mutable head.
    path = state / ("generation-" + pin["sha256"])
    if not os.path.lexists(path):
        _write(path, record)
    if _read(path) != record:
        raise ValueError("Inconsistent trust store")
    _write(state / HEAD, record, replace=True)


def publish(remote, state, expected, name, directory, receipt, inventory, workspace, *, dry_run=False):
    """One explicit, serialized publication. Requires an external inventory callback.

    All project writers must share this lock and the accounting authority. The
    inventory is sampled inside the lock. Resolve unknown transfers in the
    inventory before retry. The journal binds completed objects to exact IDs.
    """
    state, workspace = packs.private(state), packs.private(workspace)
    local = v1.LocalObjects(packs.private(directory))
    for a, b in ((state, workspace), (state, local.path), (workspace, local.path)):
        packs.separate(a, b)
    with _exclusive(state):
        if trusted(state, remote.folder_id) != expected:
            raise ValueError("Stale catalog")
        catalog = _base(remote, expected)
        index = packs.load(local, receipt["index"], receipt["manifest"])
        _add(catalog, name, receipt, index)
        new = index.objects.keys() - catalog["objects"].keys()
        reused = {k: catalog["objects"][k] for k in index.objects if k not in new}
        _dense(index, new)
        packs.space(workspace, 3 * index.size + 16 * packs.MIB + sum(index.packs.values()))
        with tempfile.TemporaryDirectory(dir=workspace) as temp:
            _verify_source(local, index, Path(temp))
        evidence = Snapshot.observe(remote, inventory)
        _plan(evidence, {}, index, {})
        rows = _reconcile(expected, catalog, evidence)
        if dry_run:
            return None, _preflight(evidence, index, catalog, new)
        # Freeze the previous rows before any remote I/O. Callbacks can share mutable records.
        cloud = not getattr(remote, "local_only", False)
        if cloud:
            before = _baseline(evidence)
        ids, file_id = _reservations(state, remote, expected, name, index, new, receipt, evidence, catalog)
        catalog["objects"].update(ids)
        _validate(catalog, remote.folder_id)
        if file_id in catalog["objects"].values():
            raise ValueError("Conflicting catalog ID")
        data = packs.encoded(catalog)
        pin = {"id": file_id, "sha256": v1.digest(data)}
        candidates = {**index.objects, pin["sha256"]: len(data)}
        journal = {**ids, pin["sha256"]: file_id}
        pending = _pending(remote, rows, journal, candidates, evidence.direct_ids)
        completed = journal.keys() - pending
        to_charge = {k: v for k,v in candidates.items() if k not in completed}
        report = _plan(evidence, to_charge, index, reused)
        report["resumed_bytes"] = sum(candidates[k] for k in completed)
        _send(remote, local, index, catalog, pending)
        with tempfile.TemporaryDirectory(dir=workspace) as temp:
            cache = Path(temp) / "empty"
            cache.mkdir(mode=0o700)
            _recover(remote, catalog, name, cache, Path(temp) / "independent.sqlite")
        upload_catalog = pin["sha256"] in pending
        if cloud:
            staged = {k: item for k, item in ids.items() if k in pending}
            remaining = {pin["sha256"]: len(data)} if upload_catalog else {}
            checked, _ = _refresh(remote, inventory, before, staged, candidates, remaining, index)
            before = _baseline(checked)
        if upload_catalog and remote.put(data, file_id=file_id) != file_id:
            raise ValueError("Different catalog ID")
        if catalog_at(remote, pin) != catalog:
            raise ValueError("Unverified catalog")
        if cloud:
            added = {pin["sha256"]: file_id} if upload_catalog else {}
            _, verified = _refresh(remote, inventory, before, added, candidates, {}, index)
            report["verified_physical_bytes"] = verified["physical_bytes"]
            report["verified_peak_bytes"] = verified["peak_bytes"]
        _promote(state, remote, expected, pin)
        return pin, report
