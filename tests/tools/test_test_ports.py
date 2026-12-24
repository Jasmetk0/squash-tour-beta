"""Test processes that run side by side must not share a server port."""

import socket
import subprocess
import sys

import pytest

from tests.support import ports


@pytest.mark.smoke
def test_a_port_is_free_for_the_server_and_refused_to_another_process(monkeypatch):
    port = ports.free_port()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.bind(("127.0.0.1", port))  # the guard does not keep the server out

    # Another process is offered the same port first, as the system may do.
    script = f"""
import socket
from tests.support import ports

class Probe(socket.socket):
    offers = iter([{port}])

    def getsockname(self):
        own = super().getsockname()
        return own[0], next(self.offers, own[1])

ports.socket.socket = Probe
print(ports.free_port())
"""
    other = subprocess.run([sys.executable, "-c", script], check=True, capture_output=True, text=True, timeout=60)
    assert int(other.stdout) != port


def test_old_guards_are_released(monkeypatch):
    monkeypatch.setattr(ports, "_GUARDS", ports.deque(maxlen=2))
    first = ports.free_port()
    ports.free_port()
    ports.free_port()
    assert len(ports._GUARDS) == 2
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as released:
        released.bind(("127.0.0.1", first))
