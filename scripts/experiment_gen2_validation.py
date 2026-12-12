"""EXPERIMENT — DO NOT MERGE. Reuse #2114's unmodified G processes for G/H/H/G."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from experiment_gen2_restart import comparable, invoke
from experiment_gen2_restart_profile import PLANS, head
from experiment_gen2_slot_matrix import ROOT, emit, file_sha
from experiment_gen2_validation_profile import FLAGS


def attempt(plan, db, reference, label, proof, record, env):
    # Both use the G reader in the old child. Only the new environment flag
    # toggles H, just as on the separate profiles that assert the actual switch.
    options = {"plan": plan, "db": str(db), "reference": reference, "arm": "G", "label": label,
               "proof": proof, "record": record}
    start = time.perf_counter()
    first = invoke(env, **options, saved=None)
    assert not Path(str(db) + "-wal").exists()
    following = invoke(env, **options, saved=first["saved"])
    return {"label": label, "first": first, "next": following,
            "through_restart": following["open"]["opened_at"] - start}


def series(args):
    pin = head()
    sha = file_sha(args.db)
    archive = ROOT / "docs" / "diagnostics" / "experiment_gen2_restart_decode" / f"{args.plan}.jsonl"
    baseline, _, _, _, proof_g = [json.loads(line) for line in archive.read_text().splitlines()[:5]]
    assert baseline["sha"] == sha and proof_g["label"] == "0-2G" and proof_g["op"] == "verified"
    child_sha = file_sha(ROOT / "scripts" / "experiment_gen2_restart.py")
    assert baseline["script"] == child_sha
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "BETA_ENGINE_"))}
    env.update(FLAGS, PYTHONPATH=os.pathsep.join(map(str, (ROOT / "src", ROOT / "scripts", ROOT))))
    emit("input", pin=pin, sha=sha, plan=args.plan, repeats=args.repeats, flags=FLAGS, prior=file_sha(archive),
         script=file_sha(Path(__file__)), child=child_sha)
    with tempfile.TemporaryDirectory() as reference:
        for i in range(args.repeats + 1):
            proof = i == 0
            for j, arm in enumerate("GH" if proof else "GHHG", 1):
                label = f"{i}-{j}{arm}"
                assert head() == pin
                subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", "src", "scripts", "tests"],
                               cwd=ROOT, check=True)
                env["G2_CP_RANKING"] = "1" if arm == "H" else "0"
                emit("start", label=label, G2_CP_RANKING=env["G2_CP_RANKING"], utc=time.strftime("%FT%TZ", time.gmtime()))
                with tempfile.TemporaryDirectory() as folder:
                    db = shutil.copyfile(args.db, Path(folder) / "copy.sqlite")
                    assert file_sha(db) == sha
                    trial = attempt(args.plan, db, reference, label, proof, proof and j == 1, env)
                for k, (a, b) in enumerate(zip(comparable(proof_g, proof), comparable(trial, proof), strict=True)):
                    if a != b:
                        emit("mismatch", **trial, index=k)
                        raise AssertionError(("First difference from #2114 G", label, k, a, b))
                emit("verified", **trial)
    assert file_sha(args.db) == sha


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", choices=PLANS)
    parser.add_argument("db", type=Path)
    parser.add_argument("--repeats", type=int, default=3, help="G/H/H/G blocks after the proof pair")
    args = parser.parse_args()
    if not __debug__ or args.repeats < 0 or Path(str(args.db) + "-wal").exists():
        parser.error("Use assertions, a nonnegative block count and a checkpointed file")
    series(args)
