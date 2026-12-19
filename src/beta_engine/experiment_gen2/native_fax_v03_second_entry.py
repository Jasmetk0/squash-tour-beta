"""Bounded second Main slot and exact Main-close evidence for FAX v0.3 v5."""
from beta_engine.application.calendar_tour_contracts import CalendarTourCommit
from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.native_entry_validation import NativeEntryResolution, validate_native_decisions
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_portfolio import EntryPortfolioResult, resolve_entry_portfolio
from beta_engine.domain.tournaments.run_entry_decision_slot import EntryDecisionEvidence
from beta_engine.experiment_gen2 import native_fax_v03_first_entry as first
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text
from beta_engine.experiment_gen2.native_fax_v03_publication import signed_publication

SCHEMA = "fax_v03_automatic_second_main.v1"
COMMAND_ID = "fax-v03-entry-main-w58-s1"
POLICY = "fax-v03-automatic-unlocated-main.v2"
FIRST_SLOT_BLOCKER = "Save the first FAX v0.3 Main Entry slot before advancing"


def first_slot_blocks_advance(runtime, source):
    return (
        runtime.state.week.ordinal == source.announcement.ordinal + 1
        and (runtime.state != runtime.signed or first.signed_entry(runtime, source) is None)
    )


def _receipt(state, command_id):
    rows = [r for r in state.receipts if r.command_id == command_id]
    if len(rows) > 1:
        raise G2IntegrityError("Duplicate reference Main receipt")
    return rows[0] if rows else None


def _confirmed(receipt, command_id, schema):
    request = CalendarTourCommit.model_validate(receipt.request)
    if (not request.explicit_confirmation or receipt.command_id != command_id
            or request.command.command_id != command_id or request.command.action != "resolve-live-entry"
            or request.command.edition_id is not None or request.command.data != {"schema_version": schema}):
        raise G2IntegrityError("Reference Main receipt differs from its reviewed slot")
    return request.command


def _result(command_id, info):
    return {"command_id": command_id, "action": "resolve-live-entry",
            "manual_save_required": True, "entry": info}


def historical_first(runtime, source):
    """Authenticate W57 against its own historical Lifecycle, not W58 players.

    The earlier confirmed receipt/decision evidence survives the W58 window;
    independent command replay re-executes its original AI on the W57 checkpoint.
    Here we verify the exact original native validation and batch again without
    pretending that the current player attributes are historical observations.
    """
    state = runtime.signed
    if not source.second_entry_enabled or state.week.ordinal != source.announcement.ordinal + 2:
        raise G2IntegrityError("Historical first Main requires its bounded successor")
    receipt = _receipt(state, first.COMMAND_ID)
    if receipt is None:
        raise G2IntegrityError("Second Main lacks its original Saved first slot")
    _confirmed(receipt, first.COMMAND_ID, first.AUTO_SCHEMA)
    ordinal = source.announcement.ordinal + 1
    transition, = (t for t in state.transitions if t.target_week.ordinal == ordinal)
    later, = (t for t in state.transitions if t.target_week == state.week)
    ids = [r.command_id for r in state.receipts]
    if not ids.index(transition.command_id) < ids.index(first.COMMAND_ID) < ids.index(later.command_id):
        raise G2IntegrityError("First Main was not Saved between its two Week Transitions")
    life = runtime.lifecycle.get(ordinal)
    if life is None:
        life, _ = runtime.history_at(ordinal)
    if (life.week != transition.target_week or (life.run_id, life.branch_id) != (state.run_id, state.branch_id)
            or not life.policy.requires_turn_pro):
        raise G2IntegrityError("First Main historical Lifecycle has a foreign scope")
    public = signed_publication(runtime, source)
    plan = first._plan(source, life.week)
    active = tuple(sorted((item for item in plan.ordinary if item.timing.main_open == life.week),
                          key=lambda item: item.event_id))
    frozen = first._freeze_main(life, active, public)
    info = receipt.result["entry"]
    portfolio = EntryPortfolioResult.model_validate_json(u_text(info["portfolio_result"]))
    resolution = NativeEntryResolution.model_validate_json(u_text(info["resolution"]))
    apps = portfolio.applications
    keys = tuple(app.key for app in apps)
    if (
        portfolio.frozen_fingerprint != frozen.fingerprint or portfolio.attention
        or keys != tuple(sorted(set(keys))) or portfolio.changed != keys
        or not set(keys) <= set(frozen.eligible)
        or any(app.status != "provisional" or app.origin != "main" or app.origin_position != frozen.position
               or app.locked_through is not None
               or app.application_id != canonical_hash([frozen.run_id, frozen.branch_id, *app.key, frozen.position])
               for app in apps)
        or {(row.player_id, row.event_id, row.target) for row in resolution.slot.decisions}
           != {(pid, eid, "MAIN") for pid, eid in keys}
    ):
        raise G2IntegrityError("First Main historical portfolio differs from its original opening")
    policy_fp = canonical_hash(source.document.entities[0].payload["automatic_entry_policy"])
    context = canonical_hash([frozen.fingerprint, canonical_hash([first.AUTO_SCHEMA, policy_fp]), public])
    rebuilt, batch = validate_native_decisions(
        life, resolution.slot.decisions, slot_ordinal=1, batch_fp=portfolio.preferences_fingerprint,
        context=context, policy_id=first.AUTO_POLICY,
    )
    counts = info["target_counts"]
    if (rebuilt != resolution or set(counts) != {"MAIN", "QUALIFICATION", "NONE"}
            or any(type(n) is not int or n < 0 for n in counts.values())
            or sum(counts.values()) != len(frozen.eligible)
            or counts["MAIN"] + counts["QUALIFICATION"] != len(apps)):
        raise G2IntegrityError("First Main historic submissions differ from its own Lifecycle")
    expected = {
        "schema_version": first.AUTO_SCHEMA, "source_fingerprint": source.document.source_fingerprint,
        "week": life.week.model_dump(mode="json"), "ordinal": 1, "input_mode": "automatic_unlocated",
        "open_event_ids": [row.edition_id for row in frozen.openings],
        "automatic_policy_fingerprint": policy_fp, "location": "not_configured", "target_counts": counts,
        "eligible_pair_count": len(frozen.eligible), "portfolio_result": portfolio.model_dump(mode="json"),
        "resolution": rebuilt.model_dump(mode="json"),
        "submission_batch": batch.model_dump(mode="json") if batch else None,
    }
    if receipt.result != _result(first.COMMAND_ID, expected):
        raise G2IntegrityError("First Main historical receipt differs from its complete evidence")
    return expected


def _build(runtime, source, state, life, command, prior):
    if (not source.second_entry_enabled or state.week.ordinal != source.announcement.ordinal + 2
            or command.action != "resolve-live-entry" or command.command_id != COMMAND_ID
            or command.edition_id is not None or command.data != {"schema_version": SCHEMA}):
        raise ValueError("Second Main needs its exact reviewed slot, not a caller roster")
    if (life.week != state.week or not life.policy.requires_turn_pro
            or (life.run_id, life.branch_id, life.fingerprint) !=
            (state.run_id, state.branch_id, state.lifecycle_fingerprint)):
        raise G2IntegrityError("Second Main Lifecycle does not own this Saved week")
    public = signed_publication(runtime, source)
    plan = first._plan(source, state.week)
    active = tuple(sorted((item for item in plan.ordinary if item.timing.main_open.ordinal
                          <= state.week.ordinal <= item.main_close.ordinal), key=lambda item: item.event_id))
    previous = EntryPortfolioResult.model_validate_json(u_text(prior["portfolio_result"]))
    frozen = first._freeze_main(life, active, public, prior=previous.applications)
    choices, extra = first._automatic_choices(runtime, source, life, active, frozen)
    changed = resolve_entry_portfolio(frozen, choices)

    # Portfolio decisions deal with eligible pairs; an actual loss of sporting
    # eligibility is separate evidence, not a fabricated AI decline.
    eligible_pairs = set(frozen.eligible)
    ineligible = tuple(row.key for row in previous.applications if row.status == "provisional"
                       and row.key not in eligible_pairs)
    forced = set(ineligible)
    if forced:
        before = {row.key: row for row in previous.applications}
        after = tuple(row.model_copy(update={"status": "withdrawn"}) if row.key in forced else row
                      for row in changed.applications)
        changed = changed.model_copy(update={
            "applications": after,
            "changed": tuple(row.key for row in after if row != before.get(row.key)),
        })
    eligible = {row.key for row in choices if row.interested}
    retained = tuple(row for row in changed.applications if row.status != "withdrawn")
    if {row.key for row in retained} != eligible:
        raise G2IntegrityError("Second Main portfolio does not cover its actual interested eligible pairs")

    snapshot = state.rankings[-1]
    transition = state.transitions[-1]
    if ((snapshot.run_id, snapshot.branch_id, snapshot.week.season_index, snapshot.week.week)
            != (state.run_id, state.branch_id, state.week.season_index, state.week.week)
            or transition.target_week != state.week or transition.ranking_fingerprint != snapshot.fingerprint):
        raise G2IntegrityError("Main close needs its exact Saved official ranking publication")
    closing = tuple(item for item in active if item.main_close == state.week)
    if not closing or any(item.ranking_publication_week != state.week
                         or item.ranking_completed_week != transition.completed_week for item in closing):
        raise G2IntegrityError("Main close differs from its reviewed ranking chronology")
    rankings = {item.event_id: snapshot.fingerprint for item in closing}
    previous_fp = canonical_hash(prior)
    evidence = {row.key: row.evidence for row in choices}
    decisions = tuple(sorted((EntryDecisionEvidence(
        event_id=row.edition_id, player_id=row.player_id, target="MAIN",
        source_decision_fingerprint=evidence[row.key],
    ) for row in retained if row.origin_position == frozen.position), key=lambda row: (row.event_id, row.player_id)))
    resolution, batch = validate_native_decisions(
        life, decisions, slot_ordinal=1, batch_fp=changed.preferences_fingerprint,
        context=canonical_hash([frozen.fingerprint, previous_fp, extra["automatic_policy_fingerprint"], public, rankings]),
        policy_id=POLICY,
    )
    old_resolution = NativeEntryResolution.model_validate_json(u_text(prior["resolution"]))
    earlier = old_resolution.to_validated_entry_slot().to_submission_batch()
    submissions = {}
    for authority in (earlier, batch):
        if authority:
            for row in authority.submissions:
                submissions[(row.player_id, row.event_id, row.decision_position)] = row
    closed_ids = {item.event_id: [] for item in closing}
    for app in retained:
        actual = submissions.get((*app.key, app.origin_position))
        if actual is None or actual.entry_window != "main":
            raise G2IntegrityError("Main close lost a player's original validated application")
        if app.edition_id in closed_ids:
            closed_ids[app.edition_id].append(actual.application_id)
    main_closes = {
        item.event_id: {
            "ranking_snapshot_fingerprint": rankings[item.event_id],
            "ranking_completed_week": item.ranking_completed_week.model_dump(mode="json"),
            "ranking_publication_week": item.ranking_publication_week.model_dump(mode="json"),
            "main_application_ids": sorted(closed_ids[item.event_id]),
        } for item in closing
    }
    return {
        "schema_version": SCHEMA, "source_fingerprint": source.document.source_fingerprint,
        "week": state.week.model_dump(mode="json"), "ordinal": 1,
        "input_mode": "automatic_unlocated", "open_event_ids": [row.edition_id for row in frozen.openings],
        **extra, "eligible_pair_count": len(frozen.eligible),
        "previous_entry_fingerprint": previous_fp, "ineligible_withdrawals": [list(key) for key in ineligible],
        "portfolio_result": changed.model_dump(mode="json"),
        "resolution": resolution.model_dump(mode="json"),
        "submission_batch": batch.model_dump(mode="json") if batch else None,
        "rankings": rankings, "main_closes": main_closes,
    }


class SecondMainEntry(CalendarTourService):
    def __init__(self, runtime):
        super().__init__(None)
        self.runtime = runtime

    def _entry_checkpoint_allowed(self, checkpoint, command):
        return checkpoint.week == self.runtime.signed.week

    def _apply(self, _session, _ctx, state, authority, command, **_kwargs):
        rt = self.runtime
        source = rt.native_fax_reference
        if authority is not None or state != rt.signed or rt.pending or signed_second(rt, source):
            raise ValueError("Second Main requires its one clean Saved slot")
        life, _ = rt._native_inputs()
        return state, _result(COMMAND_ID, _build(rt, source, state, life, command, historical_first(rt, source)))


def signed_second(runtime, source):
    state = runtime.signed
    if not source.second_entry_enabled or state.week.ordinal != source.announcement.ordinal + 2:
        return None
    receipt = _receipt(state, COMMAND_ID)
    if receipt is None:
        return None
    command = _confirmed(receipt, COMMAND_ID, SCHEMA)
    life = runtime.lifecycle[state.week.ordinal]
    expected = _build(runtime, source, state, life, command, historical_first(runtime, source))
    if receipt.result != _result(COMMAND_ID, expected):
        raise G2IntegrityError("Second Main receipt differs from its authenticated input and close")
    return expected
