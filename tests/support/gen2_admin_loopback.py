"""Drive the real Admin in process without adding httpx to the native test lock."""
from contextlib import contextmanager
import socket
import time

from anyio.from_thread import start_blocking_portal
import uvicorn

from tests.support.gen2_managed import LoopbackClient


class _AdminClient(LoopbackClient):
    def post(self, path, *, json):
        """Accept Player.step's JSON keyword."""
        return self.request("POST", path, json_data=json)


@contextmanager
def serve_admin(app):
    """Keep the server and any direct SQLite assertions on the same thread."""
    with socket.socket() as sock, start_blocking_portal() as portal:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error", lifespan="on")
        server = uvicorn.Server(config)
        task = portal.start_task_soon(server.serve, [sock])
        try:
            deadline = time.monotonic() + 20
            while not server.started:
                if task.done() or time.monotonic() >= deadline:
                    raise RuntimeError("In-process Admin failed to start")
                time.sleep(0.05)
            yield _AdminClient(f"http://127.0.0.1:{port}"), portal
        finally:
            server.should_exit = True
            task.result(timeout=10)
