"""Internal Drive v3 transport for owner-only immutable objects.

Inject a short-lived access token in memory. Never log wire data, IDs or upload
session URIs. The trusted launcher must hold the exclusive project budget lease,
prevent concurrent sharing changes and authorize the complete batch before
enabling writes. File creation does not promote a catalog or prove recovery.

Protocol: https://developers.google.com/workspace/drive/api/guides/manage-uploads
          https://developers.google.com/workspace/drive/api/guides/create-file
"""
from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
import hashlib
from http.client import HTTPException, HTTPSConnection
import json
import re
import ssl
import time

from tools.phase7_reference import _identifier, _unique

MAX_OBJECT = 64 * 1024 * 1024
_META = 16384
_HOST = "www.googleapis.com"
_FILES = "/drive/v3/files/"
_UPLOAD = "/upload/drive/v3/files?"
_TRANSIENT = (0, 408, 429, 500, 502, 503, 504)
_BINARY = "application/octet-stream"
_FOLDER = "application/vnd.google-apps.folder"
_FIELDS = ("id,parents,ownedByMe,shared,trashed,driveId,mimeType,"
           "version,size,quotaBytesUsed,permissions(type,role)")


@dataclass(frozen=True, repr=False)
class _Reply:
    status: int
    data: bytes = b""
    location: str | None = None
    received: str | None = None


def _json(raw):
    try:
        value = json.loads(raw, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise ValueError("Invalid Drive response") from None
    if not isinstance(value, dict):
        raise ValueError("Expected Drive metadata")
    return value


def _number(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,19}", value):
        raise ValueError("Missing or invalid Drive byte count or version")
    return int(value)


def _session(location):
    prefix = "https://" + _HOST + _UPLOAD
    if not isinstance(location, str) or not location.startswith(prefix):
        raise ValueError("Unexpected upload endpoint")
    query = location[len(prefix):]
    if (not re.fullmatch(r"[a-zA-Z0-9=&._~%+-]{1,4096}", query)
            or not re.search(r"(?:^|&)upload_id=[^&]+", query)):
        raise ValueError("Invalid upload session")
    return _UPLOAD + query


def _offset(received, current, total):
    if received is None and current == 0:
        return 0
    match = re.fullmatch(r"bytes=0-([0-9]{1,12})", received or "")
    if not match or not current <= int(match[1]) + 1 < total:
        raise ValueError("Inconsistent upload progress")
    return int(match[1]) + 1


def _require(reply, *expected):
    if reply.status in (401, 403):
        raise PermissionError("Drive authorization refused")
    if reply.status not in expected:
        raise ValueError("Unexpected Drive response status")


class Drive:
    """One trusted folder and, optionally, the project root above it.

    Without project_id the trusted folder is itself the pinned root. Supply
    both private IDs to check the full ancestry up to the project root.
    No name lookup, refresh flow, permission edits, updates or deletes.
    """

    __slots__ = ("_token", "folder_id", "_root", "_write")

    def __init__(self, token: str, folder_id: str, *, write_enabled=False, project_id=None):
        if not isinstance(token, str) or not re.fullmatch(r"[!-~]{1,8192}", token):
            raise ValueError("Expected scoped credentials from the private launcher")
        self._token = token
        self.folder_id = _identifier(folder_id)
        self._root = self.folder_id if project_id is None else _identifier(project_id)
        if write_enabled is True and (project_id is None or project_id == folder_id):
            raise PermissionError("Pin a separate trusted project root for writes")
        self._write = write_enabled is True

    def _exchange(self, method, route, limit=_META, *, body=None, headers=None):
        request = {"Authorization": "Bearer " + self._token, "Accept-Encoding": "identity"}
        request.update(headers or {})
        try:
            with closing(HTTPSConnection(_HOST, timeout=45)) as conn:
                conn.set_debuglevel(0)
                conn.request(method, route, body=body, headers=request)
                with conn.getresponse() as response:
                    # No error bodies or arbitrary redirects enter diagnostics.
                    if response.status not in (200, 201, 308):
                        return _Reply(response.status)
                    data = response.read(limit + 1)
                    if len(data) > limit:
                        raise ValueError("Oversized Drive response")
                    if response.length:
                        return _Reply(0)  # premature EOF
                    return _Reply(response.status, data, response.getheader("Location"),
                                  response.getheader("Range"))
        except ssl.SSLCertVerificationError:
            raise PermissionError("Drive TLS verification failed") from None
        except (OSError, HTTPException):
            return _Reply(0)  # includes interruption without a response

    def _read(self, route, limit=_META, *, exact=False):
        for delay in (0, 1, 2, 4):
            if delay:
                time.sleep(delay)
            reply = self._exchange("GET", route, limit)
            if reply.status in _TRANSIENT:
                continue
            _require(reply, 200)
            if not exact or len(reply.data) == limit:
                return reply.data
        raise ConnectionError("Drive read incomplete after bounded retries")

    def _private(self, item, mime):
        meta = _json(self._read(_FILES + _identifier(item) + "?fields=" + _FIELDS))
        if (meta.get("id") != item or meta.get("mimeType") != mime or "driveId" in meta
                or meta.get("ownedByMe") is not True or meta.get("shared") is not False
                or meta.get("trashed") is not False
                or meta.get("permissions") != [{"type": "user", "role": "owner"}]):
            raise PermissionError("Expected owner-only My Drive item")
        return meta

    def check_folder(self) -> None:
        current = self.folder_id
        seen = set()
        while current not in seen and len(seen) < 16:
            seen.add(current)
            meta = self._private(current, _FOLDER)
            if current == self._root:
                return
            parents = meta.get("parents")
            if not isinstance(parents, list) or len(parents) != 1:
                break
            current = _identifier(parents[0])
        raise PermissionError("Unverified project ancestry")

    def _stat(self, file_id):
        meta = self._private(file_id, _BINARY)
        if meta.get("parents") != [self.folder_id]:
            raise PermissionError("Unexpected object parent")
        return _number(meta.get("size")), _number(meta.get("version")), meta

    def usage(self, file_id: str) -> dict[str, int]:
        """One private binary, not a full inventory. Quota includes head and pinned versions."""
        self.check_folder()
        size, version, meta = self._stat(file_id)
        return dict(size=size, version=version, quota_bytes=_number(meta.get("quotaBytesUsed")))

    def get(self, file_id: str, limit: int) -> bytes:
        """Caller must also validate the digest from the independently pinned catalog."""
        _identifier(file_id)
        if type(limit) is not int or limit <= 0:
            raise ValueError("Invalid object size bound")
        self.check_folder()
        size, version, _ = self._stat(file_id)
        if not 0 < size <= min(MAX_OBJECT, limit):
            raise ValueError("Unexpected binary size")
        data = self._read(_FILES + file_id + "?alt=media", size, exact=True)
        if self._stat(file_id)[:2] != (size, version):
            raise ValueError("Drive object changed while reading")
        self.check_folder()
        return data

    def _writable(self):
        if not self._write:
            raise PermissionError("Drive writes disabled")
        self.check_folder()

    def reserve(self) -> str:
        """Generate an ID without creating a file. Keep this privately for retry."""
        self._writable()
        ids = _json(self._read(_FILES + "generateIds?count=1&space=drive&type=files")).get("ids")
        if not isinstance(ids, list) or len(ids) != 1:
            raise ValueError("Expected exactly one reserved ID")
        return _identifier(ids[0])

    def _send(self, route, data, file_id):
        # A pack is bounded. Send it in one request, then only missing suffixes.
        # Probe server progress after ambiguous writes. Never blindly replay PUT.
        total = len(data)
        offset = 0
        probe = False
        for delay in (0, 1, 2, 4, 8, 8, 8):
            if delay:
                time.sleep(delay)
            if not probe:
                self.check_folder()
            span = "*" if probe else f"{offset}-{total - 1}"
            headers = {"Content-Type": _BINARY, "Content-Range": f"bytes {span}/{total}"}
            body = b"" if probe else memoryview(data)[offset:]
            reply = self._exchange("PUT", route, body=body, headers=headers)
            if reply.status in _TRANSIENT:
                probe = True
                continue
            _require(reply, 200, 201, 308, 409)
            if reply.status == 409:
                return  # same ID already created; exact readback is mandatory
            if reply.status != 308:
                if _json(reply.data).get("id") != file_id:
                    raise ValueError("Unconfirmed Drive object identity")
                return
            if reply.location is not None:
                raise ValueError("Unexpected upload redirect")
            offset = _offset(reply.received, offset, total)
            probe = False
        raise ConnectionError("Incomplete Drive upload; retain reserved ID and local bytes")

    def put(self, data: bytes, *, file_id: str | None = None) -> str:
        """Create only. On uncertain outcome repeat with the same reserved ID."""
        if type(data) is not bytes or not 0 < len(data) <= MAX_OBJECT:
            raise ValueError("Invalid transport object")
        if file_id is None:
            file_id = self.reserve()
        else:
            _identifier(file_id)
            self._writable()
        body = json.dumps(dict(id=file_id, parents=[self.folder_id], mimeType=_BINARY,
                               name=hashlib.sha256(data).hexdigest())).encode()
        headers = {"Content-Type": "application/json; charset=UTF-8",
                   "X-Upload-Content-Type": _BINARY, "X-Upload-Content-Length": str(len(data))}
        start = self._exchange("POST", _UPLOAD + "uploadType=resumable&fields=id",
                               body=body, headers=headers)
        _require(start, 200, 409)
        if start.status == 200:
            self._send(_session(start.location), data, file_id)
        if self.get(file_id, len(data)) != data:
            raise ValueError("Drive binary readback mismatch")
        return file_id
