"""Isolate the snapshot boundary of two W1 preview versions on two physical SQLite connections.
Use an artificial head row only. Real signed opening and HTTP are verified independently.
"""
from pathlib import Path
import tempfile, sqlite3
from types import SimpleNamespace
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

import old_w1_reader as original
from beta_engine.application import fax_first_live_qualification as candidate

class SeenBoth(Exception):
    pass

def read(module, target):
    with tempfile.TemporaryDirectory() as root:
        path = Path(root) / "probe.db"
        engine = create_engine("sqlite:///" + str(path))
        with engine.begin() as writer:
            assert writer.exec_driver_sql("PRAGMA journal_mode=WAL").scalar() == "wal"
            writer.exec_driver_sql("CREATE TABLE probe (head TEXT)")
            writer.exec_driver_sql("INSERT INTO probe VALUES ('old')")
        repo = SimpleNamespace(_session_factory=sessionmaker(bind=engine))
        class TwoSelects:
            def __init__(self, repository):
                assert repository is repo
            def _context(self, session, **scope):
                before = session.scalar(text("SELECT head FROM probe"))
                with engine.begin() as writer:
                    writer.exec_driver_sql("UPDATE probe SET head='new'")
                after = session.scalar(text("SELECT head FROM probe"))
                raise SeenBoth(before, after)
        # Only the probe module's reference is local to this disposable process.
        # The real service is not patched or invoked in this transaction probe.
        reference = module.CalendarTourService
        try:
            module.CalendarTourService=TwoSelects
            module.preview_first_live_qualification(repo, run_id="run", branch_id="branch", expected_revision_id="old")
        except SeenBoth as observed:
            with engine.connect() as observer:
                current = observer.exec_driver_sql("SELECT head FROM probe").scalar()
            print(module.__name__, "before and after", observed.args, "new reader", current, flush=True)
            assert observed.args == target and current == "new"
        else:
            raise AssertionError("Reader skipped the query")
        finally:
            module.CalendarTourService=reference
            engine.dispose()

print("SQLite",sqlite3.sqlite_version)
read(original,("old","new"))
read(candidate,("old","old"))
