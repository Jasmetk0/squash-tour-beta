"""Path safety and isolation checks using private synthetic SQLite data."""

from __future__ import annotations

import argparse
import sqlite3
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from aligned import fresh_case, private_root

from scripts.profile_native_week_ab import file_sha, require, write


class InterruptedTrial(Exception):
    pass


def occupied(root):
    try:
        with fresh_case(root):
            raise AssertionError("Reused an occupied case")
    except FileExistsError:
        return True


def interrupted(root):
    try:
        with fresh_case(root) as case:
            with closing(sqlite3.connect(case / "trial.db")) as db:
                db.execute("CREATE TABLE state (id INTEGER PRIMARY KEY)")
                db.execute("INSERT INTO state VALUES (1)")
                db.commit()
                with ThreadPoolExecutor(max_workers=1) as pool:
                    require(pool.submit(occupied, root).result(), "Concurrent reuse")
                require(
                    db.execute("SELECT id FROM state").fetchall() == [(1,)], "Changed"
                )
            raise InterruptedTrial
    except InterruptedTrial:
        return case


def fresh_after_failure(root):
    first = interrupted(root)
    require(not first.exists(), "Leaked interrupted data")
    with fresh_case(root) as second:
        require(first == second, "Path changed")
        require(not list(second.iterdir()), "Reused prior data")
        with closing(sqlite3.connect(second / "trial.db")) as db:
            require(
                db.execute("SELECT * FROM sqlite_master").fetchall() == [], "Leaked SQL"
            )
    require(not first.exists(), "Leaked retry data")


def existing_data(root):
    case = root / "isolated"
    case.mkdir(mode=0o700)
    original = case / "sentinel"
    original.write_text("unchanged", encoding="utf-8")
    before = file_sha(original)
    require(occupied(root), "Existing path reused")
    require(file_sha(original) == before, "Changed sentinel")


def links(root):
    elsewhere = root / "other"
    elsewhere.mkdir(mode=0o700)
    alias = root / "isolated"
    alias.symlink_to(elsewhere, target_is_directory=True)
    require(occupied(root), "Reused linked data")
    require(alias.is_symlink() and not list(elsewhere.iterdir()), "Changed link")
    try:
        private_root(alias)
    except ValueError as exc:
        require("without links" in str(exc), "Wrong failure for symlink")
    else:
        raise AssertionError("Accepted linked root")


def check(root):
    private_root(root)
    results = {}
    for trial in (fresh_after_failure, existing_data, links):
        with tempfile.TemporaryDirectory(dir=root) as temp:
            trial(Path(temp))
        results[trial.__name__] = True
    write(root / "workspace-controls.json", results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    check(parser.parse_args().directory)
