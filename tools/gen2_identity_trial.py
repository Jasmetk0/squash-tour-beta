"""Private v5 comparison. Observe the actual ledger without patching any engine function."""

from contextlib import closing, redirect_stdout
import io
import json
import shutil
from types import SimpleNamespace
from uuid import NAMESPACE_URL, uuid5

from tools import gen2_fax_regular as fax
from tools.gen2_fax_fixed_trial import fixed_opening
from tools.gen2_fax_w2 import EDITION, command, migrate, sha, source_identity
from tools.gen2_identity_witness import compare, development, edition_proof

DB_HASH = "da7f46973544fa257e1fcbc4b4fa5207c1669ddcccce30053cae6bc225e6ba1c"
MIGRATED_ROOT = "350746d54f03b70df5325d452f99c6d5eeb433e99f32051f18f4d0c184124dae"
W3_START = "0c429f8effe566bb71201d28a3e5c46d168935fcb2b36c578c5676b2b551a700"
ENTRY_HASH = "d13906bd5c48087fda99bc323dd7fd23c7e0c76828f0eb15c358525698fe66f1"
RESULT_003 = "7fe6821c756c7e254e87bac80ae5cf33a4b9a21f8d1673065dc4468b621e3996"
# Saved roots of the reference lane in 49181250025 / 151294422772, W3..W9.
ROOTS = (
    "aaa5542608a2682749c10eaecfe250f29bf9e14ccaf0f23e24fb53cea194517c",
    "5118d28d32e9cc79693f87a3f9ef596800651c9a3d46b08768925188d18432e3",
    "1461bab8d1d139861d91a821568a97138ff9c67aa363f3ce0bdedca1a681224a",
    "2628e47e6b72fbbd9570ed586913bba5edb20a6952d553ad6915415bde9d9f38",
    "3bf505cadc36e04b93942fa3de091510d3614f2adddf5742456de73d9dc86b15",
    "d453156b6e89aa893784f8b243088c6551d00028947bd353a8929a87ad873b54",
    "24d964958eeece6310827ff1fe4f396725ea6b893481754a6d92c9dd76acdb4b",
)


def opening_ids(alternate):
    ids = fixed_opening()
    if alternate:
        key = "squash-tour-beta/fax-v5/overnight-20261213/alternative"
        ids[0] = "gen2-saved-" + uuid5(NAMESPACE_URL, key).hex
        assert ids[0] != fixed_opening()[0] and ids[1:] == fixed_opening()[1:]
    return ids


def submit(rt, data, **changes):
    # Reuse the W2 Admin command builder and fixed_trial's typed submission path.
    view = dict(saved_head_revision_id=rt.head_id, checkpoint_fingerprint=rt.cp_fp,
                tour_fingerprint=rt.tour_fingerprint)
    body = dict(command(view, data), **changes)
    return fax.apply(rt, fax.CalendarTourCommand.model_validate_json(json.dumps(body)))


def open_w3(rt, alternate):
    ids = opening_ids(alternate)
    resolved = submit(rt, {"scope": "fax-second-week.v1"}, action="resolve-live-entry",
                      command_id="resolve-simultaneous-week-two",
                      audit_reason="Resolve the approved W2 v5 slot on the original Saved sources")
    assert fax.canonical_hash(resolved["entry"]) == ENTRY_HASH
    rt.save(ids[0])
    plan, = fax.adoption_inputs(rt)
    assert plan["event_id"] == EDITION
    submit(rt, plan)
    rt.save(ids[1])
    reason = "Continue v5 W2 from its confirmed simultaneous slot"
    for index in range(1, 8):
        submit(rt, {}, action="next-slot", command_id=f"v5-w2-slot-{index}", audit_reason=reason)
    rt.save(ids[2])
    submit(rt, {}, action="confirm-result", command_id="v5-confirm-003", audit_reason=reason,
           edition_id="FAX-ACCEPT-WT-003")
    rt.save(ids[3])
    submit(rt, {}, action="transition", command_id="v5-transition-w2", audit_reason=reason)
    rt.save(ids[4])
    assert rt.history_edition("FAX-ACCEPT-WT-003").tournament_fingerprint == RESULT_003
    assert rt.history_edition(EDITION).canonical_binding.saved_revision_id == ids[0]
    assert rt.head_id == ids[-1] and rt.cp_fp == W3_START and not rt.pending


def observe_week(rt, number):
    assert rt.state.week.week == number
    ids = fax.fixed_ids(number)

    def persist():
        fax.save(rt, ids)

    life, _ = rt._native_inputs()
    due = fax.pending_entry(rt)["pending_opening_entry"]["operations"]
    fax.resolve(rt, due, persist)
    fax.adopt(rt, due["draw"], persist)
    play = fax.play(rt, due, persist)
    fax.home_check(rt)
    slots = [slot for slot in rt.cp.events if getattr(slot, "accepted", ()) and slot.week.week == number]
    matches = {m.match_id: m for slot in slots for m in slot.accepted}
    assert len(matches) == play["matches"]
    assert sum(len(m.result.rally_log.events) for m in matches.values()) == play["rallies"]
    source = rt.cp_fp
    fax.apply(rt, fax.proposal(rt, "transition", f"v5-transition-w{number}"))
    persist()
    advance = rt.cp.events[-1].advance
    assert advance.source_checkpoint_fingerprint == source and advance.seed == 231
    assert next(ids, None) is None and rt.state.week.week == number + 1 and not rt.pending
    return SimpleNamespace(
        advance=advance, life=life, slots=slots, matches=matches, rallies=play["rallies"],
        root=rt.head_root, head=rt.head_id, source=source,
    )


def lane(run, branch, number, alternate):
    db = fax.ROOT / ("alternate.db" if alternate else "reference.db")
    if number == 3:
        assert not db.exists()
        shutil.copyfile(fax.STORE, db)
        assert sha(db) == sha(fax.STORE)
    with closing(fax.L5Store(db, run_id=run)) as store:
        with closing(fax.L5Runtime.open(store, run, branch, semantic=True)) as rt:
            if number == 3:
                open_w3(rt, alternate)
            sample = observe_week(rt, number)
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
    if not alternate:
        assert sample.root == ROOTS[number - 3], (number, sample.root)
    return sample


def run_trial():
    assert __debug__ and sha(fax.SOURCE) == DB_HASH
    run, branch, head, _ = source_identity(fax.SOURCE, "v5")
    evidence = migrate(fax.SOURCE, fax.STORE, run_id=run, branch_id=branch, expected_head=head)
    assert evidence["root"] == MIGRATED_ROOT and not fax.STORE.with_suffix(".db-wal").exists()
    print("MIGRATED", evidence["root"], flush=True)
    report = {"input": DB_HASH, "w3_start": W3_START, "weeks": []}
    for number in range(3, 10):
        pair = []
        for alternate in (False, True):
            with redirect_stdout(io.StringIO()):
                row = lane(run, branch, number, alternate)
            pair.append(row)
            print("LANE", number, alternate, row.root, row.source, row.rallies, flush=True)
        a, b = pair
        week = compare(a, b)
        report["weeks"].append(dict(week, week=number))
        if number == 3:
            report["provenance"] = edition_proof(a, b)
            report["development"] = development(a, b)
        print("OBSERVED", json.dumps(report if number == 3 else week), flush=True)
        (fax.ROOT / "identity.json").write_text(json.dumps(report, indent=2))
        if week["score_witness"] and week["rallies"][0] != week["rallies"][1]:
            break
    assert sha(fax.SOURCE) == DB_HASH


if __name__ == "__main__":
    run_trial()
