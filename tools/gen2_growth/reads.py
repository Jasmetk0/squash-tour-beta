"""Count what one cold open and one Restore of a closed career read back.

    SQUASH_GEN2_PROFILE=fast SQUASH_GEN2_MAX_READERS=1 SQUASH_GEN2_ARCHIVE_READERS=0 \
        python -m tools.gen2_growth.reads CAREER.sqlite [--restore REVISION] [--time-only]

A fresh process each time. Counts are exact and do not depend on the machine:
texts inflated, how many of them were different, their bytes, rows proven only by
the digest of their stored bytes, and SQL statements. Helper processes are
refused while counting, because their reads would be missing here. The
``--time-only`` run installs nothing and may use helpers. The career is copied
first when a Restore would write to it.

``--finals-batch K`` is a laboratory variant: past Finals are proven K at a time
instead of 4, so a short career shows how the number of batches acts. Nothing is
skipped, the root must stay the same.
"""

import argparse
import json
import os
import resource
import shutil
import sqlite3
import sys
import tempfile
import time
from collections import Counter
from contextlib import closing
from pathlib import Path

from tools.gen2_growth.census import kind_of


class Reads:
    def __init__(self):
        self.clear()

    def clear(self):
        self.log, self.proven, self.proven_bytes, self.statements = [], [], 0, 0

    def install(self):
        """Every inflated text passes ``_check_digest``, also one of the small directory memo."""
        from beta_engine.experiment_gen2 import archive_facts, l5store

        ArchiveFacts = archive_facts.ArchiveFacts
        check, prove, packed = l5store._check_digest, ArchiveFacts.prove_row, archive_facts.packed_digest

        def stored(body):
            self.proven_bytes += len(body)
            return packed(body)

        def checked(digest, raw):
            self.log.append((digest, kind_of(raw), len(raw)))
            return check(digest, raw)

        def proved(facts, store, digest):
            self.proven.append(digest)
            return prove(facts, store, digest)

        l5store._check_digest, ArchiveFacts.prove_row, archive_facts.packed_digest = checked, proved, stored

    def result(self):
        kinds, seen = {}, set()
        for digest, kind, size in self.log:
            row = kinds.setdefault(kind, Counter())
            row["reads"] += 1
            row["bytes"] += size
            if digest not in seen:
                seen.add(digest)
                row["different"] += 1
                row["different_bytes"] += size
        return {"kinds": {key: {"reads": 0, "bytes": 0, "different": 0, "different_bytes": 0, **value} for key, value in sorted(kinds.items())},
                "reads": len(self.log), "different": len(seen), "bytes": sum(row[2] for row in self.log),
                "rows_proven": len(self.proven), "rows_proven_stored_bytes": self.proven_bytes,
                "rows_proven_different": len(set(self.proven)),
                "statements": self.statements}


def _measured(reads, action):
    reads.clear()
    wall, cpu = time.perf_counter(), time.process_time()
    value = action()
    row = {"wall_s": round(time.perf_counter() - wall, 3), "cpu_s": round(time.process_time() - cpu, 3),
           "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss >> 10}
    return value, {**row, **(reads.result() if reads.log else {})}


def finals_batch(size):
    """The same function of the engine with another batch size, in this process only."""
    import inspect

    from beta_engine.experiment_gen2 import native_entry_portfolio as owner

    source = inspect.getsource(owner.verify_finals_reservation_presence)
    changed = source.replace("range(0, archived, 4)", f"range(0, archived, {size})").replace("start + 4,", f"start + {size},")
    if source.count("4") != 2 or "4" in changed:
        raise RuntimeError("The batch loop of the engine has changed")
    exec(compile(changed, owner.__file__, "exec"), vars(owner))


def batch_setups():
    """Time of the complete scan that each batch of past Finals makes before its own work."""
    from contextlib import contextmanager

    from beta_engine.experiment_gen2 import native_finals_admission as owner

    original, spent = owner._archive_batch, []

    @contextmanager
    def timed(rt, pilot, specs):
        wall, cpu = time.perf_counter(), time.process_time()
        with original(rt, pilot, specs) as archive:
            spent.append({"finals": len(specs), "wall_s": round(time.perf_counter() - wall, 3),
                          "cpu_s": round(time.process_time() - cpu, 3)})
            yield archive

    owner._archive_batch = timed
    return spent


def run(career, restore, counting, batch=None):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    if batch:
        finals_batch(batch)
    setups = batch_setups()
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    meta = json.loads(career.with_suffix(".meta.json").read_text())
    run_id, branch_id = meta["run_id"], meta["branch_id"]
    reads, rows = Reads(), {}
    if counting:
        reads.install()
    with closing(L5Store(career, run_id=run_id)) as store:
        if counting:
            def statement(_):
                reads.statements += 1

            store.db.set_trace_callback(statement)
        runtime, rows["open"] = _measured(reads, lambda: L5Runtime.open(store, run_id, branch_id))
        with closing(runtime) as rt:
            rows["open"].update(week=rt.state.week.ordinal, revision=rt.head_id, root=rt.head_root,
                                batch_setups=list(setups))
            _, rows["lineage"] = _measured(reads, rt.ancestors)
            _, rows["audit"] = _measured(reads, lambda: audit_checkpoint(store, run_id, rt.head_id, rt.head_root))
            if restore:
                done, rows["restore"] = _measured(reads, lambda: rt.restore(
                    restore, "rev-growth-restore", previous_viewer_branch_id=branch_id,
                    restored_viewer_branch_id=branch_id))
                rows["restore"].update(target=restore, root=done["root"])
    return rows


def before_finals(career):
    """The Saved revision that the last Finals admission of this career started from."""
    found = None
    with closing(sqlite3.connect(f"file:{career}?mode=ro&immutable=1", uri=True)) as db:
        import zlib

        for (raw,) in db.execute("SELECT header FROM l5_revisions ORDER BY sequence DESC"):
            header = json.loads(raw)
            if header["steps"]:
                body = db.execute("SELECT body FROM l5_blobs WHERE digest=?", (header["steps"][-1],)).fetchone()[0]
                if b'"finals-admission"' in zlib.decompress(body):
                    found = header["parent_revision_id"]
                    break
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("career", type=Path)
    parser.add_argument("--restore", help="Saved revision, or 'finals' for the one before the last Finals.")
    parser.add_argument("--time-only", action="store_true")
    parser.add_argument("--finals-batch", type=int, choices=(2, 3), help="Laboratory only.")
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    career = options.career.resolve()
    if not options.time_only and (os.environ.get("SQUASH_GEN2_MAX_READERS") != "1"
                                  or os.environ.get("SQUASH_GEN2_ARCHIVE_READERS") != "0"):
        parser.error("Counting needs SQUASH_GEN2_MAX_READERS=1 and SQUASH_GEN2_ARCHIVE_READERS=0")
    restore = before_finals(career) if options.restore == "finals" else options.restore
    with tempfile.TemporaryDirectory(prefix="gen2-growth-", dir=career.parent) as folder:
        copy = Path(folder) / "career.sqlite"
        shutil.copyfile(career, copy)
        shutil.copyfile(career.with_suffix(".meta.json"), copy.with_suffix(".meta.json"))
        rows = run(copy, restore, not options.time_only, options.finals_batch)
    result = {"schema": "gen2.growth.reads.v1", "counting": not options.time_only,
              "finals_batch": options.finals_batch or 4, "python": sys.version.split()[0],
              "switches": {key: value for key, value in sorted(os.environ.items())
                           if key.startswith("SQUASH_GEN2_") and key != "SQUASH_GEN2_PROFILE_SUPPLIED"}, **rows}
    text = json.dumps(result, indent=1, sort_keys=True)
    if options.output:
        options.output.write_text(text, encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()
