"""Resume the new Finals Run across clean L5 opens. Preserve producer and replay proofs."""

from contextlib import closing, contextmanager
import os
import json
import sys
import time

from tools.phase5_fax_inputs import PRIVATE, PUBLIC, digest, manifest, read, revisions, write
from tools import gen2_fax_regular as game
from tools import phase5_fax_annual as annual
from beta_engine.experiment_gen2.internal import migrate
from beta_engine.experiment_gen2.l5audit import lineage, replay_audit
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
from beta_engine.experiment_gen2.fax_regular_sources import sources
from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_KEY
from beta_engine.application.fax_opening_history import CALENDAR
from beta_engine.domain.run_packages import canonical_hash


def working_database():
    pointer = PRIVATE / "current-restore"
    if not pointer.exists():
        return PRIVATE / "phase5.db"
    label = pointer.read_text(encoding="ascii")
    if label not in {"W2-open", "W13", "W26", "W39", "W52", "after-finals", "S2-W2"}:
        raise ValueError("Unexpected restore boundary")
    return (PRIVATE / ("restored-" + label + ".db")).resolve(strict=True)


DB = working_database()


def owners():
    spec = read("inputs")
    assert manifest() == spec
    return spec["run"], spec["branch"]


def migrate_opening():
    run, branch = owners()
    source = PRIVATE / "pair.db"
    before = digest(source)
    native = read("verify")["receipts"]["new_checked"]
    assert native["planned_finals"] and native["week"] == 2 and native["awards"] == 88
    assert native["head"] == read("verify")["revisions"][-1]["id"]
    details = migrate(source, DB, run_id=run, branch_id=branch, expected_head=native["head"])
    assert digest(source) == before
    write("migration", {"native": native, "migration_head": details["revision_id"],
                        "migration_root": details["root"], "source_bytes": before})
    with open_clean() as rt:
        assert rt.head_id == native["head"] and rt.state.week.week == 2
        assert rt.head_root == details["root"]
        assert canonical_hash(rt.ranking_at(1).model_dump(mode="json")) == native["official_w2"]
        assert all(rt.history_edition(e).result_confirmed for e in ("FAX-ACCEPT-WT-001", "FAX-ACCEPT-WT-002"))
        seal(rt, 1)
        write("through-01", read("seal"))


@contextmanager
def open_clean():
    run, branch = owners()
    with closing(L5Store(DB, run_id=run)) as store:
        with closing(L5Runtime.open(store, run, branch, semantic=True)) as rt:
            assert rt.k27_enabled and not rt.pending and rt.signed == rt.state
            packages, _, _ = sources(rt)
            calendar, = [v for v in packages.package_versions if v.package_id == CALENDAR]
            assert calendar.source_fingerprint == read("verify")["receipts"]["new_checked"]["calendar"]
            assert calendar.provenance[FINALS_KEY]["finals_event_id"] == "FAX-ACCEPT-WT-FINALS"
            yield rt
            assert not rt.pending and rt.state == rt.signed
            assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)


def proof(rt):
    chain = lineage(rt.store, rt.run_id, rt.branch_id)
    migration = read("migration")
    assert chain[0] == (migration["migration_head"], migration["migration_root"])
    assert chain[-1] == (rt.head_id, rt.head_root)
    data = []
    for rid, root in chain:
        header = rt.store.read_header(rt.run_id, rid, root)
        data.append({"id": rid, "root": root, "commands": header["steps"]})
    return data


def seal(rt, through):
    history = proof(rt)
    if through > 1:
        prior = read("seal")["history"]
        assert history[:len(prior)] == prior
    assert rt.cp.week.ordinal == through and rt.state.week == rt.cp.week and not rt.pending
    data = dict(through=through, open=rt.cp.week.model_dump(mode="json"),
                state=game.state_hashes(rt), history=history,
                commands=sum(len(row["commands"]) for row in history))
    write("seal", data)
    print("FAX5_SEAL", through, len(history)-1, data["commands"], rt.head_id, rt.head_root, flush=True)


def play_w2(rt):
    ids, used = revisions(2), []

    def persist():
        game.save(rt, ids)
        used.append(rt.head_id)

    due = game.pending_entry(rt)["pending_opening_entry"]
    assert due["operations"]["qualification"] == ("FAX-ACCEPT-WT-009", "FAX-ACCEPT-WT-010")
    cmd = game.proposal(rt, "resolve-live-entry", "resolve-simultaneous-week-two",
                        {"scope": "fax-second-week.v1"})
    receipt = game.apply(rt, cmd)["entry"]
    assert set(receipt["fields"]) == set(due["operations"]["qualification"])
    persist()
    source = rt.head_id
    plan, = game.adoption_inputs(rt)
    assert plan["event_id"] == "FAX-ACCEPT-WT-004"
    game.apply(rt, game.proposal(rt, "adopt-saved-draw", "w2-review-004", plan))
    persist()
    assert rt.history_edition(plan["event_id"]).canonical_binding.saved_revision_id == source
    played = game.play(rt, {"play": ["FAX-ACCEPT-WT-003"]}, persist)
    game.apply(rt, game.proposal(rt, "transition", "v5-transition-w2"))
    persist()
    assert rt.state.week.week == 3 and played["matches"] == 35 and len(used) == 5
    return {"week": 2, "revision_ids": used, "entry": canonical_hash(receipt), **played}


def simulate(until):
    with open_clean() as rt:
        saved = read("seal")
        assert game.state_hashes(rt) == saved["state"] and proof(rt) == saved["history"]
        for n in range(saved["through"] + 1, until + 1):
            assert rt.cp.week.week == n and rt.cp.week.season_index == 0
            started = time.monotonic()
            if n == 2:
                record = play_w2(rt)
            elif n == 60:
                record = annual.last_regular(rt)
            else:
                record = game.week(rt, revisions(n))
            record["new_state"] = game.state_hashes(rt)
            record["wall_seconds"] = time.monotonic() - started
            write(f"week-{n:02}", record)
            seal(rt, n)
        write(f"through-{until:02}", read("seal"))
        stats = dict(rt.store.serial_encoding_stats)
        mode = os.environ.get("SQUASH_GEN2_CPP_CANONICAL", "off")
        print("FAX5_WRITER", until, mode, stats, flush=True)
        if mode in ("on", "verify"):
            assert stats["calls"] > 0
            if mode == "verify":
                assert stats["verified"] == stats["calls"]
        write(f"writer-{until:02}", dict(mode=mode, **stats))


def complete(phase):
    with open_clean() as rt:
        saved = read("seal")
        assert saved["state"] == game.state_hashes(rt) and saved["history"] == proof(rt)
        annual.advance(rt, phase)
        seal(rt, rt.cp.week.ordinal)
        write("after-" + phase, read("seal"))


def audit():
    saved = read("seal")
    run, branch = owners()

    def progress(count, rid):
        if count % 25 == 0:
            print("FAX5_AUDITING", count, rid, flush=True)

    with closing(L5Store(DB, run_id=run)) as store:
        chain = lineage(store, run, branch)
        assert chain[:len(saved["history"])] == [(item["id"], item["root"]) for item in saved["history"]]
        checked = replay_audit(store, run, branch, progress=progress, from_anchor=False)
        write("audited-lineage", dict(checked=checked, last_seal=saved["state"]["head"], root=chain[-1][1]))
        assert checked["head"] == saved["state"]["head"] and checked["anchor"] == "not-used"
        assert checked["started_at"] == saved["history"][0]["id"]
        assert checked["revisions"] == len(saved["history"]) - 1 and checked["steps"] == saved["commands"]
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    with open_clean() as rt:
        assert saved["state"] == game.state_hashes(rt) and saved["history"] == proof(rt)
    write("replay", {"through": saved["through"], "checked": checked, "database": digest(DB),
                     "size": DB.stat().st_size, "root": saved["state"]["root"]})
    print("FAX5_AUDITED", saved["through"], json.dumps(checked), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("The driver requires enabled assertions")
    action = sys.argv[1]
    if action == "migrate":
        migrate_opening()
    elif action == "audit":
        audit()
    elif action.isdigit():
        simulate(int(action))
    else:
        complete(action)
