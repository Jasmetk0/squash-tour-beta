"""Synthetic-only transport failures plus the real SQLite HTTP Save/restart path."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import random
import sqlite3
import threading
import time
from types import SimpleNamespace
import zlib

import pytest

from tools import phase8_catalog as catalog
from tools import phase8_packs as packs

pytestmark = pytest.mark.smoke
v1 = packs.v1
cp = packs.cp
HASH = "0"*64
ENGINE = "a"*40
SCOPE = dict(run="run", branch="branch", saved_head="head", root="root", native=False)


class Memory:
    """Immutable file IDs with a resumable conflict after an ambiguous upload."""
    folder_id = "fixture"

    def __init__(self):
        self.items = {}
        self.reads = []
        self.puts = []
        self.counter = 0

    def reserve(self):
        self.counter += 1
        return f"file{self.counter}"

    def put(self, data, *, file_id):
        assert self.items.setdefault(file_id, data) == data
        self.puts.append(file_id)
        return file_id

    def get(self, item, limit):
        self.reads.append(item)
        assert len(self.items[item]) <= limit
        return self.items[item]

    def inventory(self):
        files = [dict(id=key, size=len(value), previous_bytes=0, charged_bytes=len(value),
                      sha256=v1.digest(value), kind="pack") for key,value in self.items.items()]
        report = dict(coverage=dict.fromkeys(catalog.budget.SCOPES, True), files=files,
                    reserved_bytes=0, staging_bytes=0, account_free_bytes=catalog.budget.LIMIT)
        return catalog.Snapshot(self, self.items, report)


def _paths(tmp_path):
    state, objects, work, cache = [tmp_path / d for d in ("authority", "stage", "work", "cache")]
    catalog.initialize(state, Memory.folder_id)
    for path in (objects, work, cache):
        path.mkdir(mode=0o700)
    return state, objects, work, cache


@pytest.fixture
def sample(tmp_path, monkeypatch):
    state, store, work, cache = _paths(tmp_path)
    archive = tmp_path / "source"
    archive.mkdir()
    raw = random.Random(12).randbytes(3 * v1.BLOCK + 10)
    db = archive / cp.DATABASE
    db.write_bytes(raw)
    engine = {"commit": ENGINE}
    monkeypatch.setattr(cp, "_engine", lambda: engine)
    monkeypatch.setattr(cp, "_git", lambda *_: ENGINE)
    meta = cp._encode(dict(format=cp.FORMAT, scope=SCOPE, engine=engine, database=cp._description(db)))
    (archive / cp.MANIFEST).write_bytes(meta)
    receipt = packs.pack(archive, store, v1.digest(meta), cap=v1.MAX_PACKED)
    objects = v1.LocalObjects(store)
    index = packs.load(objects, receipt["index"], receipt["manifest"])
    return SimpleNamespace(index=index, receipt=receipt, store=store, local=objects, archive=archive,
                           work=work, state=state, cache=cache, target=tmp_path/"play.db", remote=Memory())


def _publish(s, *, name="example", parent=None, inventory=None):
    return catalog.publish(s.remote, s.state, parent, name, s.store, s.receipt,
                           inventory or s.remote.inventory, s.work)


def _simulate(monkeypatch):
    def assemble(reader, target, recipe, manifest, *, replay):
        assert replay
        _, description, blocks = v1._recipe(reader, recipe, manifest)
        v1._assemble(target, reader, description, blocks)
        return {"simulated": True}
    monkeypatch.setattr(v1, "restore", assemble)


@pytest.mark.parametrize("kind", ["missing", "corrupt", "index", "manifest", "short", "engine",
                                  "run", "branch", "saved_head", "root", "disk", "link", "ancestor"])
def test_damage_has_no_playing_copy(sample, monkeypatch, kind):
    s = sample
    scope = dict(SCOPE)
    file = s.store / next(iter(s.index.packs))
    pin = s.receipt["index"]
    if kind == "missing":
        file.unlink()
    if kind == "corrupt":
        file.write_bytes(b"X" + file.read_bytes()[1:])
    if kind == "short":
        file.write_bytes(file.read_bytes()[:-1])
    if kind == "index":
        (s.store / pin).write_bytes(b"fake")
    if kind == "manifest":
        (s.archive / cp.MANIFEST).write_bytes(b"{}")
    if kind == "engine":
        monkeypatch.setattr(cp, "_engine", lambda: {"commit":"b"*40})
    if kind in scope:
        scope[kind] = "foreign"
    if kind == "disk":
        monkeypatch.setattr(packs.shutil, "disk_usage", lambda _: SimpleNamespace(free=0))
    if kind == "link":
        file.unlink()
        file.symlink_to(s.archive / cp.DATABASE)
    if kind == "ancestor":
        s.target.parent.joinpath("alias").symlink_to(s.work, target_is_directory=True)
        s.target = s.target.parent/"alias"/"blocked"
    with pytest.raises((ValueError, OSError)):
        if kind == "manifest":
            packs.pack(s.archive, s.store, s.receipt["manifest"])
        else:
            index = packs.load(s.local, pin, s.receipt["manifest"])
            packs.restore(index, s.store, s.target, scope)
    assert not s.target.exists()


@pytest.mark.parametrize("kind", ["overrun","negative","boolean","missing","size","duplicate",
                                  "foreign","trailing","bomb","overlap","digest","traversal"])
def test_forged_even_if_repinned(sample, monkeypatch, kind):
    s = sample
    data = (s.store / s.receipt["index"]).read_bytes()
    obj = packs._decode(data)
    row = obj["rows"][0]
    if kind == "overrun":
        row[1] = packs.MAX_PACK
    if kind == "negative":
        row[1] = -1
    if kind == "boolean":
        row[0] = False
    if kind == "missing":
        obj["rows"].pop()
    if kind == "size":
        obj["packs"][0][1] = 0
    if kind == "duplicate":
        obj["packs"][1] = obj["packs"][0]
    if kind == "foreign":
        obj["recipe"]["manifest"]["scope"]["run"] = "another"
    if kind == "overlap":
        obj["rows"][1] = row
    if kind == "digest":
        obj["recipe"]["blocks"][0] = "../untrusted"
    if kind == "traversal":
        obj["packs"][0][0] = "../outside"
    forged = packs.MAGIC + zlib.compress(packs.encoded(obj))
    if kind == "trailing":
        forged += b"extra"
    if kind == "bomb":
        monkeypatch.setattr(packs, "MAX_PLAIN", 4096)
        forged = packs.MAGIC + zlib.compress(b"x"*65536)
    with pytest.raises(ValueError):
        packs.Index(forged, v1.digest(forged), s.receipt["manifest"])


def test_swapped_slices_and_oversized_block(sample):
    s = sample
    obj = packs._decode((s.store / s.receipt["index"]).read_bytes())
    obj["rows"][0], obj["rows"][1] = obj["rows"][1], obj["rows"][0]
    data = packs.MAGIC + zlib.compress(packs.encoded(obj))
    altered = packs.Index(data, v1.digest(data), s.receipt["manifest"])
    with pytest.raises(ValueError, match="block bytes"):
        packs.restore(altered, s.store, s.target, SCOPE)
    with pytest.raises(ValueError):
        v1._inflate(zlib.compress(b"x" * (v1.BLOCK * 10)))
    assert not s.target.exists()


def test_resumable_cache_and_missing_pack(sample,monkeypatch):
    s = sample
    cache = v1.LocalObjects(s.cache)
    source = v1.LocalObjects(s.store)
    fetch = source.get
    calls = []

    def interrupted(key, limit):
        calls.append(key)
        if len(calls) == 2:
            raise TimeoutError
        return fetch(key, limit)
    monkeypatch.setattr(source, "get", interrupted)
    with pytest.raises(TimeoutError):
        packs.populate(s.index, cache, source, workers=1)
    first = calls[0]
    assert (s.cache / first).is_file()
    packs.populate(s.index, cache, source)
    assert calls.count(first) == 1
    assert packs.populate(s.index, cache, source) == 0
    assert set(s.index.packs) == {p.name for p in s.cache.iterdir()}
    with pytest.raises(ValueError):
        packs.populate(s.index, cache, source, workers=5)


@pytest.mark.parametrize("fault", ["denied","upload","readback","promote"])
def test_recover_ambiguous_transfer_without_replacing_prior(sample,monkeypatch,fault):
    _simulate(monkeypatch)
    s = sample
    old, _ = _publish(s)
    saved = dict(s.remote.items)
    # A new checkpoint with different bytes. The old objects must survive.
    _stage_next(s)
    put = s.remote.put

    def fail_put(data, *, file_id):
        if fault == "denied":
            raise PermissionError
        put(data, file_id=file_id)
        raise TimeoutError

    with monkeypatch.context() as patch:
        if fault in ("denied", "upload"):
            patch.setattr(s.remote, "put", fail_put)
        elif fault == "readback":
            get = s.remote.get
            patch.setattr(s.remote, "get", lambda k,n: get(k,n) if k in saved else b"wrong")
        else:
            patch.setattr(catalog, "_promote", lambda *args: (_ for _ in ()).throw(OSError()))
        with pytest.raises((OSError,ValueError)):
            _publish(s,name="next",parent=old)
    assert catalog.trusted(s.state, s.remote.folder_id) == old
    assert all(s.remote.items[k] == data for k,data in saved.items())
    catalog.recover(s.remote, old, "example", s.cache, s.target)
    assert cp._description(s.target) == s.index.manifest["database"]
    counter = s.remote.counter
    latest, _ = _publish(s,name="next",parent=old)
    assert latest != old and s.remote.counter == counter
    assert len(s.remote.puts) == len(set(s.remote.puts))
    assert len(s.remote.items) == counter
    assert catalog.trusted(s.state,s.remote.folder_id) == latest


def test_unknown_inventory_or_over_budget_sends_nothing(sample, monkeypatch):
    _simulate(monkeypatch)
    s = sample

    def over_budget():
        full = s.remote.inventory()
        full["reserved_bytes"] = catalog.budget.LIMIT
        return full

    for callback in (dict, over_budget, Memory().inventory):
        with pytest.raises(PermissionError):
            _publish(s, inventory=callback)
    assert not s.remote.counter and not s.remote.items


def test_exclusive_publication_and_duplicate_names(sample,monkeypatch):
    _simulate(monkeypatch)
    s = sample
    busy = threading.Event()
    release = threading.Event()

    def hold():
        busy.set()
        assert release.wait(10)
        return s.remote.inventory()
    with ThreadPoolExecutor(max_workers=2) as pool:
        future = pool.submit(_publish, s, inventory=hold)
        assert busy.wait(10)
        try:
            with pytest.raises(FileExistsError):
                _publish(s,name="other")
        finally:
            release.set()
        pin, _ = future.result()
    with pytest.raises(ValueError, match="Stale"):
        _publish(s,name="wrong")
    with pytest.raises(FileExistsError):
        _publish(s,parent=pin)
    with pytest.raises(ValueError, match="Duplicate"):
        raw = b'{"entries":{"one":0,"one":1}}'
        s.remote.items["bad"] = raw
        catalog.catalog_at(s.remote, {"id":"bad","sha256":v1.digest(raw)})
    raw = catalog.catalog_at(s.remote,pin)
    raw["objects"].popitem()
    with pytest.raises(ValueError, match="Incomplete"):
        catalog._validate(raw,s.remote.folder_id)


def test_real_save_restart_from_independent_local_transport(tmp_path):
    from tests.experiment_gen2 import test_phase6_checkpoint as live

    state, store, work, cache = _paths(tmp_path)
    remote = Memory()
    source = live._native(tmp_path)
    with closing(sqlite3.connect(source)) as db:
        head, root = live._pointer(db)
    before, after = tmp_path/"first", tmp_path/"second"
    first = live.cli("create",source,before,*live.OWNER,"--saved-head",head,"--root",root)
    last = live._capture_live(source,after)
    old = packs.pack(before, store, first["manifest_sha256"])
    pin1, cost1 = catalog.publish(remote,state,None,"fixture/start",store,old,remote.inventory,work)
    assert cost1["delta_bytes"] == sum(map(len,remote.items.values()))
    prior = old["index"], old["manifest"]
    new = packs.pack(after, store, last["manifest_sha256"], previous=prior)
    assert new["reused_block_bytes"] > 0
    assert packs.pack(after, store, last["manifest_sha256"], previous=prior)["new_bytes"] == 0
    pin2, cost2 = catalog.publish(remote,state,pin1,"fixture/slot",store,new,remote.inventory,work)
    total = sum(map(len,remote.items.values()))
    assert cost2["delta_bytes"] == total - cost1["delta_bytes"]
    copy = tmp_path/"independent.db"
    remote.reads.clear()
    started = time.monotonic()
    report = catalog.recover(remote, catalog.trusted(state,remote.folder_id), "fixture/slot", cache, copy)
    duration = time.monotonic()-started
    assert report["replay"]["anchor"] == "not-used" and report["replay"]["steps"] == 1
    assert cp._sha(copy) == cp._sha(after / cp.DATABASE)
    assert len(remote.reads) == new["packs"] + 2 and pin1["id"] not in remote.reads
    live._continue(copy,last)
    original = tmp_path/"old.db"
    assert catalog.recover(remote,pin1,"fixture/start",cache,original)["saved_head"] == first["saved_head"]
    assert cp._sha(original) == cp._sha(before / cp.DATABASE)
    print("P8LIVE", json.dumps(dict(bytes=total, files=len(remote.items), second=cost2["delta_bytes"],
        cold_reads=new["packs"]+2, cold_seconds=round(duration,5), cold_restart=True,
        slot_saved=True, replay_steps=1, database_equal=True, network=False)))


def test_publication_requires_inventory_of_all_older_objects(sample,monkeypatch):
    s = sample
    _simulate(monkeypatch)
    pin, _ = _publish(s)
    count = s.remote.counter
    for omit in (pin["id"], next(iter(s.remote.items))):
        def incomplete(item=omit):
            inv = s.remote.inventory()
            inv["files"] = [row for row in inv["files"] if row["id"] != item]
            return inv

        with pytest.raises(ValueError,match="Earlier generation"):
            _publish(s,name="other",parent=pin,inventory=incomplete)
        assert s.remote.counter == count
        assert catalog.trusted(s.state,s.remote.folder_id) == pin


def test_unreferenced_slice_not_sent_to_new_destination(sample,monkeypatch):
    s = sample
    _simulate(monkeypatch)
    first = packs.pack(s.archive, s.store, s.receipt["manifest"])
    db = s.archive / cp.DATABASE
    db.write_bytes(db.read_bytes()[:v1.BLOCK])
    m = {**s.index.manifest, "database": cp._description(db)}
    (s.archive / cp.MANIFEST).write_bytes(cp._encode(m))
    s.receipt = packs.pack(s.archive,s.store,v1.digest(cp._encode(m)),
                           previous=(first["index"], first["manifest"]))
    with pytest.raises(ValueError, match="Repack"):
        _publish(s)
    assert not s.remote.counter
    s.receipt = packs.pack(s.archive,s.store,v1.digest(cp._encode(m)))
    _publish(s)
    assert catalog.trusted(s.state,s.remote.folder_id)


def test_cold_cache_space_checked_before_first_write(sample,monkeypatch):
    s = sample
    _simulate(monkeypatch)
    free = 3 * s.index.size + 16 * packs.MIB
    monkeypatch.setattr(packs.shutil, "disk_usage", lambda _: SimpleNamespace(free=free))
    with pytest.raises(OSError,match="space"):
        _publish(s)
    assert not s.remote.counter

def test_inventory_checks_membership_and_origin(sample,monkeypatch):
    s = sample
    _simulate(monkeypatch)
    pin, _ = _publish(s)
    count = s.remote.counter

    def wrong():
        return catalog.Snapshot(s.remote, [], s.remote.inventory())

    with pytest.raises(ValueError,match="Earlier generation"):
        _publish(s,name="other",parent=pin,inventory=wrong)
    assert s.remote.counter == count and catalog.trusted(s.state,s.remote.folder_id) == pin


def test_catalog_estimate_is_nonpublishing_and_bounds_first_upload(sample,monkeypatch):
    s = sample
    _simulate(monkeypatch)
    before = set(s.state.iterdir())
    pin, plan = catalog.publish(s.remote,s.state,None,"example",s.store,s.receipt,
                                s.remote.inventory,s.work,dry_run=True)
    assert pin is None and plan["dry_run"] and plan["upper_bound"]
    assert s.remote.counter == 0 and not s.remote.items
    assert set(s.state.iterdir()) == before
    assert catalog.trusted(s.state,s.remote.folder_id) is None
    _, real = _publish(s)
    assert real["delta_bytes"] <= plan["delta_bytes"]
    assert plan["new_objects"] == len(s.remote.items)


def test_publication_refuses_inventory_obtained_before_lock(sample, monkeypatch):
    _simulate(monkeypatch)
    s = sample
    cached = s.remote.inventory()
    with pytest.raises(PermissionError, match="fresh"):
        _publish(s, inventory=lambda: cached)
    assert not s.remote.counter and not s.remote.puts
    assert catalog.trusted(s.state, s.remote.folder_id) is None


def _stage_next(s):
    db = s.archive / cp.DATABASE
    db.write_bytes(db.read_bytes() + b"second")
    manifest = {**s.index.manifest, "database": cp._description(db)}
    encoded = cp._encode(manifest)
    (s.archive / cp.MANIFEST).write_bytes(encoded)
    prior = s.receipt["index"], s.receipt["manifest"]
    s.receipt = packs.pack(s.archive, s.store, v1.digest(encoded), previous=prior)


def _disturb(view, fault, first, staged):
    if fault == "extra":
        view["files"].append(dict(id="other", kind="archive", size=1, previous_bytes=0, charged_bytes=1))
    elif fault == "missing":
        view["files"] = [row for row in view["files"] if row["id"] != first]
    elif fault == "replaced":
        next(row for row in view["files"] if row["id"] == staged)["sha256"] = HASH
    elif fault == "moved":
        view.direct_ids = view.direct_ids - {staged}
    elif fault == "version":
        next(row for row in view["files"] if row["id"] == staged)["previous_bytes"] = 1
    elif fault == "quota":
        view["reserved_bytes"] = catalog.budget.LIMIT
    elif fault == "history":
        view["coverage"]["versions"] = False
    elif fault == "free":
        view["account_free_bytes"] = 0
    else:
        raise AssertionError(fault)


@pytest.mark.parametrize("stage", [2, 3])
@pytest.mark.parametrize("fault", ["extra", "missing", "replaced", "moved", "quota", "history", "version"])
def test_inventory_drift_never_activates_and_retry_is_idempotent(sample, monkeypatch, stage, fault):
    _simulate(monkeypatch)
    s = sample
    prior, _ = _publish(s)
    saved = dict(s.remote.items)
    _stage_next(s)
    observations = []

    def changes():
        view = s.remote.inventory()
        observations.append(len(s.remote.puts))
        if len(observations) == stage:
            assert s.remote.puts[-1] not in saved
            _disturb(view, fault, prior["id"], s.remote.puts[-1])
        return view

    with pytest.raises((ValueError, PermissionError)):
        _publish(s, name="later", parent=prior, inventory=changes)
    assert len(observations) == stage
    assert len(s.remote.puts) == s.remote.counter - (stage == 2)
    assert catalog.trusted(s.state, s.remote.folder_id) == prior
    assert all(s.remote.items[k] == data for k, data in saved.items())
    catalog.recover(s.remote, prior, "example", s.cache, s.target)
    assert cp._description(s.target) == s.index.manifest["database"]
    reserved = s.remote.counter
    pin, report = _publish(s, name="later", parent=prior)
    assert pin != prior and reserved == s.remote.counter
    assert len(set(s.remote.puts)) == len(s.remote.puts) == reserved
    actual = sum(map(len, s.remote.items.values()))
    assert report["verified_physical_bytes"] == actual
    assert report["delta_bytes"] == (len(s.remote.items[pin["id"]]) if stage == 2 else 0)


def test_catalog_itself_must_fit_refreshed_account_space(sample, monkeypatch):
    _simulate(monkeypatch)
    s = sample

    def exhausted():
        view = s.remote.inventory()
        if s.remote.items:
            _disturb(view, "free", None, None)
        return view

    with pytest.raises(PermissionError, match="accounting"):
        _publish(s, inventory=exhausted)
    assert len(s.remote.items) == len(s.index.objects)
    assert catalog.trusted(s.state, s.remote.folder_id) is None
    pin, report = _publish(s)
    assert report["delta_bytes"] == len(s.remote.items[pin["id"]])
    assert report["resumed_bytes"] == sum(s.index.objects.values())
