"""Scoped, opt-in post-migration FAX commands on the L5 journal.

Only the marked disposable calendar is supported. Stage the notice in the
transition being committed. Never edit a prior transition or the v4 Edition.
"""

from __future__ import annotations

import os
from copy import deepcopy
from dataclasses import dataclass
from typing import Literal

from beta_engine.application.calendar_package_run_adapter import (
    CalendarPackageRunAdapter,
)
from beta_engine.application.calendar_tour_service import (
    CalendarTourCommand,
    CalendarTourCommit,
)
from beta_engine.application.native_full_simulation_closure import saved_native_closure
from beta_engine.domain.players.turn_pro import require_professional_for_entry
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.application_submission_authority import (
    TournamentApplicationSubmissionAuthority as Submission,
)
from beta_engine.domain.tournaments.application_submission_authority import (
    TournamentApplicationSubmissionBatchAuthority as Batch,
)
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarTourReceipt,
    CalendarTourTransition,
)
from beta_engine.experiment_gen2.fax_draw import (
    KEY,
    PACKAGE,
    SUBS,
    adopt,
    materialize,
    position,
    saved_plan,
)
from beta_engine.experiment_gen2.fax_provisional import active_applications, main_review
from beta_engine.experiment_gen2.fax_repair import check_withdrawals, repair_review
from beta_engine.experiment_gen2.fax_rows import SLOT, SavedRows
from beta_engine.experiment_gen2.fax_windows import (
    CHAIN,
    EVENT_WEEK,
    LEGACY,
    OVERLAP,
    OVERLAP_WEEKS,
    TARGETS,
    checked_parts,
    concurrent,
    select,
    single_action,
    target_week,
    windows,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from beta_engine.infrastructure.db.tournament_application_submissions import (
    load_saved_application_submissions,
    record_valid_application_submission_batch,
)

STAGES = windows((13, 20))
CHAIN_STAGES = windows(TARGETS)
DUE = concurrent(OVERLAP)
DUE_STAGES = {week: single_action(group) for week, group in DUE.items()}
ACTIONS = {*STAGES.values(), "fax-window", "adopt-saved-draw"}


class FaxCommand(CalendarTourCommand):
    action: Literal[
        "fax-main", "fax-close-main", "fax-qualification", "fax-draw", "fax-window", "adopt-saved-draw"
    ]


class FaxCommit(CalendarTourCommit):
    command: FaxCommand


@dataclass
class Calendar:
    calendar: object
    events: dict
    submissions: tuple = ()
    last_week: int = 14
    chain: bool = False
    overlap: bool = False

    @property
    def stages(self):
        if self.overlap:
            return DUE_STAGES
        return CHAIN_STAGES if self.chain else STAGES

    def operations(self, week):
        if self.overlap:
            return DUE.get(week, {})
        if week not in self.stages:
            return {}
        return {self.stages[week]: target_week(self.stages, week)}

    def ids(self, target):
        return tuple(eid for eid, event in self.events.items() if event.season_week == target)

    def notices(self, week):
        return [
            {
                "edition_id": eid,
                "name": self.events[eid].event_name,
                "event": self.events[eid].model_dump(mode="json"),
                "package": self.calendar.run_package_state_fingerprint,
                "projection": self.calendar.fingerprint,
            }
            for eid in self.ids(week + 8)
        ]

    def refresh(self, rt):
        all_rows = load_saved_application_submissions(rt.payload, run_id=rt.run_id, branch_id=rt.branch_id)
        self.submissions = tuple(s for s in all_rows or () if s.event_id in self.events)


def load(rt):
    raw = rt.payload["content"].get(PACKAGE) or {}
    marked = any(
        p.get("provenance", {}).get("adapter") in (LEGACY, CHAIN)
        for p in raw.get("state", {}).get("package_versions", [])
    )
    if not marked and KEY not in rt.payload["content"]:
        return None
    if (
        not marked
        or os.getenv("G2_FAX_V4") != "1"
        or not rt.k27_enabled
        or rt.pointer_id != rt.branch_id
        or rt.clock.start_year != 2000
        or rt.clock.weeks_per_year != 61
    ):
        raise ValueError("FAX needs its marked calendar, G2_FAX_V4=1, K-27 and an owned L5 root")
    packages = load_saved_run_package_state(rt.payload, run_id=rt.run_id, branch_id=rt.branch_id)
    (version,) = (v for v in packages.package_versions if v.package_id == "calendar-2000-2001")
    selected = version.provenance["selected"]
    adapter = version.provenance["adapter"]
    overlap = adapter == CHAIN and selected == sorted(OVERLAP_WEEKS)
    if overlap and os.getenv("G2_FAX_WINDOWS") != "1":
        raise ValueError("Simultaneous FAX decisions require G2_FAX_WINDOWS=1")
    chain = not overlap and select(adapter, selected, enabled=os.getenv("G2_FAX_CHAIN") == "1")
    if any(
        e.provenance != "package" or e.content_fingerprint != e.source_baseline_fingerprint
        for e in packages.entities
        if e.source_package_id == version.package_id
    ):
        raise ValueError("FAX requires unmodified Run package entities")
    calendar = CalendarPackageRunAdapter.project_calendar(packages, package_id="calendar-2000-2001")
    events = {e.event_id: e for e in calendar.calendar.events if e.event_id in selected}
    if set(events) != set(selected):
        raise ValueError("Incomplete FAX calendar")
    for eid, event in events.items():
        target = (OVERLAP_WEEKS if overlap else EVENT_WEEK)[eid]
        geometry = ("GOLD", 24, 16) if int(eid[-3:]) % 2 else ("PLATINUM", 32, 24)
        if (
            (event.category, event.main_draw_size, event.qualification_draw_size) != geometry
            or (event.ranking_status, event.season_week, str(event.season)) != ("ranked", target, "2000/2001")
            or event.event_level_overrides["native_announcement_week"]
            != position(rt, target - 8).model_dump(mode="json")
        ):
            raise ValueError("Unexpected FAX event or timing")
    last = 61 if chain else (21 if os.getenv("G2_FAX_W21") == "1" else 14)
    fax = Calendar(calendar, events, last_week=28 if overlap else last, chain=chain, overlap=overlap)
    if rt.cp.week.season_index and not (chain and (rt.cp.week.season_index, rt.cp.week.week) == (1, 1)):
        raise ValueError("FAX continuation ends at the first season boundary")
    if rt.cp.week.week > fax.last_week:
        raise ValueError("FAX continuation past W14 requires G2_FAX_W21=1")
    fax.refresh(rt)
    return fax


def preview_transition(rt, preview, successor):
    week = rt.cp.week.week
    if rt.fax.chain:
        if rt.cp.week.season_index:
            raise ValueError("FAX chain ends at S1W1")
        if week == 61 and not rt.pending:
            verify(rt)
            return
    if week >= rt.fax.last_week or rt.pending:
        raise ValueError(f"FAX scope ends at W{rt.fax.last_week} and requires a Saved week before transition")
    if week in rt.fax.stages and f"fax-w{week}" not in rt.receipt_ids:
        raise ValueError("Missing reviewed FAX stage before transition")
    if week in rt.fax.stages:
        verify(rt)
    if "fax-draw" in rt.fax.operations(week) and not all(rt.history_edition(eid) for eid in rt.fax.ids(week + 1)):
        raise ValueError(f"Each Saved FAX draw must be adopted before W{week + 1}")
    notices = rt.fax.notices(successor.week.week)
    if notices:
        preview["impact"]["fax_announcements"] = notices
        preview.pop("preview_fingerprint")
        preview["preview_fingerprint"] = canonical_hash(preview)


def stage_notices(rt, tour):
    """Complete only the new transition, before L5 validates and journals it."""
    notices = rt.fax.notices(tour.week.week)
    if not notices:
        return tour
    tr = tour.transitions[-1]
    if (
        tr.target_week != tour.week
        or tr.completed_week != rt.cp.week
        or tour.receipts[-1].result["impact"]["fax_announcements"] != notices
    ):
        raise ValueError("Unreviewed FAX notice")
    event = dict(
        tr.public_event,
        fax_announcements=notices,
        announced_edition_ids=[
            *tr.public_event["announced_edition_ids"],
            *(n["edition_id"] for n in notices),
        ],
    )
    finished = tr.model_copy(update={"public_event": event})
    return tour.model_copy(update={"transitions": (*tour.transitions[:-1], finished)})


def _saved_sources(rt):
    """Look up the Save immediately after each reviewed HEAD on this exact path."""
    headers = {}
    rid, root = rt.head_id, rt.head_root
    while rid is not None:
        header = rt.store.read_header(rt.run_id, rid, root)
        if (
            header["branch_id"] != rt.branch_id
            or header["sporting_branch_id"] != rt.branch_id
            or header["components"][PACKAGE] != rt.manifest_digests[PACKAGE]
        ):
            raise G2IntegrityError("Foreign FAX history or changed Run calendar")
        headers[header["parent_revision_id"]] = header
        if header["kind"] == "g2_l5_migration":
            if KEY in header["components"]:
                raise G2IntegrityError("FAX cannot import a prepared draw")
            return headers
        rid, root = header["parent_revision_id"], header["parent_root"]
    raise G2IntegrityError("FAX requires its original L5 migration")


def _committed(rt, headers, receipt):
    command = receipt.request["command"]
    header = headers.get(command["expected_saved_head"])
    if (
        header is None
        or len(header["steps"]) != 1
        or rt.store.get_blob(header["steps"][0]) != u_text(receipt.request)
    ):
        raise G2IntegrityError("FAX receipt does not match the reviewed Saved step")
    parent = rt.store.read_header(rt.run_id, header["parent_revision_id"], header["parent_root"])
    if (
        command["expected_tour_fingerprint"] != parent["tour_fingerprint"]
        or command["expected_checkpoint_fingerprint"] != parent["checkpoint_fingerprint"]
    ):
        raise G2IntegrityError("FAX receipt has a different sporting source")
    return header


def _notice(rt, week, headers=None):
    transitions = rt.state.transitions
    found = next((t for t in transitions if t.target_week == position(rt, week)), None)
    if found is None:
        for digest in rt.closed["tour.transitions"].element_digests(rt.sink):
            tr = CalendarTourTransition.model_validate_json(rt.sink.get_blob(digest))
            if tr.target_week == position(rt, week):
                found = tr
                break
    notices = rt.fax.notices(week)
    if (
        not found
        or found.public_event.get("fax_announcements") != notices
        or any(found.public_event["announced_edition_ids"].count(row["edition_id"]) != 1 for row in notices)
        or rt.receipt_ids.get(found.command_id).result["impact"].get("fax_announcements") != notices
    ):
        raise ValueError("Missing or altered original public FAX announcement")
    if headers is not None:
        from beta_engine.experiment_gen2.l2 import TOUR_KEY

        header = _committed(rt, headers, rt.receipt_ids.get(found.command_id))
        manifest = rt.store.get_json(header["components"][TOUR_KEY])
        original = manifest["seqs"]["tour.transitions"]["window"][-1]
        if CalendarTourTransition.model_validate_json(rt.store.get_blob(original)) != found:
            raise G2IntegrityError("Announcement differs from its original transition Save")
    return canonical_hash(found.public_event)


def _batch(rt, week, cmd, notices=None):
    if cmd.command_id != f"fax-w{week}" or cmd.edition_id is not None:
        raise ValueError("FAX operation is outside its reviewed stage")
    due = rt.fax.operations(week)
    parts = checked_parts(due, cmd.action, cmd.data)
    proofs = {stage: notices[t - 8] if notices is not None else _notice(rt, t - 8)
              for stage, t in due.items()}
    if cmd.action == "fax-draw":
        return None
    # Retain exactly the original authority for a single operation.
    notice = proofs if cmd.action == "fax-window" else proofs[cmd.action]
    when = position(rt, week)
    life = rt.lifecycle.get(when.ordinal) or rt.history_at(when.ordinal)[0]
    roster = {p.player_id for p in life.players if p.status == "active" and p.age >= 15}
    if when == rt.cp.week and life.fingerprint != rt.state.lifecycle_fingerprint:
        raise ValueError("FAX applications require the owned current lifecycle")
    proof = canonical_hash(
        {"notice": notice, "lifecycle": life.fingerprint, "command": cmd.model_dump(mode="json")}
    )
    submissions = []
    for stage, target in due.items():
        if stage != "fax-draw":
            submissions.extend(_applications(rt, cmd, target, stage, parts[stage], when, roster, life, proof))
    # One sorted authority, one mirror write, one receipt and one Save.
    return Batch.from_submissions(tuple(submissions))


def _applications(rt, cmd, target, stage, data, when, roster, life, proof):
    events = rt.fax.ids(target)
    qualification = stage == "fax-qualification"
    keys = {"players", "wild_cards"} if qualification else {"players"}
    allowed = keys
    if rt.fax.overlap and stage == "fax-close-main" and "retract_main" in data:
        allowed = keys | {"retract_main"}
    if rt.fax.overlap and qualification and "withdraw_direct" in data:
        check_withdrawals(data, events)
        allowed = keys | {"withdraw_direct"}
    if set(data) != allowed or any(type(data[k]) is not dict or set(data[k]) != set(events) for k in keys):
        raise ValueError("FAX application batch must cover exactly the announced events")
    seen, submissions = set(), []
    for eid in events:
        players = data["players"][eid]
        if type(players) is not list or not players:
            raise ValueError("FAX requires explicit nonempty player lists")
        for pid in players:
            key = (eid, pid) if rt.fax.overlap else pid
            if type(pid) is not str or pid not in roster or key in seen:
                raise ValueError("Duplicate or ineligible FAX applicant")
            seen.add(key)
            require_professional_for_entry(life, pid, when)
            submissions.append(
                Submission(
                    schema_version="tournament_application_submission_authority.v2",
                    application_id=f"{eid}:{pid}",
                    run_id=rt.run_id,
                    branch_id=rt.branch_id,
                    event_id=eid,
                    player_id=pid,
                    entry_window="qualification" if qualification else "main",
                    submission_week=when,
                    decision_slot_ordinal=2 if when.week in (6, 7, 8) else 1,
                    nr_tie_break_token=canonical_hash(
                        {"run": rt.run_id, "branch": rt.branch_id, "player": pid}
                    ),
                    validation_authority_id=cmd.command_id,
                    validation_authority_fingerprint=proof,
                    provenance=f"Reviewed FAX entry by {cmd.operator_label}, {cmd.audit_reason}",
                )
            )
    return submissions


def _component(rt, commands, submissions):
    def identity(submission):
        eid = submission.event_id
        return (eid if rt.fax.overlap else rt.fax.events[eid].season_week, submission.player_id)

    if len({identity(s) for s in submissions}) != len(submissions):
        raise ValueError("Repeated Main or Q application")
    active, removed = active_applications(rt.fax, commands, submissions)
    rows = SavedRows()
    events = {
        eid: materialize(rt, event, active, commands, rows)
        for eid, event in rt.fax.events.items()
        if event.season_week - 7 in commands
    }
    for eid, records in removed.items():
        # Keep the original application history and the effective cut distinct.
        event = events[eid]
        event["active_main"] = event["main"]
        event["main"] = [s.fingerprint for s in submissions if s.event_id == eid and s.entry_window == "main"]
        event["retracted_main"] = records
    slots = rows.component()
    return (
        {
            "schema_version": "experiment.gen2.fax.v1",
            "run_id": rt.run_id,
            "branch_id": rt.branch_id,
            "package": rt.fax.calendar.run_package_state_fingerprint,
            "events": events,
            "slots": slots["fingerprint"] if slots else None,
        },
        slots,
    )


def verify(rt):
    """Validate all reached cuts, including closed history and each draw Save."""
    now = rt.cp.week.ordinal - rt.clock.ordinal(0, 1) + 1
    headers = _saved_sources(rt)
    weeks = sorted({event.season_week - 8 for event in rt.fax.events.values()})
    notices = {w: _notice(rt, w, headers) for w in weeks if w <= now}
    commands, submissions = {}, ()
    for week in rt.fax.stages:
        receipt = rt.receipt_ids.get(f"fax-w{week}")
        if receipt is None:
            if now > week:
                raise G2IntegrityError("Missing prior FAX receipt")
            continue
        if week > now:
            raise G2IntegrityError("Future FAX receipt")
        cmd = FaxCommit.model_validate(receipt.request).command
        header = _committed(rt, headers, receipt)
        stored = rt.store.get_json(header["components"][KEY])
        if cmd.action == "fax-window" and receipt.result["impact"].get("operations") != rt.fax.operations(week):
            raise G2IntegrityError("Simultaneous FAX operations differ from the calendar")
        if canonical_hash(stored) != receipt.result["impact"]["component"]:
            raise G2IntegrityError("Altered FAX component at an earlier cut")
        if "fax-close-main" in rt.fax.operations(week):
            from beta_engine.domain.rankings.calendar_official import (
                CalendarOfficialRankingSnapshot,
            )
            from beta_engine.experiment_gen2.l2 import TOUR_KEY

            manifest = rt.store.get_json(header["components"][TOUR_KEY])
            digest = manifest["seqs"]["tour.rankings"]["window"][-1]
            original = CalendarOfficialRankingSnapshot.model_validate_json(rt.store.get_blob(digest))
            if original != rt.ranking_at(position(rt, week).ordinal):
                raise G2IntegrityError("FAX ranking differs from its Saved opening publication")
            extra = main_review(stored["events"], rt.fax.ids(week + 6))
            for key in ("multiple_direct", "retracted_main"):
                if receipt.result["impact"].get(key) != extra.get(key):
                    raise G2IntegrityError("Main decision differs from the original application review")
            for eid in rt.fax.ids(week + 6):
                if (
                    receipt.result["impact"]["ranking"] != original.fingerprint
                    or stored["events"][eid]["direct"] != receipt.result["impact"]["direct"][eid]
                    or rt.payload["content"][KEY]["events"][eid]["direct"] != stored["events"][eid]["direct"]
                ):
                    raise G2IntegrityError("FAX Direct differs from the original Main close")
        if "fax-qualification" in rt.fax.operations(week):
            changes = repair_review(stored["events"], rt.fax.ids(week + 5))
            if receipt.result["impact"].get("repairs") != (changes or None):
                raise G2IntegrityError("Pre-draw withdrawal differs from its reviewed repair")
        commands[week] = cmd
        batch = _batch(rt, week, cmd, notices)
        if batch:
            submissions += batch.submissions
    if submissions != rt.fax.submissions:
        raise G2IntegrityError("FAX applications differ from the original decisions")
    if commands:
        expected, slots = _component(rt, commands, submissions)
        if u_text(slots) != u_text(rt.payload["content"].get(SLOT)) or (
            slots and u_text(slots) != rt.comp_texts.get(SLOT)
        ):
            raise G2IntegrityError("Saved tournament rows differ from their validated inputs")
        if (
            u_text(expected) != rt.comp_texts.get(KEY)
            or u_text(expected) != u_text(rt.payload["content"].get(KEY))
            or rt.receipt_ids.get(f"fax-w{max(commands)}").result["impact"]["component"]
            != canonical_hash(expected)
        ):
            raise G2IntegrityError("FAX authority differs from its applications, ranking or draw")
    elif KEY in rt.comp_texts or SLOT in rt.comp_texts:
        raise G2IntegrityError("FAX authority without receipts")
    for eid, event in rt.fax.events.items():
        authority = rt.history_edition(eid)
        receipt = rt.receipt_ids.get("fax-adopt-" + eid)
        if not authority and not receipt and now < event.season_week:
            continue
        if (
            not authority
            or not receipt
            or not authority.canonical_binding
            or authority.created_command_id != receipt.command_id
        ):
            raise G2IntegrityError("Missing FAX adoption evidence")
        binding = authority.canonical_binding
        plan = saved_plan(rt, eid, binding.saved_revision_id, binding.saved_content_hash)
        cmd = FaxCommit.model_validate(receipt.request).command
        expected = {
            "event_id": eid,
            "season": str(plan.source.source_event.season),
            "schedule": binding.schedule.model_dump(mode="json"),
            "source_plan_fingerprint": plan.fingerprint,
        }
        if (
            plan != binding.plan(authority.draw)
            or cmd.expected_saved_head != binding.saved_revision_id
            or cmd.action != "adopt-saved-draw"
            or u_text(cmd.data) != u_text(expected)
            or receipt.result["impact"]["source_root"] != binding.saved_content_hash
            or receipt.result["impact"]["source_plan"] != plan.fingerprint
        ):
            raise G2IntegrityError("Adoption does not reproduce the Saved draw")
    return commands


def review(rt, command):
    rt._check_head()
    cmd = FaxCommand.model_validate(command.model_dump(mode="json"))
    if (
        cmd.expected_saved_head != rt.head_id
        or cmd.expected_checkpoint_fingerprint != rt.cp_fp
        or cmd.expected_tour_fingerprint != rt.tour_fingerprint
        or cmd.edition_id is not None
        or rt.cp.week.season_index
        or rt.state.slot_cursor
        or cmd.command_id in rt.receipt_ids
        or saved_native_closure(rt.payload, branch_id=rt.branch_id, calendar=rt.clock)
    ):
        raise ValueError("Stale, duplicate or closed FAX source")
    if cmd.action != "adopt-saved-draw" and rt.pending:
        raise ValueError("Save the prior FAX step first")
    header = rt.store.read_header(rt.run_id, rt.head_id, rt.head_root)
    for name in (PACKAGE, SUBS, KEY, SLOT):
        if name in header["components"]:
            text = rt.store.get_blob(header["components"][name])
            if text != rt.comp_texts[name] or u_text(rt.payload["content"][name]) != text:
                raise ValueError("FAX input differs from its Saved revision")
    if load(rt) != rt.fax:
        raise G2IntegrityError("Altered in-memory calendar or submissions")
    commands = verify(rt)
    planned, batch, component, slots = rt.state, None, None, None
    if cmd.action == "adopt-saved-draw":
        authority = adopt(rt, cmd)
        planned = planned.model_copy(update={"editions": (*planned.editions, authority)})
        impact = {
            "edition": authority.edition.model_dump(mode="json"),
            "source_root": rt.head_root,
            "source_plan": authority.canonical_binding.source_plan_fingerprint,
            "draw": authority.draw.fingerprint,
        }
    else:
        week = rt.cp.week.week
        batch = _batch(rt, week, cmd)
        commands[week] = cmd
        component, slots = _component(rt, commands, rt.fax.submissions + (batch.submissions if batch else ()))
        impact = {
            "component": canonical_hash(component),
            "batch": batch.fingerprint if batch else None,
            "events": {eid: canonical_hash(data) for eid, data in component["events"].items()},
        }
        if "fax-close-main" in rt.fax.operations(week):
            impact["ranking"] = rt.state.rankings[-1].fingerprint
            impact["direct"] = {eid: component["events"][eid]["direct"] for eid in rt.fax.ids(week + 6)}
            impact.update(main_review(component["events"], rt.fax.ids(week + 6)))
        if "fax-qualification" in rt.fax.operations(week):
            changes = repair_review(component["events"], rt.fax.ids(week + 5))
            if changes:
                impact["repairs"] = changes
        if cmd.action == "fax-window":
            impact["operations"] = rt.fax.operations(week)
        if "fax-draw" in rt.fax.operations(week):
            impact["draw_inputs"] = {
                eid: component["events"][eid]["draw_input"] for eid in rt.fax.ids(week + 1)
            }
    preview = {
        "schema_version": "experiment.gen2.fax.preview.v1",
        "run_id": rt.run_id,
        "branch_id": rt.branch_id,
        "command": cmd.model_dump(mode="json"),
        "week": rt.cp.week.model_dump(mode="json"),
        "impact": impact,
    }
    preview["preview_fingerprint"] = canonical_hash(preview)
    return preview, planned, batch, component, slots


def check_save(rt):
    commands = [request["command"] for request, _ in rt.pending]
    if not any(cmd["action"] in ACTIONS for cmd in commands):
        return
    if commands[0]["action"] == "adopt-saved-draw":
        adopted = [c["data"]["event_id"] for c in commands if c["action"] == "adopt-saved-draw"]
        if len(adopted) != len(commands) or sorted(adopted) != sorted(rt.fax.ids(rt.cp.week.week + 1)):
            raise ValueError("Save the complete set of adoptions together against the draw HEAD")
        verify(rt)
    elif len(commands) != 1:
        raise ValueError("FAX cuts require individual Saves")


def execute(rt, raw, journal):
    rt._check_head()
    if raw.get("explicit_confirmation") is not True:
        raise ValueError("Explicit FAX confirmation required")
    request = FaxCommit.model_validate(raw)
    cmd = request.command
    raw = request.model_dump(mode="json")
    found = rt.receipt_ids.get(cmd.command_id)
    if found:
        if u_text(found.request) != u_text(raw):
            raise ValueError("FAX command ID collision")
        return deepcopy(found.result)
    with rt._step_scope():
        preview, planned, batch, component, slots = review(rt, cmd)
        if preview["preview_fingerprint"] != request.expected_preview_fingerprint:
            raise ValueError("Stale FAX confirmation")
        result = {"command_id": cmd.command_id, "impact": preview["impact"]}
        receipt = CalendarTourReceipt(command_id=cmd.command_id, request=raw, result=result)
        tour = rt._validate_tour(planned.model_copy(update={"receipts": (*planned.receipts, receipt)}))
        try:
            if batch:
                record_valid_application_submission_batch(rt.mirror.session, batch)
                rt.mirror.session.flush()
            change = rt._increment(tour, {}, cmd)
            if component:
                change[KEY] = {"text": u_text(component)}
            if slots and rt.comp_texts.get(SLOT) != u_text(slots):
                change[SLOT] = {"text": u_text(slots)}
            if journal:
                rt._journal(raw, change)
            rt.mirror.session.commit()
        except BaseException:
            rt.mirror.session.rollback()
            rt._mirror_seen.clear()
            raise
    rt._accept(tour, {}, change)
    rt.pending.append((raw, change))
    rt.draft_version += 1
    return deepcopy(result)
