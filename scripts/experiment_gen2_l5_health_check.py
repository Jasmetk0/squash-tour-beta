#!/usr/bin/env python
"""EXPERIMENT — compare pinned L5 and segmented Health on the same Saved fixture.

Run with python -P and PYTHONPATH=src:scripts:. from the engine tree being tested.
The drive subcommand is also compatible with the original Phase 8 implementation.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

from experiment_gen2_season import _Driver

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.l2 import HEALTH_KEY
from beta_engine.experiment_gen2.l5audit import lineage, replay_audit
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

RUN, BRANCH = "run", "branch"


def drive(args):
    class ObservedDriver(_Driver):
        def step(self, action, name, **kwargs):
            result = super().step(action, name, **kwargs)
            rt = self.rt
            receipt = rt.state.receipts[-1]
            assert receipt.command_id == name
            self.write({"op": "step-proof", "id": name, "action": action,
                        "receipt": canonical_hash(receipt.model_dump(mode="json")),
                        "sport": result["sport"], "checkpoint": rt.cp_fp, "tour": rt.tour_fingerprint,
                        "lifecycle": rt.lifecycle[rt.cp.week.ordinal].fingerprint,
                        "health": rt.health.fingerprint})
            return result

    with open(args.log, "x") as log:
        driver = ObservedDriver(args, log)
        try:
            driver.run()
        finally:
            driver.rt.close()
            driver.store.close()


def checks(args):
    from beta_engine.experiment_gen2 import l5health
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    def records(path):
        values = [json.loads(line) for line in Path(path).read_text().splitlines()]
        return [v for v in values if v.get("op") == "step-proof"]

    baseline_steps, candidate_steps = records(args.baseline_log), records(args.candidate_log)
    assert baseline_steps == candidate_steps and len(baseline_steps) > 0
    assert {"next-slot", "transition", "season-transition"} <= {r["action"] for r in baseline_steps}
    report = {"steps": len(baseline_steps), "step_digest": canonical_hash(baseline_steps)}
    histories, saved_steps, source_bases = [], [], []
    for mode, path in (("baseline", args.baseline), ("segmented", args.candidate)):
        store = L5Store(path)
        rt = L5Runtime.open(store, RUN, BRANCH)
        try:
            assert (rt.closing_policy == l5health.CLOSING_POLICY) == (mode == "segmented")
            source_bases.append(rt.summary["facts"]["migrated_from"])
            chain = lineage(store, RUN, BRANCH)
            headers = [store.read_header(RUN, rid, root) for rid, root in chain]
            saved_steps.append([(h["revision_id"], h["steps"], h["tour_fingerprint"], h["checkpoint_fingerprint"])
                                for h in headers])
            digests = l5health.saved_digests(rt)
            models = [rt.saved_health_at(i).model_dump(mode="json") for i in range(len(digests))]
            assert [canonical_hash(model) for model in models] == digests
            assert l5health.audit_saved(rt) == canonical_hash(models)
            histories.append(digests)
            assert rt.cp.week.season_index == 1
            keep = 1 if mode == "segmented" else len(digests)
            assert len(digests) > 2
            assert len(rt.payload["content"][HEALTH_KEY]["states"]) == len(rt._saved_health) == keep
            assert len(rt.windows["health.states"].objs) == keep
            assert rt.closed["health.states"].base == len(digests) - keep
            assert len(rt.lifecycle) == len(digests)
            report[mode] = {"weeks": len(digests), "saved_health_models": keep, "saved_health_payload_rows": keep,
                            "closed_health_weeks": len(digests) - keep, "lifecycle_weeks": len(rt.lifecycle),
                            "health_list_sha256": canonical_hash(models)}
            for ordinal in (-1, len(models)):
                try:
                    rt.saved_health_at(ordinal)
                except KeyError:
                    pass
                else:
                    raise AssertionError("an absent Health ordinal was accepted")
        finally:
            rt.close()
        try:
            audit = replay_audit(store, RUN, BRANCH)
            assert audit["steps"] == len(baseline_steps)
            report[mode]["replay"] = audit
        finally:
            store.close()
    assert histories[0] == histories[1] and source_bases[0] == source_bases[1]
    assert saved_steps[0] == saved_steps[1]
    report["source"] = source_bases[0]
    # Damage a closed element in an independent SQLite backup. A cold open
    # should stay bounded; the history read and the full replay must both fail.
    with sqlite3.connect(args.candidate) as source, sqlite3.connect(args.damaged) as target:
        source.backup(target)
        target.execute("UPDATE l5_blobs SET body=zeroblob(length(body)) WHERE digest=?", (histories[1][0],))
    store = L5Store(args.damaged)
    rt = L5Runtime.open(store, RUN, BRANCH)
    try:
        for name, operation in (("history", lambda: rt.saved_health_at(0)),
                                ("replay", lambda: replay_audit(store, RUN, BRANCH))):
            try:
                operation()
            except G2IntegrityError as exc:
                report["damaged_" + name] = str(exc)
            else:
                raise AssertionError(f"{name} accepted a damaged closed Health blob")
    finally:
        rt.close()
        store.close()
    print(json.dumps(report, sort_keys=True))


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(required=True)
    p = sub.add_parser("drive")
    p.add_argument("store")
    p.add_argument("log")
    p.set_defaults(fn=drive, weeks=3, editions=1, size=4, reopen_every=1, trim=False)
    p = sub.add_parser("check")
    for arg in ("baseline", "baseline_log", "candidate", "candidate_log", "damaged"):
        p.add_argument(arg)
    p.set_defaults(fn=checks)
    args = parser.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
