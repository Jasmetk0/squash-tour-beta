"""Locate changed leaves and retain roll inputs from private stores opened read-only."""

import argparse
import json
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

from edition_checks import PLAY, development, digest, encoded, equal, read_trace


def v2(file, head):
    from beta_engine.infrastructure.db.saved_v2_store import read_payload

    with closing(sqlite3.connect(file.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        (stored,) = db.execute(
            "SELECT payload_json FROM branch_saved_revisions WHERE revision_id=?",
            (head,),
        ).fetchone()
        content = json.loads(read_payload(db, "run", stored))["content"]
        return content["calendar_player_sporting_checkpoint"]["state"], content[
            "player_lifecycle"
        ]["states"]


def l5(file, head):
    from beta_engine.experiment_gen2.l2 import CP_KEY
    from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store

    stat = file.stat()
    with closing(
        L5Store.inspection_reader(
            str(file.resolve()), "run", (stat.st_dev, stat.st_ino)
        )
    ) as store:
        rid, root = store.branch_head("run", "branch")
        equal(rid, head)
        header = store.read_header("run", rid, root)
        closed = store.get_json(header["summary"])["closed"]["cp.events"]
        manifest = store.get_json(header["components"][CP_KEY])
        ids = (
            ClosedSeq("cp.events", **closed).element_digests(store)
            + manifest["seqs"]["cp.events"]["window"]
        )
        return dict(
            manifest["frame"],
            competition_root=store.get_json(manifest["root_cp"]),
            events=[store.get_json(k) for k in ids],
        )


def changed_paths(a, b, path=""):
    """A changed structure or value kind is an error, including an int vs bool."""
    if type(a) is not type(b):
        raise ValueError(f"{path} type mismatch")
    if isinstance(a, dict):
        equal(sorted(a), sorted(b))
        for k in a:
            yield from changed_paths(a[k], b[k], path + "." + k if path else k)
    elif isinstance(a, list):
        for x, y in zip(a, b, strict=True):
            yield from changed_paths(x, y, path + "[]")
    elif encoded(a) != encoded(b):
        yield path


def compare(stock, other):
    a, first = stock
    b, second = other
    # Include every prior event. The first two non-identical events are played S2 slots.
    equal(dict(a, events=a["events"][:-3]), dict(b, events=b["events"][:-3]))
    return {
        "slots": dict(
            Counter(changed_paths(a["events"][-3:-1], b["events"][-3:-1], "slot"))
        ),
        "transition": dict(Counter(changed_paths(a["events"][-1], b["events"][-1]))),
        "publication": dict(Counter(changed_paths(first, second))),
    }


def observed(advance, life):
    from beta_engine.domain.players.attribute_catalog import ATTRIBUTE_TO_GROUP

    rolls = development(advance, life, ATTRIBUTE_TO_GROUP)
    policy = advance["policy"]
    equal(
        [
            policy["policy_id"],
            policy["annual_change_basis_points"],
            policy["annual_form_influence_basis_points"],
        ],
        ["calendar-annual-development.provisional.v1", 1098, 244],
    )
    names = sorted(ATTRIBUTE_TO_GROUP)
    players = {}
    for profile in advance["completed_players"]:
        pid = profile["player_id"]
        threshold = max(
            0, 1098 + 244 * (profile["current_form"] - profile["long_term_form_norm"])
        )
        assert threshold < 60000
        values, _, directions, residuals, _ = zip(
            *(rolls[pid, name] for name in names), strict=True
        )
        equal(list(residuals), [threshold] * 57)
        players[pid] = [threshold, list(values), list(directions)]
    actual = {p["player_id"]: dict(p["attributes"]) for p in advance["target_players"]}
    return {"attributes": names, "players": players}, digest(actual)


def audit(work, report):
    files = report["source_and_replay"]["databases"]
    equal(sorted(files), ["control", "ledger", "stock"])
    stock, life = v2(
        work / files["stock"], report["arms"]["stock"]["http"]["play"]["heads"][-1]
    )
    summary, materialized = {}, {}
    for label in ("stock", "ledger", "control"):
        expected = report["arms"][label]
        play = expected["http"]["play"]
        cp = stock if label == "stock" else l5(work / files[label], play["heads"][-1])
        equal(digest(cp), expected["final_checkpoint"])
        equal(digest(life), expected["lifecycle"])
        trace = read_trace(work, "play", label)
        equal(trace["decoded_sha256"], play["decoded_sha256"])
        public = trace["after"][PLAY[-1]]["state"]["rankings"][-1]
        equal(digest(public), expected["ranking"])
        materialized[label] = (cp, public)
        event = cp["events"][-1]["advance"]
        model, captured = observed(event, life[-2])
        if label == "stock":
            inputs = model
        equal(model, inputs)
        equal(
            event["source_checkpoint_fingerprint"],
            expected["checkpoint_before_each_slot_and_week"][-1],
        )
        summary[label] = captured
    return {
        "profiles": inputs,
        "target_attribute_maps_sha256": summary,
        "changed_leaf_counts_vs_stock": {
            k: compare(materialized["stock"], materialized[k])
            for k in ("ledger", "control")
        },
    }


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    output = audit(args.capture, json.loads(args.report.read_bytes()))
    print(encoded(output).decode())
