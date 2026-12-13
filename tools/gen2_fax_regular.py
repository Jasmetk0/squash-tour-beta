"""Resume the original v5 from the confirmed W3 entry boundary, never the older v4 W7."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import resource
import shutil
import time
from uuid import NAMESPACE_URL, uuid5

from tools.gen2_fax_w2 import sha, source_identity
from beta_engine.experiment_gen2.internal import configure_internal_runtime

configure_internal_runtime()

from beta_engine.application.calendar_tour_service import CalendarTourCommand
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_global_slots import next_schedule
from beta_engine.domain.tournaments.calendar_tour import turn_pro_home_opportunities
from beta_engine.domain.tournaments.opening_main import REGULAR_SCOPE
from beta_engine.experiment_gen2.fax_regular_sources import batch_from, no_application_slot, previous, sources
from beta_engine.experiment_gen2.l5audit import replay_audit
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
from beta_engine.experiment_gen2.saved_draw import adoption_inputs, pending_entry

ROOT = Path("fax-verification")
SOURCE = ROOT / "seed.db"
STORE = ROOT / "migrated.db"
CONTROL = ROOT / "control.db"
REPORT = ROOT / "weeks.json"


def log(key, value):
    print("V5_" + key, json.dumps(value, ensure_ascii=True), flush=True)


def state_hashes(rt):
    life, _ = rt._native_inputs()
    return {
        "head": rt.head_id, "root": rt.head_root, "checkpoint": rt.cp_fp, "tour": rt.tour_fingerprint,
        "ranking": rt.state.rankings[-1].fingerprint,
        "players": canonical_hash([p.model_dump(mode="json") for p in rt.cp.players]),
        "lifecycle": life.fingerprint, "health": rt.state.transitions[-1].health_fingerprint,
        "turn_pro": canonical_hash([d.model_dump(mode="json") for d in rt.state.transitions[-1].turn_pro_decisions]),
    }


def proposal(rt, action, name, data=None, edition=None):
    return CalendarTourCommand(
        action=action, command_id=name, edition_id=edition, data=data or {}, seed=231,
        expected_saved_head=rt.head_id, expected_checkpoint_fingerprint=rt.cp_fp,
        expected_tour_fingerprint=rt.tour_fingerprint, operator_label="Admin",
        audit_reason="Continue reviewed internal v5 calendar after the real W2 slot",
    )


def reject(rt, cmd):
    before = rt.tour_view()
    try:
        rt.preview(cmd)
    except ValueError:
        assert before == rt.tour_view()
    else:
        raise AssertionError(f"Unexpectedly permitted {cmd.action}")


def apply(rt, cmd):
    preview = rt.preview(cmd)[0]
    request = dict(command=cmd.model_dump(mode="json"),
                   expected_preview_fingerprint=preview["preview_fingerprint"], explicit_confirmation=True)
    if cmd.action == "resolve-live-entry":
        assert preview == rt.preview(cmd)[0]
        before = rt.tour_view()
        try:
            rt.execute(dict(request, expected_preview_fingerprint="0" * 64))
        except ValueError:
            assert rt.tour_view() == before and not rt.pending
        else:
            raise AssertionError("Unexpected stale confirmation success")
    result = rt.execute(request)
    # The first transition carries tuple-valued ages. Committed receipts
    # are decoded from JSON. Compare every response byte in wire form.
    frozen = rt.tour_view(), len(rt.pending)
    duplicate = rt.execute(request)
    assert frozen == (rt.tour_view(), len(rt.pending))
    assert json.dumps(duplicate, sort_keys=True, ensure_ascii=False, allow_nan=False) == json.dumps(
        result, sort_keys=True, ensure_ascii=False, allow_nan=False
    ), (cmd.command_id, canonical_hash(duplicate), canonical_hash(result))
    return result


def save(rt, ids):
    before = rt.head_id
    receipt = rt.save(next(ids))
    assert rt.head_id == receipt["revision_id"] != before and not rt.pending


def resolve(rt, due, persist):
    ready = pending_entry(rt)["pending_opening_entry"]
    reject(rt, proposal(rt, "transition", "before-entry"))
    reject(rt, proposal(rt, "next-slot", "slot-before-entry"))
    reject(rt, proposal(rt, "resolve-live-entry", ready["command_id"], dict(REGULAR_SCOPE, players=[])))
    result = apply(rt, proposal(rt, "resolve-live-entry", ready["command_id"], REGULAR_SCOPE))
    entry = result["entry"]
    assert entry["main_opened"] == list(due["main_open"])
    assert [r["event_id"] for r in entry["main_closed"]] == list(due["main_close"])
    assert [r["event_id"] for r in entry["announcements"]] == list(due["announcement"])
    assert set(entry["fields"]) == set(due["qualification"])
    assert all(r["ranking"] == rt.state.rankings[-1].fingerprint for r in entry["main_closed"])
    assert all(r["ranking"] == rt.ranking_at(rt.state.week.ordinal - 1).fingerprint
               for r in entry["fields"].values())
    if due["main_open"] or due["qualification"]:
        batch = batch_from(rt.state.receipts[-1], rt.state.week, rt.run_id, rt.branch_id)
        validated = len(batch.submissions)
        assert validated
    else:
        no_application_slot(rt.state.receipts[-1], rt.state.week, rt.run_id, rt.branch_id, sources(rt)[2])
        validated = 0
    summary = {
        "validated": validated, "main_closed": {r["event_id"]: r["count"] for r in entry["main_closed"]},
        "fields": {eid: [v["main"], v["qualification"]] for eid, v in entry["fields"].items()},
        "notices": list(due["announcement"]), "entry": canonical_hash(entry),
    }
    # Compare in-memory observations with the reloaded report without losing types.
    assert json.loads(json.dumps(summary, allow_nan=False)) == summary
    persist()
    assert not pending_entry(rt)
    log("ENTRY", summary)
    return summary


def adopt(rt, required, persist):
    for eid in required:
        reject(rt, proposal(rt, "next-slot", "slot-before-complete-draw"))
        plans = adoption_inputs(rt)
        assert eid in {p["event_id"] for p in plans}, (eid, plans)
        plan, = [p for p in plans if p["event_id"] == eid]
        reject(rt, proposal(rt, "adopt-saved-draw", f"wrong-{eid}", dict(plan, source_plan_fingerprint="0"*64)))
        result = apply(rt, proposal(rt, "adopt-saved-draw", f"v5-draw-{eid}", plan))
        assert result["adopted_source_plan_fingerprint"] == plan["source_plan_fingerprint"]
        persist()
        adopted = rt.history_edition(eid)
        assert adopted.draw is not None
        if int(eid[-3:]) >= 9:
            binding = adopted.canonical_binding
            proof = binding.live_qualification
            assert proof.draw == rt.state.week and proof.verify(binding) == adopted.edition.announcement_week
            assert proof.official_fingerprint == rt.ranking_at(proof.closing.ordinal).fingerprint
            assert proof.qualification_receipt == canonical_hash(
                previous(rt, proof.qualification).model_dump(mode="json")
            )
        log("DRAW", eid)


def play(rt, due, persist):
    current = rt.state.week
    ids, slots, rallies, logs = set(), [], 0, []
    mandatory = {a.edition.edition_id for a in rt.state.editions if a.edition.week == current}
    if current.week == 3:
        assert mandatory == {"FAX-ACCEPT-WT-004"}
    else:
        assert mandatory == set(due["play"])
    while True:
        number, rows, _ = next_schedule(rt.state, rt.cp)
        if not rows:
            break
        assert number not in slots and len(slots) < 10
        assert {a.edition.edition_id for a, _, _ in rows} <= mandatory
        slots.append(number)
        result = apply(rt, proposal(rt, "next-slot", f"v5-w{current.week}-slot-{number}"))
        selected = result["impact"]["selected_match_ids"]
        assert selected and not ids.intersection(selected)
        ids.update(selected)
        slot = rt.cp.events[-1]
        assert slot.number == number and not slot.remaining
        assert {m.match_id for m in slot.accepted} == set(selected)
        rallies += sum(len(m.result.rally_log.events) for m in slot.accepted)
        logs.append(slot.fingerprint)
    assert len(ids) == sum(35 if int(eid[-3:]) % 2 else 51 for eid in mandatory)
    persist()
    results = confirm_results(rt, sorted(mandatory), persist)
    assert not rt.transition_blockers(season=False)
    return dict(matches=len(ids), slots=slots, results=results, rallies=rallies, slot_hash=canonical_hash(logs))


def confirm_results(rt, editions, persist):
    """Each result needs its own Saved Tour authority, including co-scheduled editions."""
    results = {}
    for index, eid in enumerate(editions):
        assert not rt.pending and rt.signed == rt.state
        played = rt.history_edition(eid)
        assert played.tournament_fingerprint and not played.result_confirmed
        results[eid] = played.tournament_fingerprint
        apply(rt, proposal(rt, "confirm-result", f"v5-confirm-{eid}", edition=eid))
        assert rt.history_edition(eid).result_confirmed
        if index + 1 < len(editions):
            check_unsaved_confirmation(rt, editions[index + 1])
        persist()
        assert rt.history_edition(eid).result_confirmed
    return results


def check_unsaved_confirmation(rt, eid):
    """Regression for W4: previewing 006 before saving 005 must leave its draft intact."""
    assert len(rt.pending) == 1 and not rt.history_edition(eid).result_confirmed
    before = rt.tour_view(), rt.draft_link, len(rt.pending)
    try:
        rt.preview(proposal(rt, "confirm-result", f"v5-confirm-{eid}", edition=eid))
    except ValueError as exc:
        assert str(exc) == "Manual Save of the configured Tour authority is required first"
    else:
        raise AssertionError(f"Confirmation of {eid} did not require a separate Save")
    assert before == (rt.tour_view(), rt.draft_link, len(rt.pending))
    log("SAVE_REQUIRED", eid)


def home_check(rt):
    """Regression #2134. Compare the archived and retained-receipt views against all notices."""
    week = rt.state.week
    target = entry_position(week.calendar, week.ordinal + 1)
    countries = {p.player_id: p.country_code for p in rt.world.players}
    prior = tuple(previous(rt, entry_position(week.calendar, o)) for o in range(week.ordinal))
    full = rt.state.model_copy(update={"receipts": (*prior, *rt.state.receipts)})
    visible = turn_pro_home_opportunities(rt.state, target, countries)
    assert turn_pro_home_opportunities(full, target, countries) == visible
    public = [*prior[0].result["entry"]["preannounced_hosts"], prior[0].result["entry"]["opening_public_event"]]
    for r in full.receipts:
        public.extend(r.result.get("entry", {}).get("announcements", []))
    hosts = {n["host_country"] for n in public if n["play_week"]["week"] >= target.week}
    assert visible == {pid: True for pid, c in countries.items() if c in hosts}
    return visible


def fixed_ids(number):
    """Reuse recorded Save inputs, then allocate distinct IDs for the new trial only."""
    recorded = json.loads(Path("tools/gen2_fax_reviewed_ids.json").read_text())["weeks"]
    if str(number) in recorded:
        yield from recorded[str(number)]
        return
    assert 14 <= number <= 60
    for index in range(10):
        key = f"squash-tour-beta/fax-v5/overnight-20261213/{number}/{index}"
        yield "gen2-saved-" + uuid5(NAMESPACE_URL, key).hex


def week(rt, ids=None):
    revisions = []
    save_durations = []

    def persist():
        before = time.perf_counter()
        save(rt, ids)
        save_durations.append(time.perf_counter() - before)
        revisions.append(rt.head_id)

    started = time.perf_counter()
    pos = rt.state.week
    ready = pending_entry(rt)["pending_opening_entry"]
    assert ready["supported"] and ready["week"] == pos.week
    due = ready["operations"]
    log("DUE", [pos.week, due])
    entry = resolve(rt, due, persist)
    adopt(rt, due["draw"], persist)
    played = play(rt, due, persist)
    opportunities = home_check(rt)
    if pos.week == 3:
        played["before_development"] = {
            "checkpoint": rt.cp_fp,
            "source": rt.history_edition("FAX-ACCEPT-WT-004").canonical_binding.saved_revision_id,
            "players": canonical_hash([p.model_dump(mode="json") for p in rt.cp.players]),
            "matches": canonical_hash([
                match.result.model_dump(mode="json") for slot in rt.cp.events
                for match in getattr(slot, "accepted", ())
            ]),
        }
    apply(rt, proposal(rt, "transition", f"v5-transition-w{pos.week}"))
    persist()
    transition = rt.state.transitions[-1]
    absolute = 36 + pos.week
    calendar_position = pos.calendar_position
    assert (calendar_position.calendar_year, calendar_position.year_week) == (
        2000 + (absolute - 1) // 61, (absolute - 1) % 61 + 1
    )
    assert len({p.player_id for p in rt.cp.players}) == len(rt.cp.players) > 0
    if pos.week == 60:
        assert rt.state.week.week == 61
        assert not pending_entry(rt)["pending_opening_entry"]["supported"]
    assert transition.target_week == rt.state.week and transition.completed_week == pos
    assert rt.state.rankings[-1].fingerprint == transition.ranking_fingerprint
    for decision in transition.turn_pro_decisions:
        if decision.evidence is not None:
            assert decision.evidence.home_opportunity == (decision.player_id in opportunities)
    summary = {
        "week": pos.week, "population": len(rt.cp.players), "entry": entry, "revision_ids": revisions, "draws": list(due["draw"]), **played,
        "opportunities": len(opportunities), "opportunity_hash": canonical_hash(opportunities),
        "new_pros": len(transition.turn_pro_decisions),
        "new_state": state_hashes(rt), "elapsed": time.perf_counter() - started,
        "rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }
    log("SAVE_SECONDS", [pos.week, save_durations])
    log("WEEK", summary)
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--until", type=int, default=10)
    parser.add_argument("--control", action="store_true")
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    prior = json.loads((ROOT / "verified.json").read_text())
    assert prior["history"] == "v5" and prior["input"] == sha(SOURCE)
    run, branch, _, _ = source_identity(SOURCE, "v5")
    if args.replay:
        report = json.loads(REPORT.read_text())
        with closing(L5Store(STORE, run_id=run)) as store:
            with closing(L5Runtime.open(store, run, branch, semantic=True)) as rt:
                assert state_hashes(rt) == report["weeks"][-1]["new_state"] and not rt.pending
                expected = rt.receipts_total() - report["base_receipts"] + prior["replay"]["steps"]
                final = rt.head_id
                assert rt.cp.week.week == args.until + 1
                log("RESTART", [rt.cp.week.week, expected, final])
            before = time.perf_counter()
            replay = replay_audit(store, run, branch, from_anchor=False)
            log("REPLAY_SECONDS", time.perf_counter() - before)
            assert replay["head"] == final and replay["steps"] == expected
            assert replay["anchor"] == "not-used" and replay["started_at"] == prior["migration"]["revision_id"]
            assert replay["revisions"] == prior["replay"]["revisions"] + sum(
                len(row["revision_ids"]) for row in report["weeks"]
            )
            assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        report["replay"] = replay
        report["db_bytes"] = STORE.stat().st_size
        REPORT.write_text(json.dumps(report, indent=2))
        log("VERIFIED", replay)
        return
    run_segment(args, prior, run, branch)


def play_segment(database, run, branch, *, prior, report, until, control=False):
    with closing(L5Store(database, run_id=run)) as store:
        before = time.perf_counter()
        with closing(L5Runtime.open(store, run, branch, semantic=True)) as rt:
            log("COLD_OPEN", [rt.cp.week.week, time.perf_counter() - before])
            if control:
                rt.reuse_result_bytes = False
            assert rt.k27_enabled and rt.reuse_result_bytes != control
            if control or not report:
                assert rt.head_id == prior["replay"]["head"] and rt.cp_fp == prior["play"]["checkpoint"]
                assert rt.tour_fingerprint == prior["play"]["tour"] and rt.cp.week.week == 3
            else:
                assert state_hashes(rt) == report["weeks"][-1]["new_state"] and not rt.pending
            if not report:
                report = {"base_receipts": rt.receipts_total(), "weeks": [], "input_w3": sha(CONTROL)}
            for number in range(rt.cp.week.week, until + 1):
                assert rt.state.week.week == number
                if control:
                    expected = report["weeks"][number - 3]
                    ids = iter(expected["revision_ids"])
                    actual = week(rt, ids=ids)
                    assert next(ids, None) is None
                    assert observations(actual) == observations(expected), (
                        number, [k for k in observations(actual) if expected[k] != actual[k]]
                    )
                    assert json.dumps(observations(actual), sort_keys=True, allow_nan=False) == json.dumps(
                        observations(expected), sort_keys=True, allow_nan=False
                    ), number
                else:
                    trial_ids = fixed_ids(number)
                    measured = week(rt, ids=trial_ids)
                    if number <= 13:
                        assert next(trial_ids, None) is None
                    report["weeks"].append(measured)
                    REPORT.write_text(json.dumps(report, indent=2))
            assert rt.state.week.week == until + 1
            if control:
                log("PAIRED", {
                    "input": report["input_w3"], "through": until, "head": rt.head_id,
                    "players": report["weeks"][until-3]["new_state"]["players"],
                    "root": rt.head_root, "verified": list(observations(actual)),
                })
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        mode = os.environ["SQUASH_GEN2_CPP_CANONICAL"]
        stats = dict(store.serial_encoding_stats)
        log("HYBRID", [mode, until, stats])
        if mode in ("on", "verify"):
            assert stats["calls"] > 0
            if mode == "verify":
                assert stats["verified"] == stats["calls"]


def observations(summary):
    return {key: value for key, value in summary.items() if key not in {"elapsed", "rss_kib"}}


def run_segment(args, prior, run, branch):
    report = json.loads(REPORT.read_text()) if REPORT.is_file() else {}
    if args.control:
        assert report and args.until == report["weeks"][-1]["week"]
        assert sha(CONTROL) == report["input_w3"]
        play_segment(CONTROL, run, branch, prior=prior, report=report, until=args.until, control=True)
        report["paired_through"] = args.until
        REPORT.write_text(json.dumps(report, indent=2))
        return
    if not report:
        journal = Path(str(STORE) + "-wal")
        assert not journal.exists() or journal.stat().st_size == 0
        assert not CONTROL.exists()
        shutil.copyfile(STORE, CONTROL)
        assert sha(STORE) == sha(CONTROL)
    play_segment(STORE, run, branch, prior=prior, report=report, until=args.until)


if __name__ == "__main__":
    main()
