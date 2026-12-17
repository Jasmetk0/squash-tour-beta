"""Isolate reference restores, detached web sessions and the pinned regular-season replay.

Only disposable reference runs belong in RUNNER_TEMP. Keep these directories private.
The runner never uploads archives, SQLite databases, manifests, or browser profiles.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from tools.phase5_fax_inputs import PRIVATE, read
from tools.phase6_play import session


def _cli(*args):
    task = subprocess.run([sys.executable, "-m", "tools.phase6_checkpoint", *map(str, args)],
                          check=True, stdout=subprocess.PIPE, text=True)
    return json.loads(task.stdout.splitlines()[-1])


def _pin(label):
    if label == "prestart":
        row = read("check")["revisions"][-1]
        return PRIVATE / "fresh.db", row["id"], row["payload_sha256"], ["--native"]
    saved = read("seal")
    row = saved["history"][-1]
    expected = {"W2-open": 1, "W13": 13, "W26": 26, "W39": 39, "W52": 52,
                "before-finals": 60, "after-finals": 60, "S2-W2": 62}[label]
    assert saved["through"] == expected
    if label in ("before-finals", "after-finals"):
        assert saved["commands"] == (722 if label == "before-finals" else 728)
    assert row["id"] == saved["state"]["head"] and row["root"] == saved["state"]["root"]
    from tools.phase5_fax_chain import DB
    return DB, row["id"], row["root"], []


def checkpoint(label):
    spec = read("inputs")
    assert spec["sha"] == os.environ["GITHUB_SHA"]
    source, head, root, extra = _pin(label)
    archive = PRIVATE / ("archive-" + label)
    receipt = _cli("create", source, archive, "--run", spec["run"], "--branch", spec["branch"],
                   "--saved-head", head, "--root", root, *extra)
    with (PRIVATE / ("receipt-" + label + ".json")).open("x") as stream:
        json.dump(receipt, stream)
    target = PRIVATE / ("restored-" + label + ".db")
    restored = _cli("restore", archive, target, "--manifest-sha256", receipt["manifest_sha256"])
    assert restored["saved_head"] == head and restored["root"] == root
    info = json.loads((archive / "manifest.json").read_bytes())
    print("PHASE6_RESTORED", label, head, root, info["database"], receipt["manifest_sha256"], flush=True)
    if label not in ("prestart", "before-finals"):
        # Advance on the independent restore only after verifying its manifest.
        # Keep the older live file untouched. Run a fresh Python process next.
        pointer = PRIVATE / "current-restore"
        tmp = PRIVATE / "new-restore"
        tmp.write_text(label, encoding="ascii")
        tmp.replace(pointer)


def browser():
    spec = read("inputs")
    db = PRIVATE / "restored-before-finals.db"
    run, branch = spec["run"], spec["branch"]
    head = read("through-60")["history"][-1]["id"]
    first = session(db, run, branch, ["resolve-live-entry"], "selection", head, overlap=True)
    report = json.loads((PRIVATE / "selection.json").read_bytes())
    assert report["initial"]["week"] == 61 and report["initial"]["season"] == 1
    assert report["actions"][0]["finals_participants"] == 8
    actions = ["adopt-saved-draw", "next-slot+", "next-slot+", "next-slot", "confirm-result", "season-transition"]
    session(db, run, branch, actions, "after-restart", first, light=True, verify_final=True)
    end = json.loads((PRIVATE / "after-restart.json").read_bytes())["final"]
    assert end["week"] == 1 and end["season"] == 2 and end["saved"]
    print("PHASE6_BROWSER_FINALS", json.dumps(end))


def compare():
    history = read("seal")["history"]
    native = read("verify")["revisions"]
    archived = json.loads(Path("docs/diagnostics/gen2_phase6/reference.json").read_bytes())
    issued = [[row["id"], row["payload_sha256"]] for row in native]
    ledger = [[row["id"], row["root"], len(row["commands"])] for row in history]
    commands = "".join(step for row in history for step in row["commands"])
    digest = hashlib.sha256(commands.encode("ascii")).hexdigest()
    outcome = {"native": issued == archived["native_revisions"], "ledger": ledger == archived["ledger"],
               "commands": digest == archived["command_digests_joined_sha256"]}
    print("PHASE6_ARCHIVE_COMPARISON", json.dumps(outcome))
    assert all(outcome.values()), "Investigate the first differing input, revision or command"


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2 or not PRIVATE.resolve().is_relative_to(Path(os.environ["RUNNER_TEMP"]).resolve()):
        raise RuntimeError("Use a fresh private reference directory with assertions enabled")
    task = sys.argv[1]
    if task == "browser":
        browser()
    elif task == "compare":
        compare()
    else:
        checkpoint(task)
