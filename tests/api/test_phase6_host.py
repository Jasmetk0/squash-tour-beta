"""Only the explicit local Gen II client origin can send commands in --web mode."""
import pytest
from starlette.requests import Request

from beta_engine.api.gen2_web import _allowed


HOST = "127.0.0.1:8000"
ORIGIN = "http://" + HOST
HEADERS = [("host", HOST), ("origin", ORIGIN), ("content-type", "application/json"),
           ("sec-fetch-site", "same-origin"), ("x-gen2-snapshot", "a" * 64)]


def allowed(method, headers):
    request = Request({"type": "http", "method": method,
                       "headers": [(k.encode(), v.encode()) for k, v in headers]})
    return _allowed(request, HOST, ORIGIN)


def test_same_origin_and_plain_local_read():
    assert allowed("POST", HEADERS)
    assert allowed("GET", [("host", HOST)])
    assert not allowed("GET", [("host", "foreign.test")])
    assert not allowed("POST", [("host", HOST)])
    assert not allowed("DELETE", HEADERS)


@pytest.mark.parametrize("index,invalid", [(0, "other.test:8000"), (1, "null"), (2, "text/plain"),
                                           (3, "cross-site"), (4, "stale")])
def test_untrusted_or_duplicate_write_authority(index, invalid):
    name, value = HEADERS[index]
    damaged = [*HEADERS]
    damaged[index] = (name, invalid)
    assert not allowed("POST", damaged)
    assert not allowed("POST", HEADERS + [(name, value)])
