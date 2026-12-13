"""Change only the W2 Save ID used as the 004 source, then verify both sport and replay."""

from contextlib import closing
import json
from uuid import NAMESPACE_URL, uuid5

from tools.gen2_fax_fixed_trial import fixed_opening, fixed_trial, http_inputs
from tools.gen2_fax_regular import (
    REPORT, ROOT, SOURCE, L5Runtime, L5Store, fixed_ids, log, replay_audit, source_identity, week,
)


def main():
    run, branch, _, _ = source_identity(SOURCE, "v5")
    original = json.loads((ROOT / "http-reference.json").read_text())
    reference = json.loads(REPORT.read_text())["weeks"][0]
    with closing(L5Store(ROOT / "admin.db", run_id=run)) as store:
        batches = http_inputs(store, run, branch, original)
    ids = fixed_opening()
    ids[0] = "gen2-saved-" + uuid5(NAMESPACE_URL, "squash-tour-beta/fax-v5/overnight-20261213/alternative").hex
    assert ids[0] != fixed_opening()[0]
    with closing(L5Store(ROOT / "one-id.db", run_id=run)) as store:
        with closing(L5Runtime.open(store, run, branch, semantic=True)) as rt:
            fixed_trial(rt, original, batches, ids)
            alternate = week(rt, ids=fixed_ids(3))
        audit = replay_audit(store, run, branch, from_anchor=False)
        assert audit["anchor"] == "not-used" and audit["head"] == alternate["new_state"]["head"]
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
    for field in ("entry", "week", "population", "matches", "rallies", "draws", "slots", "revision_ids"):
        assert alternate[field] == reference[field], field
    before = reference["before_development"], alternate["before_development"]
    assert before[0]["source"] == fixed_opening()[0] and before[1]["source"] == ids[0]
    assert before[0]["players"] == before[1]["players"]
    evidence = {
        "w3_start_checkpoint": original["play"]["checkpoint"],
        "before": before, "after_players": [row["new_state"]["players"] for row in (reference, alternate)],
        "alternate_audit": audit, "matches": reference["matches"], "rallies": reference["rallies"],
        "match_results_equal": before[0]["matches"] == before[1]["matches"],
    }
    log("ONE_ID", evidence)
    (ROOT / "one-id.json").write_text(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
