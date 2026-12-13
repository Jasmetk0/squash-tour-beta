"""Re-execute the real Admin W2 commands on an isolated migration with declared Save IDs."""

from contextlib import closing
import json
import shutil
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from tools.gen2_fax_regular import (
    ROOT, SOURCE, STORE, CalendarTourCommand, L5Runtime, L5Store, adoption_inputs, apply, canonical_hash,
    log, replay_audit, sha, source_identity,
)
from tools.gen2_fax_w2 import request, serve
from beta_engine.experiment_gen2.l5audit import lineage


def fixed_opening():
    # The first ID is the original authenticated source for 004. The fourth
    # and third Save IDs were never reported, so allocate separate test IDs.
    source = json.loads(Path("tools/gen2_fax_reviewed_ids.json").read_text())
    def fresh(label):
        key = f"squash-tour-beta/fax-v5/overnight-20261213/W2/{label}"
        return "gen2-saved-" + uuid5(NAMESPACE_URL, key).hex

    return [source["w2_first"], source["w2_draw"], fresh("play-003"),
            fresh("confirm-003"), source["w3_head"]]


def http_inputs(store, run, branch, expected):
    chain = lineage(store, run, branch)
    assert len(chain) == 6 and chain[-1][0] == expected["replay"]["head"]
    assert chain[0] == (expected["migration"]["revision_id"], expected["migration"]["root"])
    batches = []
    for rid, root in chain[1:]:
        steps = store.read_header(run, rid, root)["steps"]
        requests = [store.get_json(digest) for digest in steps]
        assert all(item["explicit_confirmation"] is True for item in requests)
        batches.append([item["command"] for item in requests])
    assert [[cmd["action"] for cmd in group] for group in batches] == [
        ["resolve-live-entry"], ["adopt-saved-draw"], ["next-slot"] * 7, ["confirm-result"], ["transition"]
    ]
    log("ADMIN_IDS", chain)
    return batches


def fixed_trial(runtime, original, batches, ids):
    for revision, batch in zip(ids, batches, strict=True):
        for command in batch:
            data = command["data"]
            if command["action"] == "adopt-saved-draw":
                data, = adoption_inputs(runtime)
                assert data["event_id"] == command["data"]["event_id"] == "FAX-ACCEPT-WT-004"
                assert data["schedule"] == command["data"]["schedule"]
            cmd = CalendarTourCommand.model_validate_json(json.dumps({
                **command, "data": data, "expected_saved_head": runtime.head_id,
                "expected_checkpoint_fingerprint": runtime.cp_fp,
                "expected_tour_fingerprint": runtime.tour_fingerprint,
            }))
            result = apply(runtime, cmd)
            if cmd.action == "resolve-live-entry":
                assert canonical_hash(result["entry"]) == original["slot"]["entry_hash"]
        receipt = runtime.save(revision)
        assert revision == runtime.head_id == receipt["revision_id"] and not runtime.pending
    authority = runtime.history_edition("FAX-ACCEPT-WT-003")
    assert authority.result_confirmed and authority.tournament_fingerprint == original["play"]["result_003"]
    assert runtime.history_edition("FAX-ACCEPT-WT-004").canonical_binding.saved_revision_id == ids[0]
    assert runtime.cp.week.week == 3 and runtime.cp_fp == original["play"]["checkpoint"]
    return runtime.tour_fingerprint


def main():
    report = ROOT / "verified.json"
    original = json.loads(report.read_text())
    assert original["history"] == "v5" and original["input"] == sha(SOURCE)
    run, branch, _, _ = source_identity(SOURCE, "v5")
    with closing(L5Store(STORE, run_id=run)) as store:
        batches = http_inputs(store, run, branch, original)
    assert not (ROOT / "admin.db").exists()
    for path in (STORE, ROOT / "before-http.db"):
        wal = Path(str(path) + "-wal")
        assert not wal.exists() or wal.stat().st_size == 0
        assert not Path(str(path) + "-shm").exists()
    STORE.rename(ROOT / "admin.db")
    (ROOT / "before-http.db").rename(STORE)
    control = ROOT / "one-id.db"
    assert not control.exists()
    shutil.copyfile(STORE, control)
    assert sha(STORE) == sha(control)
    with closing(L5Store(STORE, run_id=run)) as store:
        assert lineage(store, run, branch) == [
            (original["migration"]["revision_id"], original["migration"]["root"])
        ]
        with closing(L5Runtime.open(store, run, branch, semantic=True)) as rt:
            tour = fixed_trial(rt, original, batches, fixed_opening())
        expected = replay_audit(store, run, branch, from_anchor=False)
        assert [rid for rid, _ in lineage(store, run, branch)[1:]] == fixed_opening()
        assert expected == dict(original["replay"], head=fixed_opening()[-1])
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
    with serve(STORE, run, branch) as base:
        view = request(base + "/calendar-tour", 200)
        assert view["saved"] and view["saved_head_revision_id"] == expected["head"]
        assert view["checkpoint_fingerprint"] == original["play"]["checkpoint"]
        assert view["tour_fingerprint"] == tour
        assert canonical_hash(view["players"]) == original["play"]["players"]
        assert canonical_hash(view["state"]["rankings"][-1]) == original["play"]["ranking"]
        assert view["pending_opening_entry"] == original["next"]
    report.rename(ROOT / "http-reference.json")
    independent = dict(original, replay=expected,
                       play=dict(original["play"], tour=tour, draw_004=fixed_opening()[1]),
                       independent_trial=True, w2_ids=fixed_opening())
    report.write_text(json.dumps(independent, indent=2))
    log("FIXED_W2", independent)


if __name__ == "__main__":
    main()
