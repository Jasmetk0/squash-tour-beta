"""Recovery with and without room for archive readers, each proved on any computer.

test_recovery_career.py needs a helper process for ``load`` and so depends on the
free processors and memory of the moment. Here both answers are fixed: with room
a child must really finish work, without room the refusal must be recorded and
nothing may start. Restores, Forks, damage and restarts end in the same state as
without readers.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

import pytest

ROOM = {"cpus": 4, "free_mib": 8192}
CASES = {
    "one-processor": {"cpus": 1, "free_mib": 8192},
    "little-memory": {"cpus": 4, "free_mib": 2200},
}


@pytest.mark.parametrize("cpus,free_mib,others,limit,expected", [
    (4, 16384, 0, None, 3), (4, 8192, 0, None, 3), (2, 8192, 0, None, 1), (1, 8192, 0, None, 0),
    (4, 3327, 0, None, 0), (4, 3328, 0, None, 1), (4, 4607, 0, None, 2), (4, 4608, 0, None, 3), (4, None, 0, None, 0),
    (4, 8192, 1, None, 0),
    (4, 8192, 0, "1", 0), (4, 8192, 0, "2", 1), (4, 8192, 0, "unknown", 0),
])
def test_readers_start_only_with_room_beside_the_loading_process(monkeypatch, cpus, free_mib, others, limit, expected):
    from beta_engine.experiment_gen2 import inspection_budget, load_readers

    monkeypatch.setattr(inspection_budget, "_cpu_budget", lambda: cpus)
    monkeypatch.setattr(inspection_budget, "_available", lambda: None if free_mib is None else free_mib * 2**20)
    monkeypatch.setattr(inspection_budget, "_stalled", False)
    monkeypatch.setattr(load_readers, "held_mib", lambda: 256)
    monkeypatch.setattr(load_readers, "other_helpers", lambda: [object()] * others)
    monkeypatch.delenv("SQUASH_GEN2_MAX_READERS", raising=False)
    if limit is not None:
        monkeypatch.setenv("SQUASH_GEN2_MAX_READERS", limit)
    assert load_readers._children() == expected


def _exercise(source, work, *, readers, room):
    from beta_engine.experiment_gen2 import archive_workers
    from tests.experiment_gen2.test_recovery_career import exercise
    from tests.support.recovery_readers import capacity, observe

    work.mkdir()
    switches = {"SQUASH_GEN2_ARCHIVE_FACTS": "1", "SQUASH_GEN2_FINALS_DIRECT_EVENTS": "0",
                "SQUASH_GEN2_VERIFIED_HEADS": "0", "SQUASH_GEN2_ARCHIVE_READERS": "load" if readers else "0"}
    with (patch.dict(os.environ, switches), patch.object(archive_workers, "MIN_EVENTS", 1),
          capacity(**room), observe() as seen):
        os.environ.pop("SQUASH_GEN2_MAX_READERS", None)
        result = exercise(source, work)
    return result, seen


def main():
    from tools.make_gen2_recovery_depth import generate

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        generate(work / "career", last=62)
        source = work / "career/62.sqlite"
        serial, seen = _exercise(source, work / "serial", readers=False, room=ROOM)
        assert seen.attempts and not seen.decisions and not seen.pools
        report = {"serial": seen.summary()}

        parallel, seen = _exercise(source, work / "room", readers=True, room=ROOM)
        report["room"] = seen.summary()
        assert parallel == serial
        assert seen.pools == len(seen.decisions) > 0 and set(seen.granted) <= {1, 2, 3}
        assert seen.child_answers > 0 and seen.left_alive == 0

        for name, room in CASES.items():
            refused, seen = _exercise(source, work / name, readers=True, room=room)
            report[name] = seen.summary()
            assert refused == serial
            assert seen.decisions and set(seen.granted) == {0}
            assert seen.pools == seen.child_answers == seen.left_alive == 0
    print(json.dumps(report, sort_keys=True))


@pytest.mark.smoke
def test_recovery_is_the_same_with_and_without_room_for_readers():
    subprocess.run([sys.executable, "-m", "tests.experiment_gen2.test_gen2_recovery_reader_capacity"], check=True)


if __name__ == "__main__":
    main()
