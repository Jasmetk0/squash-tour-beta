"""Local-only probes for the Player Package restart acceptance."""

import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest

from scripts.player_package_browser_process import (
    assert_port_closed,
    local_port,
    wait_web,
    web_origin,
)

pytestmark = pytest.mark.pr_critical


@pytest.mark.parametrize("value", [
    "https://127.0.0.1:5173", "http://127.0.0.1:5173@localhost:8000",
    "http://example.invalid:5173", "http://127.0.0.1:5173/path",
    "http://127.0.0.1:5173?next=x", "http://127.0.0.1:5173#fragment",
    "file:///tmp/index.html", "http://localhost:65536",
    "http://local\thost:5173", "http://localhost:5173\r\n",
    "http://localhost:05173", "http://localhost:5173?", "http://localhost:5173#",
    "http://localhost:", "http://[localhost:5173",
])
def test_browser_rejects_nonlocal_or_ambiguous_origins(value):
    with pytest.raises(argparse.ArgumentTypeError):
        web_origin(value)


@pytest.mark.parametrize("value", ["-1", "0", "80", "65536", "8000 ", "8000/"])
def test_port_requires_an_unprivileged_numeric_listener(value):
    with pytest.raises(argparse.ArgumentTypeError):
        local_port(value)


def test_probe_refuses_redirect_and_checks_real_listener_shutdown():
    seen = []

    class LocalVite(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            self.send_response(302 if self.path == "/" else 200)
            self.send_header("Location", "/other")
            self.end_headers()

    with HTTPServer(("127.0.0.1", 0), LocalVite) as server:
        port = server.server_port
        origin = web_origin(f"http://localhost:{port}/")
        assert origin == f"http://127.0.0.1:{port}"
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with pytest.raises(AssertionError, match="still has a listener"):
                assert_port_closed(port)
            with pytest.raises(RuntimeError, match="must not redirect"):
                wait_web(origin)
        finally:
            server.shutdown()
            thread.join(timeout=5)
    assert seen == ["/"]
    assert_port_closed(port)
