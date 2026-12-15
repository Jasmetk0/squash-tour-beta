"""Inject faults only into the cache-filling read of a disposable SQLite backup."""
import json
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from tests.support.followup_week_two import WeekTwoReceipt, WeekTwoSeed


def compare(folder, guarded):
    source, alternate = folder / "source.db", folder / "alternate.db"
    with closing(sqlite3.connect(source)) as db:
        db.executescript("CREATE TABLE sample AS SELECT zeroblob(16384) AS data; PRAGMA user_version=7;")
    receipt = WeekTwoReceipt("opening", "w2", "{}", "{}")
    reference = WeekTwoSeed.capture(source, receipt)
    reference.clone(alternate)
    with closing(sqlite3.connect(alternate)) as db:
        db.execute("PRAGMA user_version=122")
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
    original = Path.read_bytes
    samples = {
        "control": reference.image,
        "interrupted": None,
        "missing_page": reference.image[:-4096],
        "header_damage": b"X" + reference.image[1:],
        "different_valid_sqlite": alternate.read_bytes(),
        "mutable_image": bytearray(reference.image),
    }
    out = {}
    for case, image in samples.items():
        seen = []

        def read(path, substitute=image, seen=seen):
            if path.name != "backup.db":
                return original(path)
            seen.append(path)
            if substitute is None:
                raise InterruptedError("interrupted readback")
            return substitute

        try:
            with patch.object(Path, "read_bytes", read):
                seed = WeekTwoSeed.capture(source, receipt)
        except (AssertionError, InterruptedError) as error:
            out[case] = {"accepted": False, "reason": str(error)}
        else:
            target = folder / f"{case}.db"
            seed.clone(target)
            try:
                with closing(sqlite3.connect(target)) as db:
                    valid = db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
                    version = db.execute("PRAGMA user_version").fetchone()[0]
            except sqlite3.DatabaseError:
                valid, version = False, None
            out[case] = {"accepted": True, "quick_check_ok": valid, "user_version": version}
        assert len(seen) == 1 and not seen[0].parent.exists()
        assert WeekTwoSeed.capture(source, receipt) == reference
        assert out[case]["accepted"] == (case == "control" if guarded else case != "interrupted")
    return out


if __name__ == "__main__":
    assert sys.argv[1:] in (["initial"], ["final"])
    with tempfile.TemporaryDirectory() as work:
        result = compare(Path(work), sys.argv[1] == "final")
    print(json.dumps({"commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                      "sqlite": sqlite3.sqlite_version, "readback": result}, sort_keys=True))
