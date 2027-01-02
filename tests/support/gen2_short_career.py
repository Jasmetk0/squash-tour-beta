"""Fixtures: a short real career with closed matches, opened in this process."""

import json
import os
import sqlite3
from contextlib import closing

import pytest

from beta_engine.experiment_gen2 import archive_workers, runtime_l5
from beta_engine.experiment_gen2.l5store import L5Store


@pytest.fixture(scope="module")
def path(tmp_path_factory):
    """A short real career with closed matches."""
    from tools.make_gen2_recovery_depth import generate

    folder, before = tmp_path_factory.mktemp("closed") / "career", dict(os.environ)
    try:
        generate(folder, last=12)
    finally:
        os.environ.clear()
        os.environ.update(before)
    return folder / "source.sqlite"


@pytest.fixture
def career(path, monkeypatch):
    for name in ("G2_L5", "G2_INCR", "G2_K27"):
        monkeypatch.setenv(name, "1")
    with closing(sqlite3.connect(path)) as db:
        (header,) = db.execute("SELECT header FROM l5_revisions ORDER BY sequence DESC LIMIT 1").fetchone()
    header = json.loads(header)
    with (closing(L5Store(path, run_id=header["run_id"])) as store,
          closing(runtime_l5.L5Runtime.open(store, header["run_id"], header["branch_id"])) as rt):
        yield rt


def archive_of(rt):
    """What a read-only child knows of an opened career."""
    return archive_workers._Archive(rt.store.path, rt.run_id, rt.branch_id, rt.store.file_identity)
