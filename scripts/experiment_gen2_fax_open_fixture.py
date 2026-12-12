"""Capture actual intermediate L5 Saves by executing the #2136 journal on a W14 copy."""

import argparse
import hashlib
import json
import shutil
import sqlite3
from pathlib import Path

from beta_engine.experiment_gen2.l5audit import lineage
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

REF = Path(__file__).resolve().parents[1] / "docs/diagnostics/experiment_gen2_fax_w21"
CUTS = {"w20": "start", "slot-7": "before-last", "confirm-027": "before-publish", "publish": "w21"}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare(source, end, folder):
    proof = json.loads((REF / "reports.json").read_text())
    for path, week in ((source, 14), (end, 21)):
        wal = path.with_name(path.name + "-wal")
        assert not wal.exists() or not wal.stat().st_size
        assert sha(path) == proof[f"w{week}_sqlite_sha256"]
    folder.mkdir(exist_ok=False)
    current = folder / "work.sqlite"
    recorded = folder / "journal.sqlite"
    shutil.copyfile(source, current)
    shutil.copyfile(end, recorded)
    store = L5Store(current)
    journal = L5Store(recorded)
    rt = L5Runtime.open(store, "run", "branch")
    reports = proof["reports"]
    keys = {reports[phase]["end"]["revision"]: label for phase, label in CUTS.items()}
    manifest = {}
    try:
        chain = lineage(journal, "run", "branch")
        start = chain.index((rt.head_id, rt.head_root))
        for rid, root in chain[start + 1 :]:
            header = journal.read_header("run", rid, root)
            for d in header["steps"]:
                rt.execute(journal.get_json(d))
            rt.save(rid)
            assert rt.head_root == root, rid
            if rid in keys:
                label = keys[rid]
                file = folder / (label + ".sqlite")
                with sqlite3.connect(file) as target:
                    store.db.backup(target)
                target.close()
                manifest[label] = {
                    "revision": rid,
                    "root": root,
                    "checkpoint": rt.cp_fp,
                    "tour": rt.tour_fingerprint,
                    "sha256": sha(file),
                    "bytes": file.stat().st_size,
                }
                print(label, rid, root, flush=True)
        assert len(manifest) == 4
        (folder / "fixtures.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    finally:
        rt.close()
        store.close()
        journal.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "end", "folder"):
        parser.add_argument(name, type=Path)
    prepare(**vars(parser.parse_args()))
