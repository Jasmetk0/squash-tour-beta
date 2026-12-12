"""EXPERIMENT — DO NOT MERGE. L5 A/B correctness traces, no timed claims.

Run 'trace' on disposable SQLite copies, same script in separate processes,
PYTHONPATH pointing at each engine. Repeat on the same copies to test restart.
Then 'compare' the resulting JSONL streams. No sporting fields are stripped.
"""

from __future__ import annotations

import argparse
import io
import json
import os
from collections import Counter
from itertools import zip_longest
from pathlib import Path
from unittest.mock import patch

from experiment_gen2_season import _Driver

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.l2 import HEALTH_KEY, LIFECYCLE_KEY
from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, acc_fold


def emit(op, **values):
    print(u_text({"op": op, **values}), flush=True)


def logical_revision(rt):
    """Replace only the physical split, the new proof summary and parent root.

    Parent id and ordered trace are compared. Reading each header authenticates
    its physical root. The full physical lineage is walked at the final audit.
    """
    header = rt.store.read_header(rt.run_id, rt.head_id, rt.head_root)
    summary = rt.store.get_json(header["summary"])
    header.pop("parent_root")
    summary.pop("closing_policy")
    summary.pop("k27", None)
    for key, name in ((LIFECYCLE_KEY, "lifecycle.states"), (HEALTH_KEY, "health.states")):
        manifest = rt.store.get_json(header["components"][key])
        part = manifest["seqs"][name]
        summary["closed"].pop(name)
        header["components"][key] = [manifest["kind"], part["count"], part["acc"]]
    header["summary"] = canonical_hash(summary)
    return canonical_hash(header)


def audit_pairs(rt):
    """Independent, intentionally full-memory oracle on the small fixture."""
    from beta_engine.domain.players.calendar_native_birth_replay import (
        verify_calendar_native_birth_history,
    )
    from beta_engine.domain.players.calendar_native_health_transition import (
        prepare_native_health_history,
    )
    from beta_engine.infrastructure.db.run_prospect_source_state import (
        RunProspectSourceSnapshot,
    )

    if os.getenv("G2_K27") == "1":
        pairs = [rt.history_at(i) for i in range(rt.cp.week.ordinal + 1)]
        lifecycle, health = zip(*pairs, strict=True)
        for i in (-1, rt.cp.week.ordinal + 1):
            try:
                rt.history_at(i)
            except ValueError:
                continue
            raise AssertionError(f"History exposed ordinal {i}")
        if "k27" in rt.summary:
            assert len(rt.lifecycle) == len(rt._saved_life) == len(rt._saved_health) == 1
            assert all(len(rt.payload["content"][k]["states"]) == 1 for k in (LIFECYCLE_KEY, HEALTH_KEY))
    else:
        lifecycle, health = rt._saved_life, rt._saved_health
    assert len(lifecycle) == len(health) == rt.cp.week.ordinal + 1
    assert prepare_native_health_history(saved_health=health[:-1], signed_lifecycle=lifecycle[:-1],
                                         next_lifecycle=lifecycle[-1]) == health
    submissions = rt.all_submissions(tuple(s for a in rt.state.editions for s in a.submissions))
    source = rt.source or RunProspectSourceSnapshot("run_prospect_source.v1", rt.run_id, (), canonical_hash([]))
    proof = verify_calendar_native_birth_history(
        states=lifecycle, source=source, world_package_id=rt.world.world_package_id, submissions=submissions,
    )
    health_hash = canonical_hash([h.model_dump(mode="json") for h in health])
    event = next(e for e in reversed(rt.cp.events) if hasattr(e, "health_history_fingerprint"))
    assert health_hash == event.health_history_fingerprint
    assert event.lifecycle_fingerprint == lifecycle[-1].fingerprint
    assert event.health_fingerprint == health[-1].fingerprint
    for name, states in (("lifecycle.states", lifecycle), ("health.states", health)):
        ids = rt.closed[name].element_digests(rt.store) + rt.windows[name].digests
        assert [s.fingerprint for s in states] == ids
        for state, digest in zip(states, ids, strict=True):
            assert rt.store.get_blob(digest) == u_text(state.model_dump(mode="json"))
    emit("history", head=rt.head_id, pairs=len(health), births=len(proof.admitted_player_ids),
         birth_proof=proof.fingerprint, health=health_hash, lifecycle=canonical_hash(proof.lifecycle_fingerprints),
         checkpoint=audit_checkpoint(rt.store, rt.run_id, rt.head_id, rt.head_root))


class TraceDriver(_Driver):
    def step(self, action, name, **kwargs):
        rt = self.rt
        preview, execute = rt.preview, rt.execute
        record = {"action": action, "name": name, "pointer": rt.pointer_id}

        def review(command):
            prepared = preview(command)
            record["preview"] = canonical_hash(prepared[0])
            return prepared

        def run(request):
            record["request"] = canonical_hash(request)
            result = execute(request)
            record["result"] = canonical_hash(result)
            return result

        with patch.object(rt, "preview", review), patch.object(rt, "execute", run):
            rec = super().step(action, name, **kwargs)
        # Exact canonical per-element commitments, including all match/rally
        # detail, ranking and receipts, across the closed + window boundary.
        sequences = {k: (w.count, acc_fold(w.acc, w.digests)) for k, w in rt.windows.items()}
        emit("step", **record, cp=rt.cp_fp, tour=rt.tour_fingerprint,
             week=[rt.cp.week.season_index, rt.cp.week.week], sequences=sequences)
        return rec

    def save(self, rec):
        super().save(rec)
        emit("save", head=self.rt.head_id, logical=logical_revision(self.rt))

    def select_pointer(self, pointer):
        self.rt.close()
        self.rt = L5Runtime.open(self.store, "run", "branch", pointer=pointer)
        self.counter = self.store.revision_numbering()
        emit("restart", pointer=pointer, head=self.rt.head_id, logical=logical_revision(self.rt))
        audit_pairs(self.rt)

    def advance(self):
        if self.play_week() is None:
            raise AssertionError(self.out.getvalue().splitlines()[-1])
        audit_pairs(self.rt)

    def branches(self):
        store = self.store
        current = store.branch_head("run", "branch")
        self.rt.fork("alternate", "fork-point")
        self.select_pointer("alternate")
        self.advance()
        assert store.branch_head("run", "branch") == current
        alternate = store.branch_head("run", "alternate")
        self.select_pointer("branch")
        self.advance()
        assert store.branch_head("run", "alternate") == alternate
        # Return to the first saved Week after migration, then to the
        # unsegmented migration itself. Both must accept further commands.
        ancestors = self.rt.ancestors()[::-1]
        opening = ancestors[0][0]
        first = next(rid for rid, root in ancestors[1:] if any(
            store.get_json(step)["command"]["action"] in ("transition", "season-transition")
            for step in store.read_header("run", rid, root)["steps"]
        ))
        for i, rid in enumerate((first, opening)):
            self.rt.restore(rid, f"restore-{i}")
            self.select_pointer("branch")
            self.advance()
            assert store.branch_head("run", "alternate") == alternate
        emit("isolation", branch=self.rt.head_id, fork=alternate[0], targets=[first, opening])


def trace(args):
    driver = TraceDriver(args, io.StringIO())
    emit("open", head=driver.rt.head_id, logical=logical_revision(driver.rt))
    audit_pairs(driver.rt)
    for _ in range(args.weeks):
        driver.advance()
    if args.branches:
        driver.branches()
    driver.rt.close()
    if args.audit:
        for pointer in (("branch", "alternate") if args.branches else ("branch",)):
            emit("replay", pointer=pointer, audit=replay_audit(driver.store, "run", pointer))
    driver.store.close()


def compare(args):
    counts = Counter()
    with args.a.open() as a, args.b.open() as b:
        for number, (left, right) in enumerate(zip_longest(a, b), 1):
            if left != right:
                x, y = json.loads(left or "{}"), json.loads(right or "{}")
                diff = {k: [x.get(k), y.get(k)] for k in sorted(x.keys() | y.keys()) if x.get(k) != y.get(k)}
                raise SystemExit(f"First difference at line {number}, {x.get('name') or x.get('head')}: {diff}")
            rec = json.loads(left)
            counts[rec["op"]] += 1
            if rec["op"] == "step":
                counts[rec["action"]] += 1
    if not counts["step"] or not counts["history"]:
        raise SystemExit("Empty or incomplete trace")
    emit("equal", **counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    t = sub.add_parser("trace")
    t.add_argument("store", type=Path)
    t.add_argument("--weeks", type=int, required=True)
    t.add_argument("--editions", type=int, default=2)
    t.add_argument("--size", type=int, default=4)
    t.add_argument("--branches", action="store_true")
    t.add_argument("--audit", action="store_true")
    t.set_defaults(fn=trace)
    c = sub.add_parser("compare")
    c.add_argument("a", type=Path)
    c.add_argument("b", type=Path)
    c.set_defaults(fn=compare)
    args = parser.parse_args()
    args.fn(args)
