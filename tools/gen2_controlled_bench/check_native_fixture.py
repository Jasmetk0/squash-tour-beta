"""Run the controlled benchmark fixture against a real native server and SQLite."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from sqlalchemy import event

from native_fixture import managed_server


class FixtureFailure(Exception):
    """Raise after the server has returned the connection to its pool."""


def check_pooled_handle(path, renamed):
    if sys.platform != "win32":
        return
    try:
        path.rename(renamed)
    except PermissionError as exc:
        if exc.winerror == 32:
            return
        raise
    raise AssertionError("Expected Windows to refuse a rename with SQLite still open")


def check_release(*, fail):
    with TemporaryDirectory(prefix="gen2-handle-check-") as directory:
        path = Path(directory) / "native.sqlite"
        renamed = path.with_suffix(".closed")
        stopped = []
        try:
            with managed_server(database_url="sqlite:///" + path.as_posix()) as server:
                engine = server.app.state.runtime.repository._engine
                event.listen(engine, "engine_disposed", lambda _: stopped.append(not server.thread.is_alive()))
                with engine.connect() as connection:
                    assert connection.exec_driver_sql("SELECT 1").scalar_one() == 1
                check_pooled_handle(path, renamed)
                if fail:
                    raise FixtureFailure
        except FixtureFailure:
            assert fail
        else:
            assert not fail
        # Both server and engine are still reachable. No GC, sleeps or retries.
        assert stopped == [True]
        path.rename(renamed)
        renamed.unlink()
    print("FIXTURE_RELEASED", "exception" if fail else "success", flush=True)


if __name__ == "__main__":
    check_release(fail=False)
    check_release(fail=True)
