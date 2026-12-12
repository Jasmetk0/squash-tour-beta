"""Exercise the tagged event reader using a disposable copy of a real FAX open window."""

import argparse
import gc
import json
import os
import shutil
import tempfile
from pathlib import Path

from experiment_gen2_fax_open_fixture import sha

from beta_engine.experiment_gen2.fax_open import read_event
from beta_engine.experiment_gen2.l2 import CP_KEY
from beta_engine.experiment_gen2.l5store import L5Store, digest_text
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, acc_fold


def damage(text, name):
    data = json.loads(text)
    if name == "duplicate":
        # Identical keys collapse to the same valid sporting value. Only a
        # comparison against the authenticated event bytes distinguishes it.
        assert read_event(text).schema_version == data["schema_version"]
        return '{"schema_version":"' + data["schema_version"] + '",' + text[1:]
    if name == "unknown":
        data["schema_version"] = "calendar_global_slot.v99"
    elif name == "seed":
        data["scheduled"][0]["seed"] += 1
    elif name == "rallies":
        data["accepted"][0]["result"]["rally_log"]["events"] = []
    else:
        raise AssertionError(name)
    return u_text(data)


def probe(store, name, reason):
    head = store.branch_head("run", "branch")
    header = store.read_header("run", *head)
    cp = store.get_json(header["components"][CP_KEY])
    part = cp["seqs"]["cp.events"]
    index = 1
    text = store.get_blob(part["window"][index])
    assert json.loads(text)["number"] == 1
    gc_state = gc.isenabled(), gc.get_threshold()
    store.db.execute("BEGIN IMMEDIATE")
    try:
        part["window"][index] = store.put_blob(damage(text, name))
        part["acc"] = acc_fold(part["closed_acc"], part["window"])
        header["components"][CP_KEY] = store.put_blob(u_text(cp))
        raw = u_text(header)
        root = digest_text(raw)
        assert (
            store.db.execute(
                "UPDATE l5_revisions SET root=?,header=? WHERE revision_id=?", (root, raw.encode(), head[0])
            ).rowcount
            == 1
        )
        store.move_branch("run", "branch", head[0], root, expected=head)
        writes = store.db.total_changes
        try:
            rt = L5Runtime.open(store, "run", "branch")
        except ValueError as exc:
            assert reason in str(exc), str(exc)[:700]
            assert writes == store.db.total_changes
            assert store.branch_head("run", "branch") == (head[0], root)
            return next(s[:300] for s in str(exc).splitlines() if reason in s)
        rt.close()
        raise AssertionError("Reader accepted changed " + name)
    finally:
        store.db.execute("ROLLBACK")
        assert store.branch_head("run", "branch") == head
        assert gc_state == (gc.isenabled(), gc.get_threshold())


def main(folder):
    assert os.getenv("G2_FAX_OPEN") == "1"
    source = folder / "before-publish.sqlite"
    proof = json.loads((folder / "fixtures.json").read_text())["before-publish"]
    assert sha(source) == proof["sha256"]
    with tempfile.TemporaryDirectory() as work:
        copy = Path(work) / "input.sqlite"
        shutil.copyfile(source, copy)
        store = L5Store(copy)
        try:
            rejected = {}
            for name, reason in (
                ("seed", "exact source node"),
                ("unknown", "union_tag_invalid"),
                ("rallies", "rally_log"),
                ("duplicate", "Ambiguous or noncanonical"),
            ):
                rejected[name] = probe(store, name, reason)
            rt = L5Runtime.open(store, "run", "branch")
            assert rt.head_root == proof["root"] and not rt._fax_open
            rt.close()
        finally:
            store.close()
        assert sha(copy) == sha(source) == proof["sha256"]
    print(json.dumps({"rejected": rejected, "unchanged": sha(source)}, indent=2, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    main(parser.parse_args().folder)
