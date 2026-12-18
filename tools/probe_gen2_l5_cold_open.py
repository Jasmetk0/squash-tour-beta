"""Fresh-process read-only cold Gen II HEAD timing on a sealed, pinned fixture.

This exercises normal L5 HEAD decoding and strict ownership verification. It
does not benchmark HTTP, the writer, database fsync, or full anchor-free replay.
Run equivalent trees sequentially in ABBA/BAAB order. Only benchmark a test copy.
"""

import argparse
import cProfile
import hashlib
import json
import platform
import resource
import shutil
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from beta_engine.experiment_gen2.internal import configure_internal_runtime


def _digest(path):
    if any(
        (sidecar := path.with_name(path.name + suffix)).exists() or sidecar.is_symlink()
        for suffix in ("-wal", "-shm", "-journal")
    ):
        raise ValueError("A sealed fixture must not have live SQLite sidecars")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def probe(args):
    configure_internal_runtime()
    from beta_engine.experiment_gen2.ledger import u_text
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    source = args.database.resolve(strict=True)
    if _digest(source) != args.sha256:
        raise ValueError("Pinned fixture SHA-256 differs")
    with TemporaryDirectory(prefix="gen2-cold-open-") as work:
        path = Path(work) / "probe.sqlite"
        shutil.copyfile(source, path)
        if _digest(path) != args.sha256:
            raise ValueError("Disposable fixture SHA-256 differs")
        stat = path.stat()
        # Do not open the primary input in SQLite. Metadata/setup isn't timed;
        # imports inside the ordinary reader are part of the cold operation.
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as meta_db:
            if meta_db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0]:
                raise ValueError("Probe fixture must have a clean Draft")
            count = meta_db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone()[0]
        profiler = cProfile.Profile()
        started = time.perf_counter()
        cpu0 = time.process_time()
        if args.profile:
            profiler.enable()
        with (
            closing(
                L5Store.inspection_reader(
                    str(path), args.run, (stat.st_dev, stat.st_ino)
                )
            ) as store,
            closing(
                L5Runtime.open(store, args.run, args.branch, recover=False)
            ) as runtime,
        ):
            if (runtime.head_id, runtime.head_root) != (args.head, args.root):
                raise ValueError("Probe opened the wrong Saved branch head")
            result = {
                "head": runtime.head_id,
                "root": runtime.head_root,
                "checkpoint": runtime.cp_fp,
                "tour": runtime.tour_fingerprint,
                "state": hashlib.sha256(
                    u_text(runtime.state.model_dump(mode="json")).encode()
                ).hexdigest(),
                "players": len(runtime.cp.players),
                "revisions": count,
                "disk_bytes": stat.st_size,
                "wall_s": time.perf_counter() - started,
                "cpu_s": time.process_time() - cpu0,
                "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            }
        if args.profile:
            profiler.disable()
            profiler.dump_stats(str(args.profile))
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != args.sha256:
                raise ValueError("Read-only probe changed its disposable primary")
    if _digest(source) != args.sha256:
        raise ValueError("Immutable benchmark source changed")
    return {
        **result,
        "cpython": platform.python_version(),
        "system": platform.system(),
        "fixture_sha256": args.sha256,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    for option in ("sha256", "run", "branch", "head", "root"):
        parser.add_argument("--" + option, required=True)
    parser.add_argument(
        "--profile",
        type=Path,
        help="Local cProfile binary destination; do not time against an unprofiled arm",
    )
    print(json.dumps(probe(parser.parse_args()), sort_keys=True))


if __name__ == "__main__":
    main()
