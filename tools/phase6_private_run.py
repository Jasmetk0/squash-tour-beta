"""Local-only reference runner. Run from the trusted, pinned engine checkout.

This file can live outside the checkout. It never writes to the original archive
and never uploads a database. Keep the printed receipt digests separately.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


ENGINE = "60c378bf209b559c3809a7a6c0225aba5ee52089"
STOPS = {
    "prestart": ("create", "restart", "history", "check"),
    "W2-open": ("validate", "draw", "native", "joint", "play", "verify", "migrate"),
    "W13": ("2", "5", "13"),
    "W26": ("26",),
    "W39": ("39",),
    "W52": ("52",),
    "before-finals": ("59", "60"),
    "after-finals": ("select", "adopt", "play"),
    "S2-W2": ("transition", "continue", "reopen"),
}
NATIVE = (*STOPS["prestart"], *STOPS["W2-open"][:-1])
# Redirect only diagnostic evidence, keeping both the engine checkout and
# the seed generator unchanged. Each stage still starts a fresh interpreter.
DRIVER = """
import os, runpy, sys
from pathlib import Path
from tools import phase5_fax_inputs as source
source.PUBLIC = Path(os.environ["RUNNER_TEMP"]) / "proof"
module, stage = sys.argv[1:]
if module == "native":
    source.run(stage)
else:
    sys.argv = [module, stage]
    runpy.run_module(module, run_name="__main__")
"""


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular reference file")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def identity():
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if head != ENGINE or subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=normal"]):
        raise ValueError(f"Run in a clean checkout of {ENGINE}")
    return head


def inventory(folder):
    files = {}
    for item in sorted(folder.rglob("*")):
        if item.is_symlink():
            raise ValueError("No symbolic links in diagnostic evidence")
        if not item.is_dir():
            files[item.relative_to(folder).as_posix()] = digest(item)
    return files


def copy_proofs(origin, dest, label):
    shutil.copytree(origin / "proof", dest / "proof", symlinks=True)
    if label == "prestart":
        native = origin / "fax-phase5"
        target = dest / "fax-phase5"
        target.mkdir(exist_ok=True)
        for name in ("population", "points", "reopened", "history", "reopened_history",
                     "fax-test-points-v1"):
            path = native / (name + ".json")
            if path.exists():
                digest(path)
                shutil.copyfile(path, target / path.name)
        shutil.copytree(native / "world-packages", target / "world-packages", symlinks=True)


def seal(work, label):
    native = work / "fax-phase5"
    branch = native / ("archive-" + label)
    receipt = json.loads((native / ("receipt-" + label + ".json")).read_bytes())
    if receipt["manifest_sha256"] != digest(branch / "manifest.json"):
        raise ValueError("Receipt does not name this checkpoint")
    bundle = work / ("resume-" + label)
    bundle.mkdir()
    evidence = bundle / "evidence"
    copy_proofs(work, evidence, label)
    proof = dict(engine=ENGINE, label=label, manifest_sha256=receipt["manifest_sha256"],
                 files=inventory(evidence))
    path = bundle / "receipt.json"
    with path.open("x", encoding="utf-8") as output:
        json.dump(proof, output, sort_keys=True, indent=2)
        output.flush()
        os.fsync(output.fileno())
    print("RESUME_RECEIPT", label, digest(path), "MANIFEST", proof["manifest_sha256"], flush=True)


def restore(work, env, bundle, receipt_sha):
    path = bundle / "receipt.json"
    if digest(path) != receipt_sha:
        raise ValueError("Incorrect independent resume receipt")
    proof = json.loads(path.read_bytes())
    label = proof["label"]
    if label not in STOPS or proof["engine"] != ENGINE or bundle.name != "resume-" + label:
        raise ValueError("Different engine or checkpoint label")
    evidence = bundle / "evidence"
    if evidence.is_symlink() or proof["files"] != inventory(evidence):
        raise ValueError("Changed diagnostic evidence")
    previous = bundle.parent / "fax-phase5" / ("archive-" + label)
    native = work / "fax-phase5"
    native.mkdir()
    db = native / ("restored-prestart.db" if label == "prestart" else "phase5.db")
    subprocess.run([sys.executable, "-m", "tools.phase6_checkpoint", "restore", str(previous), str(db),
                    "--manifest-sha256", proof["manifest_sha256"]], env=env, check=True)
    copy_proofs(evidence, work, label)
    if inventory(work / "proof") != inventory(evidence / "proof"):
        raise ValueError("Incomplete diagnostic proof copy")
    print("RESUMED", label, db, flush=True)
    return label


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, help="New private directory outside the checkout")
    parser.add_argument("--until", choices=STOPS, required=True)
    parser.add_argument("--resume", type=Path, help="Trusted resume-LABEL directory")
    parser.add_argument("--receipt-sha256")
    parser.add_argument("--audit", action="store_true", help="Full independent replay and original comparison at S2 W2")
    args = parser.parse_args()
    if bool(args.resume) != bool(args.receipt_sha256) or not __debug__:
        parser.error("Use assertions and provide both the resume directory and its trusted digest")
    if args.audit and args.until != "S2-W2":
        parser.error("Full archival comparison requires S2 W2")
    work = args.work.resolve()
    if work.is_relative_to(Path.cwd().resolve()) or os.path.lexists(args.work):
        parser.error("Use a new private directory outside the checkout")
    env = dict(os.environ, GITHUB_SHA=identity(), PYTHONHASHSEED="0", PYTHONPATH=os.pathsep.join(("src", ".")),
               BETA_ENGINE_MATCH_WORKERS="0", RUNNER_TEMP=str(work), SQUASH_GEN2_CPP_CANONICAL="off")
    os.umask(0o077)
    work.mkdir(mode=0o700)

    def invoke(module, stage, mode="off"):
        subprocess.run([sys.executable, "-u", "-c", DRIVER, module, stage],
                       env=dict(env, SQUASH_GEN2_CPP_CANONICAL=mode), check=True)

    steps = list(STOPS)
    start = 0
    if args.resume:
        boundary = restore(work, env, args.resume.resolve(strict=True), args.receipt_sha256)
        start = steps.index(boundary) + 1
        if start > steps.index(args.until) + 1:
            parser.error("Cannot resume to an earlier date")
    for label in steps[start:steps.index(args.until)+1]:
        for stage in STOPS[label]:
            mode = "verify" if stage in ("2", "5") else "on" if stage.isdigit() else "off"
            invoke("native" if stage in NATIVE else "tools.phase5_fax_chain", stage, mode)
        invoke("tools.phase6_reference", label)
        seal(work, label)
    if args.audit:
        invoke("tools.phase5_fax_chain", "audit")
        invoke("tools.phase6_reference", "compare")


if __name__ == "__main__":
    main()
