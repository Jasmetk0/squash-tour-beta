"""Direct loopback requests for the two real Run acceptance clients only."""

from __future__ import annotations

import json
import re
from contextlib import closing
from http.client import HTTPConnection
from urllib.parse import urlencode, urlsplit


def _segment(value: str) -> str:
    # Only IDs generated in these clean Runs and fixed route names belong here.
    # This is not a restriction on identities in existing or imported Runs.
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value):
        raise ValueError("Invalid acceptance path segment")
    return value


def created_run_id(url):
    parsed = urlsplit(url)
    prefix = "/admin/runs/"
    if (parsed.scheme, parsed.netloc) != ("http", "127.0.0.1:5173"):
        raise ValueError("Unexpected portable Run origin")
    if not parsed.path.startswith(prefix):
        raise ValueError("Unexpected portable Run page")
    return _segment(parsed.path[len(prefix):])


def _path(segments):
    """Treat every server-provided ID as one segment, never as URL syntax."""
    if not segments:
        raise ValueError("Missing acceptance path")
    return "/" + "/".join(_segment(part) for part in segments)


def read_json(*segments, query=None, timeout=60):
    target = _path(segments)
    if query:
        target += "?" + urlencode(query)
    return _request("GET", target, None, timeout)


def write_json(method, *segments, body):
    if method not in ("POST", "PUT"):
        raise ValueError("Invalid acceptance write")
    return _request(method, _path(segments), json.dumps(body).encode(), 60)


def _request(method, target, data, timeout):
    # HTTPConnection neither consults ambient proxy settings nor follows redirects.
    with closing(HTTPConnection("127.0.0.1", 8000, timeout=timeout)) as conn:
        conn.request(method, target, body=data, headers={"Content-Type": "application/json"})
        with conn.getresponse() as response:
            if 300 <= response.status < 400:
                raise ValueError("Unexpected redirect from acceptance API")
            return response.status, json.load(response)


def frontend_ready():
    with closing(HTTPConnection("127.0.0.1", 5173, timeout=2)) as conn:
        conn.request("GET", "/admin")
        with conn.getresponse() as response:
            return response.status == 200
