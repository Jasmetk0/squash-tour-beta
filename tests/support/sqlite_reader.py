"""SQLite reader for test evidence at literal filesystem paths."""

import sqlite3
from contextlib import AbstractContextManager, closing
from pathlib import Path


def read_only_database(path: Path) -> AbstractContextManager[sqlite3.Connection]:
    # A literal #, ? or percent escape must not select a sibling or consume mode=ro.
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    return closing(sqlite3.connect(uri, uri=True))
