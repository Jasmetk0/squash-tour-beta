"""Give the benchmark ownership of its disposable native API's SQLite pool."""
from contextlib import contextmanager

from tests.api.test_saved_revision_history_api import ApiServer


@contextmanager
def managed_server(*, database_url):
    """Stop the HTTP worker before closing its idle database connections."""
    server = ApiServer(database_url=database_url)
    try:
        with server:
            yield server
    finally:
        if server.thread.is_alive():
            raise RuntimeError("The fixture server has not stopped")
        runtime = getattr(server.app.state, "runtime", None)
        if runtime is not None:
            runtime.repository._engine.dispose()
