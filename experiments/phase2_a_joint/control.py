"""One side of a real two-engine Full transfer without planned cohorts."""

import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.experiment_gen2.test_gen2_intake_controls import (
    V2,
    V2_ROOTS,
    V3,
    _reopen,
    _save,
)

from transfer import export, portable, snapshot


def stored_state(path):
    # Staging uses DELETE. A normal L5 writer opens the imported copy in WAL.
    # Only journal-mode bytes and SQLite's corresponding change counters may vary.
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        dump = tuple(db.iterdump())
    raw = path.read_bytes()
    assert raw[18:20] in (b"\x01\x01", b"\x02\x02")
    assert raw[24:28] == raw[92:96]
    return dump, raw[:18], raw[20:24], raw[28:92], raw[96:]


def create_control(folder, clock, mode):
    folder.mkdir()
    owner = _save(folder / "study.sqlite", mode, clock)
    if mode == V2:
        assert owner["opening"][1] == V2_ROOTS[clock.weeks_per_year]
    owner["digest"] = export(folder, "full")
    (folder / "control.json").write_text(json.dumps(owner))


def consume_control(folder, output, mode):
    before = snapshot(folder)
    owner = json.loads((folder / "control.json").read_text())
    archive = folder / "full.zip"
    assert portable.validate_archive_file(archive)["archive_digest"] == owner["digest"]
    receipt = portable.import_standalone_archive(archive, output, expected_archive_digest=owner["digest"])
    assert receipt["run_id"] == owner["run"] and receipt["restored_branch_ids"] == [owner["branch"]]
    state = stored_state(output)
    _reopen(output, mode, owner)
    assert stored_state(output) == state and snapshot(folder) == before
    print(folder.name, "unchanged Full + Replay", owner["opening"][1], owner["w2"], flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    op, directory = sys.argv[1:]
    root = Path(directory)
    if op == "create":
        root.mkdir()
    elif op != "consume":
        raise SystemExit("Use verify.sh")
    for width, offset in ((52, 1), (61, 37)):
        for rng in (V2, V3):
            case = root / f"{width}-{rng}"
            if op == "create":
                create_control(case, RunCalendar(width, offset, 2030, 2), rng)
            else:
                consume_control(case, root / (case.name + ".sqlite"), rng)
