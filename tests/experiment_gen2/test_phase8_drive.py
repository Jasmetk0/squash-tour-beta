"""Offline Drive wire contracts. No credentials or external I/O."""
from contextlib import nullcontext
import json

import pytest

from tools import phase8_drive as drive

pytestmark = pytest.mark.smoke
_OBJECT = b"\x00\x01\x02\x03"
_URI = "https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable&upload_id=test"


def _encode(data):
    return json.dumps(data).encode()


class Wire:
    """Fake HTTPS peer. Exercise the adapter's real request and body bounds."""

    def __init__(self):
        self.items = {}
        for item, parent in [("project", None), ("runs", "project"), ("pack", "runs")]:
            self.items[item] = dict(id=item, ownedByMe=True, shared=False, trashed=False,
                                    mimeType=drive._FOLDER, parents=[parent] if parent else [],
                                    permissions=[{"type": "user", "role": "owner"}])
        self.items["pack"].update(mimeType=drive._BINARY, size="4", quotaBytesUsed="10", version="5")
        self.starts = [(200, b"", {"Location": _URI})]
        self.puts = [(200, _encode({"id": "pack"}), {})]
        self.downloads = [(200, _OBJECT, {})]
        self.sent = []
        self.requests = []
        self.delays = []

    def __call__(self, host, timeout):
        assert host == "www.googleapis.com" and 0 < timeout <= 60
        return self

    def close(self):
        pass

    def set_debuglevel(self, level):
        assert level == 0

    def request(self, method, route, *, body, headers):
        assert headers["Accept-Encoding"] == "identity"
        self.requests.append((method, route))
        reply = self._route(method, route, body, headers)
        if isinstance(reply, Exception):
            raise reply
        self.status, self.data, self.headers = reply
        self.length = len(self.data)

    def _route(self, method, route, body, headers):
        if method == "POST":
            assert route == "/upload/drive/v3/files?uploadType=resumable&fields=id"
            meta = json.loads(body)
            assert meta["id"] == "pack" and meta["parents"] == ["runs"]
            assert meta["mimeType"] == "application/octet-stream"
            assert headers["X-Upload-Content-Length"] == "4"
            return self.starts.pop(0)
        if method == "PUT":
            assert route == _URI.removeprefix("https://www.googleapis.com")
            self.sent.append((headers["Content-Range"], bytes(body)))
            return self.puts.pop(0)
        assert method == "GET" and body is None
        name, query = route.removeprefix("/drive/v3/files/").split("?")
        if name == "generateIds":
            return 200, _encode({"ids": ["pack"]}), {}
        if query == "alt=media":
            assert name == "pack"
            return self.downloads.pop(0)
        assert "permissions(type,role)" in query
        return 200, _encode(self.items[name]), {}

    def getresponse(self):
        return nullcontext(self)

    def getheader(self, name):
        return self.headers.get(name)

    def read(self, n):
        self.length = max(0, self.length - n)
        return self.data[:n]


@pytest.fixture
def wire(monkeypatch):
    peer = Wire()
    monkeypatch.setattr(drive, "HTTPSConnection", peer)
    monkeypatch.setattr(drive.time, "sleep", peer.delays.append)
    return peer


def _client(writable=False):
    return drive.Drive("placeholder", "runs", project_id="project", write_enabled=writable)


def test_read_only_default_and_no_implicit_identifiers(wire):
    client = _client()
    with pytest.raises(PermissionError):
        client.reserve()
    with pytest.raises(PermissionError):
        client.put(_OBJECT, file_id="pack")
    with pytest.raises(ValueError):
        client.get("../escape", 4)
    with pytest.raises(ValueError):
        client.get("pack", True)
    with pytest.raises(ValueError):
        _client(True).put(b"")
    assert not wire.requests


def test_recover_partial_upload_only_after_querying_status(wire):
    wire.puts[:0] = [TimeoutError(), (308, b"", {"Range": "bytes=0-1"})]
    client = _client(True)
    reserved = client.reserve()
    assert client.put(_OBJECT, file_id=reserved) == "pack"
    assert wire.sent == [("bytes 0-3/4", _OBJECT), ("bytes */4", b""), ("bytes 2-3/4", _OBJECT[2:])]
    assert wire.delays == [1, 2]
    assert not wire.downloads
    assert client.usage("pack") == dict(size=4, quota_bytes=10, version=5)


def test_lost_ack_does_not_duplicate_upload(wire):
    wire.puts.insert(0, (503, b"", {}))
    assert _client(True).put(_OBJECT) == "pack"
    assert wire.sent == [("bytes 0-3/4", _OBJECT), ("bytes */4", b"")]
    assert len([r for r in wire.requests if r[0] == "POST"]) == 1


@pytest.mark.parametrize("received", ["bytes=0-9", "bytes=1-2", "bytes=0-3", "bytes=1-"])
def test_invalid_progress_never_sends_another_chunk(wire, received):
    wire.puts.insert(0, (308, b"", {"Range": received}))
    with pytest.raises(ValueError, match="progress"):
        _client(True).put(_OBJECT)
    assert len(wire.sent) == 1 and wire.downloads


@pytest.mark.parametrize("start", [
    (302, b"", {"Location": _URI}),
    (200, b"", {"Location": _URI.replace(".com/", ".com.example/")}),
    (200, b"", {"Location": _URI.replace("https:", "http:")}),
    (200, b"", {"Location": _URI.replace("files?", "files/other?")}),
    (200, b"", {"Location": _URI + "\r\n"}),
    (200, b"", {}),
])
def test_untrusted_location_or_redirect_rejected_before_body(wire, start):
    wire.starts = [start]
    with pytest.raises(ValueError):
        _client(True).put(_OBJECT)
    assert not wire.sent


@pytest.mark.parametrize("item,change", [
    ("project", {"shared": True}),
    ("project", {"ownedByMe": False}),
    ("runs", {"permissions": []}),
    ("runs", {"parents": ["runs"]}),
    ("runs", {"trashed": True}),
    ("runs", {"mimeType": "application/vnd.google-apps.shortcut"}),
    ("runs", {"shared": None}),
    ("runs", {"driveId": "external"}),
    ("pack", {"parents": ["project"]}),
    ("pack", {"id": "another"}),
    ("pack", {"permissions": [{"role": "owner", "type": "user"}, {"role": "reader"}]}),
])
def test_unknown_or_shared_scope_denied_before_media(wire, item, change):
    wire.items[item].update(change)
    with pytest.raises(PermissionError):
        _client().get("pack", 4)
    if item != "pack":
        with pytest.raises(PermissionError):
            _client(True).put(_OBJECT)
    assert wire.downloads and not wire.sent and wire.starts


def test_conflict_requires_byte_for_byte_readback(wire):
    wire.starts = [(409, b"", {})] * 2
    assert _client(True).put(_OBJECT, file_id="pack") == "pack"
    wire.downloads.append((200, b"oops", {}))
    with pytest.raises(ValueError, match="readback"):
        _client(True).put(_OBJECT, file_id="pack")
    assert not wire.sent


def test_retry_download_then_fail_closed_for_oversized_data(wire):
    wire.downloads[:0] = [(429, b"", {}), (200, b"x", {}), ConnectionResetError()]
    assert _client().get("pack", 4) == _OBJECT
    assert wire.delays == [1, 2, 4]
    wire.downloads.append((200, b"large", {}))
    with pytest.raises(ValueError, match="Oversized"):
        _client().get("pack", 4)


def test_permanent_errors_do_not_echo_response_or_retry(wire):
    wire.downloads = [(403, b"do-not-log", {})]
    with pytest.raises(PermissionError) as error:
        _client().get("pack", 4)
    assert "do-not-log" not in str(error.value)
    assert not wire.delays


def test_exhausted_transient_failures_are_bounded(wire):
    wire.downloads = [(503, b"", {})] * 4
    with pytest.raises(ConnectionError):
        _client().get("pack", 4)
    assert wire.delays == [1, 2, 4]


def test_changed_object_is_not_returned(wire, monkeypatch):
    read = wire.read

    def changed(n):
        if wire.data == _OBJECT:
            wire.items["pack"]["version"] = "6"
        return read(n)

    monkeypatch.setattr(wire, "read", changed)
    with pytest.raises(ValueError, match="changed"):
        _client().get("pack", 4)


def test_resume_cannot_redirect_and_no_progress_is_bounded(wire):
    wire.puts = [(308, b"", {"Location": _URI})]
    with pytest.raises(ValueError, match="redirect"):
        _client(True).put(_OBJECT)
    wire.starts = [(200, b"", {"Location": _URI})]
    wire.puts = [(503, b"", {})] * 7
    with pytest.raises(ConnectionError):
        _client(True).put(_OBJECT)
    assert wire.sent[-6:] == [("bytes */4", b"")] * 6
    assert wire.downloads


def test_recheck_private_folder_after_session_creation(wire, monkeypatch):
    process = wire._route

    def change_acl(method, *args):
        reply = process(method, *args)
        if method == "POST":
            wire.items["project"]["shared"] = True
        return reply

    monkeypatch.setattr(wire, "_route", change_acl)
    with pytest.raises(PermissionError):
        _client(True).put(_OBJECT)
    assert not wire.sent


@pytest.mark.parametrize("size", ["0", "5", "-1", 4, None])
def test_unbounded_or_untrusted_size_denied_before_media(wire, size):
    wire.items["pack"]["size"] = size
    with pytest.raises(ValueError):
        _client().get("pack", 4)
    assert wire.downloads


def test_publication_needs_a_pinned_project(wire):
    for project in (None, "runs"):
        with pytest.raises(PermissionError):
            drive.Drive("placeholder", "runs", write_enabled=True, project_id=project)
    assert not wire.requests
