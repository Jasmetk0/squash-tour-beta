"""Paired low-volume internal Admin measurements, with independent server processes."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import statistics
import subprocess
import sys
import time

from tests.api.test_gen2_internal import TOUR, call, command, invoke, serve


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def exercise(folder, label, expected):
    source = folder / "base.sqlite"
    target = folder / f"{label}.sqlite"
    assert not Path(str(source) + "-wal").exists()
    shutil.copyfile(source, target)
    assert file_hash(target) == expected
    from beta_engine.experiment_gen2.native_encoding import _load as load_writer
    assert load_writer()(True) == b"true"
    if label.endswith("F"):
        from beta_engine.experiment_gen2.native_sampling import _load as load_sampler
        assert load_sampler()(bytes(112)) is None
    samples = {}

    def timed(name, *args):
        start = time.perf_counter()
        response = call(*args)
        samples[name] = time.perf_counter() - start
        return response

    options = ("--run", "run", "--branch", "branch")
    start = time.perf_counter()
    with serve(target, *options) as (base, health):
        assert health["engine"] == "gen2"
        initial = timed("get", "GET", base + TOUR, 200)
        samples["startup_get"] = time.perf_counter() - start
        assert initial["saved"] and len(initial["players"]) == 8
        cmd = command(initial, "next-slot", name="paired-first")
        preview = timed("preview", "POST", base + TOUR + "/preview", 200, cmd)
        request = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                   "explicit_confirmation": True}
        result = timed("execute", "POST", base + TOUR + "/execute", 201, request)
        assert result["impact"]["selected_match_ids"]
        live = timed("draft_get", "GET", base + TOUR, 200)
        assert not live["saved"]
        receipt = timed("save", "POST", base + TOUR + "/save", 201, {
            "expected_draft_version": live["draft_version"],
            "expected_calendar_tour_fingerprint": live["tour_fingerprint"],
        })
        head = receipt["saved_revision"]
        assert head["parent_revision_id"] == initial["saved_head_revision_id"]
        assert receipt["working_draft"]["base_saved_revision_id"] == head["revision_id"]
    start = time.perf_counter()
    with serve(target, *options) as (base, health):
        saved = timed("saved_get", "GET", base + TOUR, 200)
        samples["restart_get"] = time.perf_counter() - start
        assert health["engine"] == "gen2" and saved["saved"]
        assert saved["saved_head_revision_id"] == head["revision_id"]
        assert saved["checkpoint_fingerprint"] == live["checkpoint_fingerprint"]
        assert call("POST", base + TOUR + "/execute", 201, request) == result
    start = time.perf_counter()
    replay = subprocess.run(invoke("audit", target, *options), text=True, capture_output=True,
                            timeout=120, check=True)
    samples["replay_process"] = time.perf_counter() - start
    report = json.loads(replay.stdout)
    assert report["revisions"] == report["steps"] == 1
    assert report["anchor"] == "not-used" and report["head"] == head["revision_id"]
    with closing(sqlite3.connect(target.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        stored = db.execute("SELECT head_revision_id, head_root FROM l5_branches WHERE branch_id='branch'")
        assert stored.fetchall() == [(head["revision_id"], head["content_hash"])]
    # HTTP Save creates a fresh UUID. Check its own head per trial, compare
    # the deterministic contract only across trials, without rewriting receipts.
    contract = digest([initial, cmd, preview, result, live, saved["checkpoint_fingerprint"]])
    return dict(label=label, input=expected, contract=contract, times=samples,
                root=head["content_hash"], matches=len(result["impact"]["selected_match_ids"]))


def driver(folder):
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _migrate

    folder.mkdir()
    source = _migrate(folder)
    original = file_hash(source)
    rows = []
    for pos, arm in enumerate("DFFD", 1):
        tree = Path.cwd().parent / ("control" if arm == "D" else "candidate")
        env = dict(os.environ, SQUASH_GEN2_CPP_CANONICAL="on", SQUASH_GEN2_SERIAL_RESULT_BYTES="1",
                   SQUASH_GEN2_CPP_SEGMENT_DRAWS="on" if arm == "F" else "off")
        run = subprocess.run([sys.executable, "-s", str(Path(__file__).resolve()), str(folder),
                              str(pos) + arm, original], env=env, cwd=tree, text=True,
                             stdout=subprocess.PIPE, timeout=180, check=True)
        row = json.loads(run.stdout.splitlines()[-1])
        print("HTTP_SAMPLE", json.dumps(row), flush=True)
        if rows and rows[0]["contract"] != row["contract"]:
            raise RuntimeError("Pre-Save evidence or recovered checkpoint changed")
        rows.append(row)
    assert file_hash(source) == original
    for key in rows[0]["times"]:
        mean = [statistics.mean(r["times"][key] for r in rows if r["label"].endswith(arm)) for arm in "DF"]
        print("HTTP_MEAN", key, *mean)
    print("HTTP_VERIFIED", original, rows[0]["contract"])


if __name__ == "__main__":
    if len(sys.argv) == 2:
        driver(Path(sys.argv[1]).resolve())
    else:
        print(json.dumps(exercise(Path(sys.argv[1]), *sys.argv[2:])))
