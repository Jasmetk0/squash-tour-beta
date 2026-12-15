"""Internal v5-only W2 confirmation on the recorded simultaneous opening.

The two Q choices use the W1 Official. The 011 closing uses W2. The 012
decision knows its own public W1 announcement, never a future ranking.
"""
from types import SimpleNamespace
import json

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.fax_first_live_qualification import nominate_next_below_cut
from beta_engine.application.fax_opening_history import (
    HISTORY, OPENING_MAIN, confirmed_opening_mains, regular_entry_sources, window_choices,
)
from beta_engine.application.fax_opening_main_review import _reviewed_yw36
from beta_engine.application.fax_opening_week import restore_main_cuts
from beta_engine.application.native_entry_validation import (
    NativeEntryResolution, field_applications, require_active_professional, validate_native_decisions,
)
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.core import DeterministicRng
from beta_engine.domain.entries import EntryEngine, EntryTarget, EntryTuningConfig
from beta_engine.domain.players.prestart_turn_pro import historical_professionals
from beta_engine.domain.players.turn_pro import require_professional_for_entry
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldResolver
from beta_engine.domain.tournaments.fax_reference_player_draw import fax_reference_entry_capacity
from beta_engine.domain.tournaments.opening_main import opening_publication
from beta_engine.domain.tournaments.prestart_entry import edition_version
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority
from beta_engine.domain.tournaments.run_entry_decision_slot import EntryDecisionEvidence
from beta_engine.experiment_gen2.saved_draw import first_receipt, pending_entry
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state

SCOPE = {"scope": "fax-second-week.v1"}
NEW_MAIN = "FAX-ACCEPT-WT-012"


def _main_players(life, players, pros, rows):
    for row in rows:
        require_professional_for_entry(life, row.player_id, row.submission_week,
                                       historical=pros[row.player_id])
        player = require_active_professional(life, players, row.player_id)
        if row.nr_tie_break_token != player.tie_break_token:
            raise ValueError("Historical NR identity changed")


def _main_rows(closure, binding, play, week, original):
    if binding.timing.resolve(play)["qualification_close"] != week:
        raise ValueError("Wrong Qualification clock")
    rows = [s for s in original if s.event_id == closure["event_id"]]
    if (not rows or len(rows) != closure["archived_main_count"]
            or canonical_hash(sorted(s.fingerprint for s in rows)) != closure["archived_main_fingerprint"]):
        raise ValueError("Wrong archived Main source")
    return rows


def historical_mains(rt, opening, packages, life):
    """Match complete decisions to frozen submissions, with no second Main application."""
    closures = opening["main_closures"]
    if tuple(item["event_id"] for item in closures) != OPENING_MAIN[:2]:
        raise ValueError("Missing or repeated opening Main closure")
    scope = dict(run_id=rt.run_id, branch_id=rt.branch_id)
    final, original = _reviewed_yw36(rt.payload, scope)
    if final.fingerprint != opening["historical_slot_fingerprint"]:
        raise ValueError("Historical W1 validation source changed")
    pros = historical_professionals(packages)
    bindings = confirmed_opening_mains(packages, life.week.calendar)
    players = {p.player_id: p for p in life.players}
    mains = {}
    for closure in closures:
        eid = closure["event_id"]
        binding, play = bindings[eid]
        rows = _main_rows(closure, binding, play, life.week, original)
        _main_players(life, players, pros, rows)
        mains[eid] = rows
    return mains, pros


def live_roster(pros, state, life):
    """Include actual professionals entering at W2, using the signed transition."""
    transition, = state.transitions
    if transition.target_week != life.week:
        raise ValueError("Missing transition to the active Entry week")
    active = {p.player_id for p in life.players if p.status == "active" and p.tour_entry_week is not None}
    roster = {pid: p for pid, p in pros.items() if pid in active}
    for decision in transition.turn_pro_decisions:
        if decision.player_id in roster or decision.effective_week != life.week:
            raise ValueError("Duplicate or mistimed live Turn Pro")
        if decision.player_id in active:
            roster[decision.player_id] = SimpleNamespace(
                effective=decision.effective_week, fingerprint=decision.fingerprint,
            )
    if set(roster) != active:
        raise ValueError("Incomplete professional roster at W2")
    return roster


def decisions(world, life, entities, packages, roster, mains):
    occupied = {s.player_id for rows in mains.values() for s in rows}
    windows = ((EntryTarget.QUALIFICATION, OPENING_MAIN[:2], occupied),
               (EntryTarget.MAIN, (NEW_MAIN,), set()))
    return window_decisions(world, life, entities, packages, roster, windows)


def window_decisions(world, life, entities, packages, roster, windows):
    version, = [v for v in packages.package_versions if v.package_id == HISTORY]
    tuning = EntryTuningConfig.model_validate(version.provenance["tuning"])
    countries = WorldPackageRunAdapter.project_countries(
        packages, package_id=world.world_package_id
    ).countries
    country = {c.code: c for c in countries}
    choices = []
    for target, ids, excluded in windows:
        events = [entities[eid][1] for eid in ids]
        engine = EntryEngine(rng=DeterministicRng(world.bootstrap_seed), tuning=tuning)
        for player, decision, source in window_choices(
            world, life, roster, country, events, engine, life.week, target, excluded,
            check_retirement=True,
        ):
            choices.append(EntryDecisionEvidence(
                event_id=decision.event_id, player_id=player.player_id,
                target=target.value, source_decision_fingerprint=canonical_hash(source),
            ))
    return tuple(sorted(choices, key=lambda d: (d.event_id, d.player_id, d.target)))


def close_main(opening, state, command, expected):
    resolved = NativeEntryResolution.model_validate_json(json.dumps(opening["validation"]))
    batch = resolved.to_validated_entry_slot().to_submission_batch()
    if batch is None or batch.fingerprint != opening["submission_batch_fingerprint"]:
        raise ValueError("W1 Main batch changed")
    eid = OPENING_MAIN[2]
    main = [s for s in batch.submissions if s.event_id == eid and s.entry_window == "main"]
    if len(main) != opening["main_opening"]["application_count"] or not main:
        raise ValueError("W1 decisions for 011 are incomplete")
    current = TournamentRankingSnapshotAuthority(
        schema_version="tournament_ranking_snapshot_authority.v2",
        run_id=state.run_id, branch_id=state.branch_id, event_id=eid,
        ranking_week=state.week, ranking_snapshot=state.rankings[-1],
        adopted_by_command_id=command.command_id,
    )
    if current.ranking_snapshot_fingerprint != expected:
        raise ValueError("011 must close on the original W2 publication")
    return {"event_id": eid, "count": len(main), "ranking": expected,
            "applications": canonical_hash(sorted(s.fingerprint for s in main)),
            "authority": current.fingerprint}


def close_pair(cuts, mains, batch, life, entities):
    fields = {}
    committed = set()
    for eid, authority in cuts.items():
        new = [s for s in batch.submissions if s.event_id == eid]
        if any(s.entry_window != "qualification" for s in new):
            raise ValueError("Foreign Entry window in Qualification")
        applications = (*mains[eid], *new)
        ids = {s.player_id for s in applications}
        if committed.intersection(ids):
            raise ValueError("Simultaneous FAX commitment conflict")
        committed.update(ids)
        field = TournamentEntryFieldResolver.build_initial(
            authority=authority, applications=field_applications(applications),
            capacity=fax_reference_entry_capacity(entities[eid][1]),
        )
        wc = nominate_next_below_cut(life, field)
        fields[eid] = {"field": field.model_dump(mode="json"), "wild_cards": wc.model_dump(mode="json"),
                       "main": len(mains[eid]), "qualification": len(new),
                       "ranking": authority.ranking_snapshot_fingerprint}
    return fields


def _review_opening(rt, command):
    state = rt.signed
    pending = pending_entry(rt).get("pending_opening_entry")
    if not pending or rt.pending or rt.state != state or rt.branch_id != rt.pointer_id:
        raise ValueError("Expected the clean v5 W2 Saved opening")
    if command.data != SCOPE or command.edition_id is not None:
        raise ValueError("The opening slot accepts no client-supplied decisions")
    life, _ = rt._native_inputs()
    if life.week != state.week or life.fingerprint != state.lifecycle_fingerprint:
        raise ValueError("W2 roster differs from its Saved identity")
    return pending, life


def _main_notice(full, opening, entity):
    notice = opening_publication(full)
    if (not notice or notice["announced_edition_ids"] != [NEW_MAIN] or notice["main_open"] != pending_week(full)
            or opening["announcement_edition_version"] != edition_version(entity)):
        raise ValueError("Unannounced or modified 012")
    return notice


def _announcements(state, pending, entities, plans):
    return [
        {"event_id": plan.event_id, "week": pending_week(state),
         "edition_version": edition_version(entities[plan.event_id][0]),
         "main_open": plan.main_open.model_dump(mode="json"),
         "play_week": plan.play.model_dump(mode="json"),
         "host_country": entities[plan.event_id][1].host_country}
        for plan in plans if plan.event_id in pending["operations"]["announcement"]
    ]


def resolve(rt, command):
    state = rt.signed
    pending, life = _review_opening(rt, command)
    first = first_receipt(rt)
    full = state.model_copy(update={"receipts": (first,)})
    opening = first.result["entry"]
    packages = load_saved_run_package_state(rt.payload, run_id=rt.run_id, branch_id=rt.branch_id)
    entities, plans = regular_entry_sources(packages, state.week.calendar)
    notice = _main_notice(full, opening, entities[NEW_MAIN][0])
    cuts = restore_main_cuts(full)
    mains, pros = historical_mains(rt, opening, packages, life)
    roster = live_roster(pros, state, life)
    choices = decisions(rt.world, life, entities, packages, roster, mains)
    closing = close_main(opening, state, command, pending["main_closing_ranking"])
    context = canonical_hash([pending, closing, first.result, rt.head_id])
    resolved, batch = validate_native_decisions(
        life, choices, slot_ordinal=1,
        batch_fp=canonical_hash([d.model_dump(mode="json") for d in choices]),
        context=context, policy_id="native_entry_concurrent.v1",
    )
    if batch is None:
        raise ValueError("Missing live Entry decisions")
    fields = close_pair(cuts, mains, batch, life, entities)
    # The next announcements cannot inform this slot's choices.
    announcements = _announcements(state, pending, entities, plans)
    return dict(schema_version="fax_second_week.v1", week=pending_week(state), fields=fields,
                main_closed=closing, main_opened=NEW_MAIN, announcements=announcements,
                prior_notices=[*opening["preannounced_hosts"], notice],
                main_count=sum(s.event_id == NEW_MAIN for s in batch.submissions),
                opening_receipt=canonical_hash(first.model_dump(mode="json")),
                validation=resolved.model_dump(mode="json"), submission_batch_fingerprint=batch.fingerprint)


def pending_week(state):
    return state.week.model_dump(mode="json")


class SecondWeekEntry(CalendarTourService):
    """Internal, v5-specific reducer. The regular Tour owns the preview and commit."""

    def __init__(self, runtime):
        super().__init__(None)
        self.runtime = runtime

    def _entry_checkpoint_allowed(self, checkpoint, command):
        root = getattr(checkpoint, "competition_root", None)
        return (getattr(root, "schema_version", None) == "fax_sporting_root.v1"
                and command.data == SCOPE and checkpoint.week.ordinal == 1)

    def _apply(self, _session, _ctx, state, _authority, command, **kwargs):
        return state, {"command_id": command.command_id, "action": command.action,
                       "manual_save_required": True, "entry": resolve(self.runtime, command)}
