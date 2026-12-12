"""Cold rejection checks on a disposable copy of the exact W21 acceptance fixture."""

import argparse
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from beta_engine.experiment_gen2.fax_draw import KEY
from beta_engine.experiment_gen2.fax_rows import SLOT
from beta_engine.experiment_gen2.l2 import TOUR_KEY
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check(store, expected):
    before = store.db.total_changes
    try:
        rt = L5Runtime.open(store, "run", "branch")
    except ValueError as exc:
        assert expected in str(exc), exc
        assert store.db.total_changes == before
        return str(exc)
    rt.close()
    raise AssertionError(f"Opened invalid fixture, expected {expected}")


def probe(folder):
    source = folder / "l5.sqlite"
    runs = json.loads((folder / "reports.json").read_text())
    records = runs["reports"]
    digest = runs["w21_sqlite_sha256"]
    assert sha(source) == digest and os.getenv("G2_FAX_W21") == "1"
    denied = {}
    with tempfile.TemporaryDirectory() as work:
        copy = Path(work) / "temp.sqlite"
        shutil.copyfile(source, copy)
        store = L5Store(copy)
        try:

            def saved(phase):
                end = records[phase]["end"]
                return store.read_header("run", end["revision"], end["root"])

            os.environ["G2_FAX_W21"] = "0"
            try:
                denied["disabled"] = check(store, "requires G2_FAX_W21")
            finally:
                os.environ["G2_FAX_W21"] = "1"
            w14 = saved("guard")["components"]
            rank = store.get_json(w14[TOUR_KEY])["seqs"]["tour.rankings"]["window"][-1]
            for label, blob, missing in (
                ("w14-snapshot", rank, True),
                ("w14-cut", w14[KEY], False),
                ("w15-reviewed-step", saved("qualify")["steps"][0], False),
                ("w15-field-binding", saved("qualify")["components"][KEY], True),
                ("w19-draw", saved("draw")["components"][SLOT], False),
                ("w19-source-step", saved("draw")["steps"][0], True),
            ):
                store.db.execute("BEGIN IMMEDIATE")
                try:
                    query = "DELETE FROM l5_blobs" if missing else "UPDATE l5_blobs SET body=X'00'"
                    assert store.db.execute(query + " WHERE digest=?", (blob,)).rowcount == 1
                    denied[label] = check(store, "is missing" if missing else "is truncated")
                finally:
                    store.db.execute("ROLLBACK")
            rt = L5Runtime.open(store, "run", "branch")
            assert rt.head_root == records["audit"]["end"]["root"]
            rt.close()
        finally:
            store.close()
        assert sha(copy) == sha(source) == digest
    return {"unchanged_sqlite": digest, "rejected": denied}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(json.dumps(probe(parser.parse_args().folder), indent=2, sort_keys=True))
