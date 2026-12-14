"""Phase 5. Materialize two real v5 W3 histories, compare pure future-policy projections only."""

from contextlib import closing, redirect_stdout
from copy import copy
from dataclasses import replace
import io
import json
import shutil
import traceback
from types import SimpleNamespace

from tools import gen2_identity_trial as base
from tools.gen2_identity_trial import fax
from tools.gen2_identity_witness import development, edition_proof
from beta_engine.domain.players.turn_pro_model import traits_from_world
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tools.phase5_seed_contract import (
    Scenario, candidate_observation, classify, commitment, developmental_pair,
    digest, owner, turn_pro, verify,
)
from tools.phase5_seed_models import arrival_probe, draw_probe, entry_probe, health_probe, match_probe, ranking_probe, reject

HERE = fax.ROOT / "seed-evidence.json"
REPORT = {}
FAILED = []


def record(name, fn):
    try:
        REPORT[name] = fn()
    except Exception as exc:
        FAILED.append(name)
        REPORT[name] = {"failure": type(exc).__name__}
        traceback.print_exc()
    HERE.write_text(json.dumps(REPORT, indent=2))
    print("SEEDS", name, json.dumps(REPORT[name]), flush=True)


def play_original(rt):
    life, _ = rt._native_inputs()
    old_health = rt.health
    ids = fax.fixed_ids(3)
    due = fax.pending_entry(rt)["pending_opening_entry"]["operations"]

    def persist():
        fax.save(rt, ids)

    fax.resolve(rt, due, persist)
    fax.adopt(rt, due["draw"], persist)
    fax.play(rt, due, persist)
    home = fax.home_check(rt)
    slots = [slot for slot in rt.cp.events if getattr(slot, "accepted", ()) and slot.week.week == 3]
    matches = {m.match_id: m for slot in slots for m in slot.accepted}
    source = rt.cp_fp
    fax.apply(rt, fax.proposal(rt, "transition", "v5-transition-w3"))
    persist()
    advance = rt.cp.events[-1].advance
    assert advance.source_checkpoint_fingerprint == source and advance.seed == 231
    assert next(ids, None) is None and rt.state.week.week == 4 and not rt.pending
    transition = rt.state.transitions[-1]
    return SimpleNamespace(
        advance=advance, life=life, slots=slots, matches=matches,
        rallies=sum(len(m.result.rally_log.events) for m in matches.values()),
        root=rt.head_root, head=rt.head_id, source=source,
        seed=rt.world.bootstrap_seed, home=home, traits=traits_from_world(rt.world),
        turn_model=transition.turn_pro_model, decisions=transition.turn_pro_decisions,
        old_health=old_health, new_health=rt.health, next_life=rt._native_inputs()[0],
    )


def materialize(run, branch, alternate):
    db = fax.ROOT / ("alternate.db" if alternate else "reference.db")
    assert not db.exists()
    shutil.copyfile(fax.STORE, db)
    assert base.sha(db) == base.sha(fax.STORE)
    with closing(fax.L5Store(db, run_id=run)) as store:
        with closing(fax.L5Runtime.open(store, run, branch, semantic=True)) as rt:
            base.open_w3(rt, alternate)
            if not alternate:
                record("entry", lambda: entry_probe(rt))
            with redirect_stdout(io.StringIO()):
                row = play_original(rt)
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        store.read_header(run, row.head, row.root)
        for owner_id, root in ((run, "0"*64), ("foreign-run", row.root)):
            try:
                store.read_header(owner_id, row.head, root)
            except G2IntegrityError:
                continue
            raise AssertionError("Wrong root or owner was accepted")
    return row


def matrix(a, b, scopes, plan):
    observed = {}
    legacy = {}
    for name, scope in scopes.items():
        side = b if name == "other_saved" else a
        observed[name] = candidate_observation(side, scope, plan)
        legacy[name] = turn_pro(side, scope, plan, candidate=False)
    reference = observed["reference"]
    assert legacy["reference"]["entrants"] == digest([d.player_id for d in a.decisions])
    assert legacy["reference"]["candidates"] > 0
    assert legacy["reference"] == legacy["other_saved"]
    assert legacy["reference"]["draws"] != legacy["fork"]["draws"]
    assert legacy["reference"]["observations"] == legacy["fork"]["observations"]
    assert legacy["reference"]["observations"] != legacy["other_run"]["observations"]
    observed["retry"] = candidate_observation(a, scopes["reference"], plan)
    assert classify(reference, observed["retry"]) == "exact"
    for name in set(scopes) - {"reference"}:
        assert classify(reference, observed[name]) == "technical-delta-only", name
    reroll = replace(plan, command_seed=plan.command_seed + 1)
    observed["reroll"] = candidate_observation(a, scopes["fork"], reroll)
    assert classify(reference, observed["reroll"]) == "different-sport-input"
    assert reference["outcome"]["development"] != observed["reroll"]["outcome"]["development"]
    assert reference["outcome"]["turn_pro"]["draws"] != observed["reroll"]["outcome"]["turn_pro"]["draws"]
    damaged = dict(reference, outcome=dict(reference["outcome"], development="0"*64))
    assert classify(reference, damaged) == "regression"
    assert classify(observed["other_saved"], damaged) == "regression"
    developed = developmental_pair(a, plan)[0]
    other = developmental_pair(a, reroll)[0]
    return {
        "legacy_turn_pro": legacy,
        "candidate": {name: dict(row["commitment"], result=digest(row["outcome"]),
                                 comparison=classify(reference, row)) for name, row in observed.items()},
        "reference": reference["outcome"], "reroll": observed["reroll"]["outcome"],
        "changed_development_players_on_reroll": sum(x != y for x, y in zip(developed, other, strict=True)),
        "deliberately_corrupted_observations_rejected": 2,
    }


def negative(a, b, scopes, plan):
    ref = scopes["reference"]
    expected = commitment(a, ref, plan)
    verify(expected, a, ref, plan)
    reject(lambda: verify(expected, b, scopes["other_saved"], plan))
    reject(lambda: verify(expected, a, scopes["fork"], plan))
    reject(lambda: verify(expected, a, replace(ref, saved_root="0"*64), plan))
    reject(lambda: verify(dict(expected, sport="0"*64), a, ref, plan))
    reject(lambda: verify(expected, a, ref, replace(plan, command_seed=plan.command_seed + 1)))
    reject(lambda: replace(plan, version="unknown"))
    reject(lambda: replace(plan, command_seed=True))
    reject(lambda: plan.address("unknown"))
    rows = a.advance.completed_players
    altered = copy(a)
    altered.advance = a.advance.model_copy(update={"completed_players": (rows[1], *rows[1:])})
    reject(lambda: commitment(altered, ref, plan))
    one = rows[0]
    changed = one.model_copy(update={"current_form": 200 if one.current_form < 100 else 0})
    altered.advance = a.advance.model_copy(update={"completed_players": (changed, *rows[1:])})
    reject(lambda: verify(expected, altered, ref, plan))
    assert expected["sport"] != commitment(altered, ref, plan)["sport"]
    original = developmental_pair(a, plan)
    updated = developmental_pair(altered, plan)
    for left, right in zip(original, updated, strict=True):
        assert left[0] != right[0] and left[1:] == right[1:]
    return dict(other_saved=True, other_branch=True, stale_root=True, forged_sport=True,
                stale_seed=True, unknown_policy=True, boolean_seed=True, unknown_domain=True,
                duplicate_player=True, stale_form=True, unaffected_players=len(rows) - 1)


def main():
    assert __debug__ and base.sha(fax.SOURCE) == base.DB_HASH
    run, branch, head, _ = base.source_identity(fax.SOURCE, "v5")
    evidence = base.migrate(fax.SOURCE, fax.STORE, run_id=run, branch_id=branch, expected_head=head)
    assert evidence["root"] == base.MIGRATED_ROOT and not fax.STORE.with_suffix(".db-wal").exists()
    print("VERIFIED_MIGRATION", evidence["root"], flush=True)
    a = materialize(run, branch, False)
    b = materialize(run, branch, True)
    assert a.root == base.ROOTS[0] and a.head == b.head and a.root != b.root
    assert b.root == "0edcb938c86bcf0ae8d320e3a4ca4a806f165bda98d0d7b9ddfac1ce05af28dd"
    edition_proof(a, b)
    record("original", lambda: dict(roots=[a.root, b.root], tested_wrong_owners_and_roots=4,
                                    draw_004=development(a, b)))
    plan = Scenario(a.seed, a.advance.seed)
    ref = owner(a)
    # Independent owners and fork IDs are model inputs, never forged database revisions.
    scopes = dict(reference=ref, other_saved=owner(b), other_run=replace(ref, run="independent-run"),
                  independent=replace(ref, run="independent-run", branch="independent-branch"),
                  fork=replace(ref, branch="fork-branch"))
    record("matrix", lambda: matrix(a, b, scopes, plan))
    record("negative", lambda: negative(a, b, scopes, plan))
    record("ranking_ties", lambda: ranking_probe(a, scopes, plan))
    record("health", lambda: health_probe(a))
    record("draw", lambda: draw_probe(a))
    record("match", lambda: match_probe(a))
    record("profile", lambda: arrival_probe(plan))
    assert base.sha(fax.SOURCE) == base.DB_HASH
    assert not FAILED, FAILED


if __name__ == "__main__":
    main()
