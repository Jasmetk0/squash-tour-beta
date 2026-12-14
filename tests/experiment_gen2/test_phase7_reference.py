"""Synthetic private reference checks. No cloud credentials, DB uploads or live service calls."""
from contextlib import closing
import io
import json
import sqlite3
import time
import zlib

import pytest

from tools import phase7_blocks as blocks
from tools import phase7_reference as registry

pytestmark = pytest.mark.smoke


def _bytes(value):
    return json.dumps(value, sort_keys=True).encode()


def test_bounded_stream_and_block_integrity(tmp_path):
    with pytest.raises(ValueError):
        blocks.bounded_read(io.BytesIO(b"toolong"), 3)
    for payload in (zlib.compress(b"x" * (blocks.BLOCK + 1)), zlib.compress(b"a")[:-1],
                    zlib.compress(b"a") + b"extra", zlib.compress(b"")):
        with pytest.raises(ValueError):
            blocks._inflate(payload)
    store = blocks.LocalObjects(tmp_path)
    key, n = store.put(b"checked")
    assert n == 7 and store.put(b"checked") == (key, 0)
    with pytest.raises(ValueError):
        store.get("../outside", 128)
    (tmp_path / key).write_bytes(b"changed")
    with pytest.raises(ValueError, match="immutable"):
        store.put(b"checked")


@pytest.mark.parametrize("bad", [
    {"shared": True}, {"trashed": True}, {"driveId": "external"}, {"ownedByMe": False},
    {"parents": ["other"]}, {"mimeType": "application/vnd.google-apps.shortcut"}, {"id": "different"},
])
def test_untrusted_drive_scope_never_requests_media(monkeypatch, bad):
    item = dict(id="sample", ownedByMe=True, shared=False, trashed=False,
                parents=["folder"], mimeType="application/octet-stream")
    def read(_id, query, _limit):
        assert query.startswith("fields=")
        return _bytes({**item, **bad})
    remote = registry.ReadOnlyDrive("synthetic")
    monkeypatch.setattr(remote, "_read", read)
    with pytest.raises(ValueError):
        remote.download("sample", "folder", 123)


def test_pinned_catalogue_refuses_ambiguity_and_incomplete_references(monkeypatch):
    drive = registry.ReadOnlyDrive("synthetic")
    monkeypatch.setattr(drive, "metadata", lambda _: {"mimeType": "application/vnd.google-apps.folder"})
    raw = b'{"entries":{"one":0,"one":1}}'
    monkeypatch.setattr(drive, "download", lambda *_: raw)
    with pytest.raises(ValueError, match="Duplicate"):
        registry.resolve(drive,"folder","catalogue",blocks.digest(raw),"one")
    with pytest.raises(ValueError, match="Untrusted"):
        registry.resolve(drive,"folder","catalogue","0"*64,"one")
    raw = _bytes(dict(schema=registry.CATALOG, folder_id="folder", entries={"one":{"status":"pending"}}))
    with pytest.raises(ValueError, match="not verified"):
        registry.resolve(drive,"folder","catalogue",blocks.digest(raw),"one")
    with pytest.raises(KeyError):
        registry.resolve(drive,"folder","catalogue",blocks.digest(raw),"absent")


def _transport(monkeypatch, store, receipt):
    objects = {p.name: "object_"+p.name for p in store.iterdir()}
    data = {"schema":registry.CATALOG, "folder_id":"folder", "objects":objects,
            "entries":{"fixture/W4":{"status":"verified", **receipt}}}
    raw = _bytes(data)
    def read(object_id, query, _limit):
        if query.startswith("fields="):
            mime = "application/vnd.google-apps.folder" if object_id == "folder" else "application/octet-stream"
            return _bytes(dict(id=object_id, ownedByMe=True, shared=False, trashed=False,
                               parents=["folder"], mimeType=mime))
        assert query == "alt=media"
        if object_id == "catalogue":
            return raw
        return (store / blocks.checked_id(object_id.removeprefix("object_"))).read_bytes()
    remote = registry.ReadOnlyDrive("synthetic")
    monkeypatch.setattr(remote, "_read", read)
    return registry.resolve(remote, "folder", "catalogue", blocks.digest(raw), "fixture/W4")


def _reject_media(store, restored, recipe, manifest):
    missing = restored.with_name("must-not-exist.db")
    record = json.loads(store.get(recipe,blocks.MAX_RECIPE))
    path = store.path / record["blocks"][0]
    payload = path.read_bytes()
    path.unlink()
    with pytest.raises(ValueError):
        blocks.restore(store, missing, recipe, manifest)
    path.write_bytes(payload[:-1]+bytes([payload[-1]^1]))
    with pytest.raises(ValueError, match="Transport"):
        blocks.restore(store, missing, recipe, manifest)
    path.write_bytes(payload)
    with pytest.raises(ValueError, match="Wrong checkpoint"):
        blocks.restore(store, missing, recipe, "0"*64)
    assert not missing.exists()


def test_two_private_objects_and_real_play_after_pinned_restore(tmp_path, monkeypatch):
    from tests.experiment_gen2 import test_phase6_checkpoint as live

    db = live._native(tmp_path)
    original, after, paste = (tmp_path/name for name in ("before", "after", "objects"))
    paste.mkdir(mode=0o700)
    with closing(sqlite3.connect(db)) as conn:
        head, root = live._pointer(conn)
    first = live.cli("create", db, original, *live.OWNER, "--saved-head", head, "--root", root)
    next_receipt = live._capture_live(db, after)
    started = time.monotonic()
    old = blocks.pack(original, paste, first["manifest_sha256"])
    current = blocks.pack(after, paste, next_receipt["manifest_sha256"])
    assert old["new_bytes"] and current["new_bytes"]
    assert old["recipe_sha256"] != current["recipe_sha256"]
    assert blocks.pack(after, paste, next_receipt["manifest_sha256"])["new_bytes"] == 0
    unique = sum(p.stat().st_size for p in paste.iterdir())
    assert unique == old["new_bytes"] + current["new_bytes"]
    print("P7_PACK", json.dumps(dict(unique=unique, raw=old["database_bytes"]+current["database_bytes"],
          reused=current["reused_bytes"], wall=time.monotonic()-started)))
    restored = tmp_path / "restored.db"
    store, recipe, manifest = _transport(monkeypatch, paste, current)
    started = time.monotonic()
    answer = blocks.restore(store, restored, recipe, manifest, replay=True)
    assert answer["saved_head"] == next_receipt["saved_head"]
    assert blocks.checkpoint._sha(restored) == blocks.checkpoint._sha(after / blocks.checkpoint.DATABASE)
    print("P7_RESTORED", round(time.monotonic()-started,4))
    with pytest.raises(FileExistsError):
        blocks.restore(store, restored, recipe, manifest)
    _reject_media(blocks.LocalObjects(paste), restored, recipe, manifest)
    live._continue(restored, next_receipt)
    copy = tmp_path / "older.db"
    assert blocks.restore(blocks.LocalObjects(paste), copy, old["recipe_sha256"],
                          old["manifest_sha256"])["saved_head"] == first["saved_head"]
