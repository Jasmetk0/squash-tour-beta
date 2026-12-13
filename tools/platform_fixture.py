"""Give the benchmark ownership of its disposable native API's SQLite pool."""
from contextlib import contextmanager
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from tests.api.test_saved_revision_history_api import ApiServer


@contextmanager
def managed_server(*, database_url):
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


class FixtureFailure(Exception):
    """Simulated exception after returning a connection to the pool."""


def check_release(*, fail):
    with TemporaryDirectory(prefix="gen2-handle-check-") as directory:
        path = Path(directory) / "native.sqlite"
        renamed = path.with_suffix(".closed")
        try:
            with managed_server(database_url="sqlite:///" + path.as_posix()) as server:
                engine = server.app.state.runtime.repository._engine
                with engine.connect() as connection:
                    assert connection.exec_driver_sql("SELECT 1").scalar_one() == 1
                # A returned connection is still open in the pool on Windows.
                if sys.platform == "win32":
                    try:
                        path.rename(renamed)
                    except PermissionError as exc:
                        if exc.winerror != 32:
                            raise
                    else:
                        raise AssertionError("Expected a pooled SQLite handle")
                if fail:
                    raise FixtureFailure
        except FixtureFailure:
            assert fail
        else:
            assert not fail
        # Keep server and engine strongly reachable. No GC or cleanup retries.
        assert not server.thread.is_alive()
        path.rename(renamed)
        renamed.unlink()
    print("FIXTURE_RELEASED", "exception" if fail else "success", flush=True)


if __name__ == "__main__":
    check_release(fail=False)
    check_release(fail=True)
