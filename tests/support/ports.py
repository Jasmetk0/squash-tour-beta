"""A local port for one test server that no other test process receives as well."""

import socket
from collections import deque

# Bound UDP sockets. TCP and UDP ports are separate, so the server can use the
# port, while a second test process cannot take the same guard. The system
# releases a guard with its process.
_GUARDS = deque(maxlen=128)


def free_port() -> int:
    """Asking for a free port and closing it alone lets two processes get the same one.

    The slower server then fails to bind and its test talks to the other server.
    """
    while True:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.bind(("127.0.0.1", 0))
            port = int(probe.getsockname()[1])
            guard = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                guard.bind(("127.0.0.1", port))
            except OSError:
                guard.close()
                continue
        if len(_GUARDS) == _GUARDS.maxlen:
            _GUARDS.popleft().close()
        _GUARDS.append(guard)
        return port
