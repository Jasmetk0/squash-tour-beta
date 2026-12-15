"""Run a real Saved game through the Drive adapter with only HTTP replaced.

No credentials, network storage, uploaded artifacts or external data. The peer
models a lost completion reply and an outage before the final budget decision.
"""
from collections import Counter
import json
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest

from tests.experiment_gen2.test_phase8_inventory import _Reader, _item
from tools import phase8_budget as budget
from tools import phase8_catalog as catalog
from tools import phase8_drive as drive
from tools import phase8_inventory as inventory
from tools import phase8_packs as packs

pytestmark = pytest.mark.smoke


def _ok(**payload):
    return drive._Reply(200, json.dumps(payload).encode())


class _Peer(_Reader):
    """Keep immutable object bytes, session acknowledgments and metering apart."""

    def __init__(self):
        super().__init__()
        self.items = {k: self.items[k] for k in ("project", "refs")}
        self.objects = {}
        self.sessions = {}
        self.calls = Counter()
        self.block_final = True
        self.media = []

    def _begin(self, body, headers):
        spec = json.loads(body)
        key = spec["id"]
        assert spec["parents"] == ["refs"] and spec["mimeType"] == drive._BINARY
        assert key not in self.sessions
        self.sessions[key] = (spec["name"], int(headers["X-Upload-Content-Length"]))
        url = "https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable&upload_id=" + key
        return drive._Reply(200, location=url)

    def _finish(self, key, body, headers):
        digest, size = self.sessions[key]
        if not body:
            assert key in self.objects and headers["Content-Range"] == f"bytes */{size}"
            self.calls["probe"] += 1
            return _ok(id=key)
        assert headers["Content-Range"] == f"bytes 0-{size-1}/{size}"
        assert key not in self.objects and len(body) == size
        assert packs.v1.digest(bytes(body)) == digest
        self.objects[key] = bytes(body)
        self.items[key] = dict(_item(key, "refs", size), sha256Checksum=digest)
        if len(self.objects) == 1:
            return drive._Reply(503)  # stored, acknowledgment lost
        return _ok(id=key)

    def exchange(self, method, route, limit=16384, *, body=None, headers=None):
        self.calls[method] += 1
        path = urlsplit(route)
        query = parse_qs(path.query)
        if method == "POST":
            assert path.path == "/upload/drive/v3/files"
            return self._begin(body, headers)
        if method == "PUT":
            return self._finish(query["upload_id"][0], body, headers)
        assert method == "GET"
        if path.path.endswith("/generateIds"):
            self.calls["reserved"] += 1
            return _ok(ids=[f"object{self.calls['reserved']}"])
        if path.path == "/drive/v3/about":
            self.calls["quota"] += 1
            if self.block_final and self.calls["quota"] >= 3:
                return drive._Reply(503)
            return _ok(storageQuota=dict(limit=str(budget.LIMIT), usage=str(sum(map(len, self.objects.values())))))
        if query.get("alt") == ["media"]:
            key = path.path.split("/")[-1]
            self.media.append(key)
            data = self.objects[key]
            assert limit == len(data)
            return drive._Reply(200, data)
        return _ok(**self.page(path.path, query))


def _client(writable=False):
    return drive.Drive("fixture", "refs", project_id="project", write_enabled=writable)


def _publish(client, state, store, work, receipt):
    def collect():
        return inventory.collect(client, {"project": "other"}, kinds={"refs": "pack"},
                                 coverage=dict.fromkeys(budget.SCOPES, True), reserved_bytes=0,
                                 staging_bytes=0)

    return catalog.publish(client, state, None, "synthetic/slot", store, receipt, collect, work)


def test_real_save_after_drive_protocol_retry_and_independent_read(tmp_path, monkeypatch):
    from tests.experiment_gen2 import test_phase6_checkpoint as live

    peer = _Peer()
    delays = []
    monkeypatch.setattr(drive.Drive, "_exchange", peer.exchange)
    monkeypatch.setattr(drive, "time", SimpleNamespace(sleep=delays.append))
    state, store, work, cache = [tmp_path / name for name in ("trust", "objects", "work", "empty")]
    catalog.initialize(state, "refs")
    for folder in (store, work, cache):
        folder.mkdir(mode=0o700)

    archive = tmp_path / "checkpoint"
    saved = live._capture_live(live._native(tmp_path), archive)
    receipt = packs.pack(archive, store, saved["manifest_sha256"])
    with pytest.raises(ConnectionError, match="bounded retries"):
        _publish(_client(True), state, store, work, receipt)
    assert catalog.trusted(state, "refs") is None
    assert peer.calls["probe"] == 1 and delays == [1, 1, 2, 4]
    staged = dict(peer.objects)
    assert len(staged) == receipt["packs"] + 2 == peer.calls["reserved"]
    assert peer.calls["POST"] == len(staged) and peer.calls["PUT"] == len(staged) + 1

    peer.block_final = False
    pin, report = _publish(_client(True), state, store, work, receipt)
    assert peer.calls["reserved"] == peer.calls["POST"] == len(staged)
    assert peer.calls["PUT"] == len(staged) + 1 and peer.objects == staged
    assert report["delta_bytes"] == 0
    assert report["resumed_bytes"] == report["verified_physical_bytes"] == sum(map(len, staged.values()))
    peer.media.clear()
    fresh = _client()
    assert catalog.trusted(state, fresh.folder_id) == pin
    target = tmp_path / "play.db"
    restored = catalog.recover(fresh, pin, "synthetic/slot", cache, target)
    assert Counter(peer.media) == Counter(staged.keys())
    assert restored["replay"]["anchor"] == "not-used" and restored["replay"]["steps"] == 1
    assert packs.cp._sha(target) == packs.cp._sha(archive / packs.cp.DATABASE)
    live._continue(target, saved)
    print("P8PROTOCOL", json.dumps(dict(network=False, bytes=report["resumed_bytes"], objects=len(staged),
                                        retry_bytes=report["delta_bytes"], cold_reads=len(peer.media),
                                        requests=dict(peer.calls), replay_steps=1, continued=True)))
