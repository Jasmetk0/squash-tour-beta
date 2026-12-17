"""Compare narrow Saved Entry projections on two disposable copies of one synthetic checkpoint.

Example: python scripts/benchmark_gen2_portfolio_receipt_reads.py synthetic.sqlite
  --baseline <trusted-local-revision> --sha256 <file-sha> --head <saved-id> --root <root-hash>
No play, save, transition, hosted run, or source write is performed.
"""

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tarfile
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter


def metadata(database):
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        run, = db.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()
        (branch, head, root), = db.execute("SELECT branch_id,head_revision_id,head_root FROM l5_branches")
    return run, branch, head, root


def require_empty_wal(database):
    # A previous read-only process can leave an empty WAL and an SHM index.
    # Neither contains committed database frames and neither is opened here.
    wal = Path(str(database) + "-wal")
    if wal.exists() and wal.stat().st_size:
        raise ValueError("Use a retained checkpoint with no WAL frames to copy")

def source_sha(database):
    with database.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def measure(source, copy, identity):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2 import native_entry_portfolio
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    shutil.copyfile(source, copy)
    run, branch, head, root = identity
    with (
        closing(L5Store(copy, run_id=run)) as store,
        closing(L5Runtime.open(store, run, branch, recover=False)) as runtime,
        runtime._step_scope(),
    ):
        if (runtime.head_id, runtime.head_root) != (head, root):
            raise ValueError("The inspected synthetic Saved revision differs")
        original = runtime.history_receipt
        calls = Counter()

        def receipt(command_id):
            calls[command_id] += 1
            return original(command_id)

        runtime.history_receipt = receipt
        before = store.counters.as_dict()
        start = perf_counter()
        output = {"public": native_entry_portfolio.public_inspection(runtime),
                  "attention": native_entry_portfolio.admin_commitment_attention(runtime)}
        wall_s = perf_counter() - start
        after = store.counters.as_dict()
        counts = {key: after[key] - before[key] for key in after}
        if counts["blobs_written"] or counts["bytes_written"]:
            raise ValueError("Projection benchmark unexpectedly wrote ledger data")
        return {
            "output_sha256": canonical_hash(output), "editions": len(output["public"]["edition_lists"]),
            "head": head, "root": root, "wall_s": wall_s, "counters": counts,
            "history_calls": sum(calls.values()), "draw_history_calls": sum(value for key,value in calls.items()
                                                                          if key.startswith("native-portfolio:draw:")),
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    for name in ("--baseline", "--sha256", "--head", "--root"):
        parser.add_argument(name, required=True)
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    require_empty_wal(args.database)
    identity = metadata(args.database)
    if source_sha(args.database) != args.sha256 or identity[2:] != (args.head, args.root):
        raise ValueError("Unexpected retained synthetic input")
    if args.worker:
        print(json.dumps(measure(args.database, args.worker, identity), sort_keys=True))
        return
    repo = Path(__file__).resolve().parents[1]
    rev = subprocess.check_output(["git", "rev-parse", "--verify", "--end-of-options", args.baseline + "^{commit}"], text=True).strip()
    candidate_rev = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "src"], cwd=repo, check=True)

    def invoke(tree, destination):
        command = [
            sys.executable, str(Path(__file__).resolve()), str(args.database.resolve()), "--baseline", rev,
            "--sha256", args.sha256, "--head", args.head, "--root", args.root, "--worker", str(destination),
        ]
        return json.loads(subprocess.check_output(command, cwd=tree, text=True, env={
            **os.environ, "PYTHONPATH": str(tree / "src"), "PYTHONDONTWRITEBYTECODE": "1",
        }))

    with TemporaryDirectory(prefix="gen2-portfolio-reads-") as directory:
        path = Path(directory)
        base = path / "baseline"
        base.mkdir()
        archive = path / "source.tar"
        with archive.open("wb") as file:
            subprocess.run(["git", "archive", rev, "src"], cwd=repo, stdout=file, check=True)
        with tarfile.open(archive, "r") as contents:
            contents.extractall(base, filter="data")
        old = invoke(base, path / "baseline.sqlite")
        new = invoke(repo, path / "candidate.sqlite")
    require_empty_wal(args.database)
    if old["output_sha256"] != new["output_sha256"] or source_sha(args.database) != args.sha256:
        raise ValueError("The public output or retained input changed")
    print(json.dumps({"baseline": old, "candidate": new, "baseline_commit": rev, "candidate_commit": candidate_rev,
                      "source_unchanged": True, "scope": "public inspection and local commitment attention"}, sort_keys=True))


if __name__ == "__main__":
    main()
