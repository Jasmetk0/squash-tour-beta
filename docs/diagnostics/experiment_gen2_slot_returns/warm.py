"""EXPERIMENT — DO NOT MERGE. Supplementary paired warm-pool check, no ledger writes."""

import gc
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

from experiment_gen2_slot_returns import (
    ROOT,
    close,
    digest,
    driver,
    elapsed,
    emit,
    environment,
    file_sha,
    mark,
    state,
)

HERE = Path(__file__).resolve().parent
CODE = "0204a1223a40f356238dca708c7b4cf1b5cf2dba"


def repeat(db, arm):
    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from tests.api.test_calendar_tour_flow import command

    d = driver(SimpleNamespace(db=db, plan="late", arm=arm))
    cmd = command(d.rt.tour_view(), "next-slot", name="s1w6-slot-1")
    _, slot = d.rt.preview(CalendarTourCommand.model_validate(cmd))
    proof = json.loads((HERE / "late.jsonl").read_text().splitlines()[2])["records"]
    assert state(d.rt) == proof[0]["state"] and d.pool.observer is None
    wire = d.pool._slot_json(slot, slot.remaining)
    assert [len(wire.encode()), digest(wire)] == proof[1]["input"]
    del wire
    for i in range(4):
        gc.collect()
        before = dict(d.pool.stats)
        start = mark()
        successor, result = d.pool.accept_slot(d.rt.cp, slot)
        timing = elapsed(start, mark())
        stats = d.pool.stats
        assert stats["matches"] - before["matches"] == 64
        assert not stats["parent_fallback"] and not stats["restarts"]
        for key in ("input_transfer_bytes", "transfer_bytes"):
            assert stats[key] - before[key] == proof[3]["pool"][key]
        results = []
        for m in result.accepted:
            text = m.model_dump_json()
            results.append([m.match_id, len(text.encode()), digest(text)])
        assert results == proof[2]["results"] and state(d.rt) == proof[0]["state"]
        emit("warmup" if not i else "sample", arm=arm, index=i, timing=timing, stats=stats,
             results=digest(json.dumps(results)))
        del successor, result, m, text
    close(d)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    source = Path(sys.argv[1]).resolve()
    if len(sys.argv) > 2:
        repeat(source, sys.argv[2])
    else:
        sha = file_sha(source)
        assert not Path(str(source) + "-wal").exists()
        assert sha == json.loads((HERE / "late.jsonl").read_text().splitlines()[0])["sha"]
        emit("input", engine=CODE, sha=sha, script=file_sha(Path(__file__)))
        for arm in "DEED":
            subprocess.run(["git", "diff", "--exit-code", CODE, "--", "src", "scripts"], cwd=ROOT, check=True)
            with tempfile.TemporaryDirectory() as folder:
                db = shutil.copyfile(source, Path(folder) / "copy.sqlite")
                assert file_sha(db) == sha
                subprocess.run([sys.executable, __file__, str(db), arm], env=environment(arm), check=True)
        assert file_sha(source) == sha
