"""Small boundary checks for the explicit managed acceptance driver."""
from contextlib import closing
import sqlite3

import pytest

from tests.support.managed_w52_acceptance import _copy_stopped, _verify_page


def _read(path):
    with closing(sqlite3.connect(path)) as db:
        return db.execute("SELECT value FROM proof").fetchone()[0]


def test_stopped_backup_has_both_databases_and_preserves_input(tmp_path):
    root, copy = tmp_path.resolve() / "source", tmp_path.resolve() / "copy"
    relative = "runs/one/career.sqlite"
    (root / relative).parent.mkdir(parents=True)
    for path, number in ((root / "catalogue.sqlite", 2), (root / relative, 3)):
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE proof(value INTEGER)")
            db.execute("INSERT INTO proof VALUES (?)", (number,))
            db.commit()
    target = _copy_stopped(root, copy)
    assert target == copy / relative
    assert _read(copy / "catalogue.sqlite") == 2 and _read(target) == 3
    with closing(sqlite3.connect(target)) as db:
        db.execute("UPDATE proof SET value = 4")
        db.commit()
    assert _read(root / relative) == 3
    with pytest.raises(FileExistsError):
        _copy_stopped(root, copy)
    assert _read(target) == 4


def test_reopened_viewer_requires_exact_page_and_revision():
    week = {"season_index": 1, "week": 1}
    rows = [dict(player_id=str(i), points=40-i, rank=i) for i in range(1, 32)]
    saved = dict(run_id="run", branch_id="branch", saved_head_revision_id="head",
                 state=dict(rankings=[dict(week=week, rows=rows)]))
    page = dict(run_id="run", viewer_branch_id="branch", revision_id="head", ranking_week=week,
                offset=30, total_rows=31, next_offset=None, rows=rows[30:])
    _verify_page(page, saved, 30)
    for changed in (dict(revision_id="stale"), dict(viewer_branch_id="fork"), dict(total_rows=30),
                    dict(rows=[]), dict(rows=[dict(rows[30], points=11)]), dict(next_offset=60),
                    dict(ranking_week={"season_index": 0, "week": 1})):
        with pytest.raises(AssertionError):
            _verify_page({**page, **changed}, saved, 30)
