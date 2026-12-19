"""Bounded opt-in first Main application slot for the owned FAX v0.3 source.

The v3 source accepts explicit reviewed intents; the v4 source generates
preferences from owned player observations and an explicit unlocated policy.
Neither creates an accepted field, host, or Draw.
"""
from typing import Literal

from pydantic import Field, StrictInt, model_validator

from beta_engine.application.calendar_tour_contracts import CalendarTourCommit
from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.fax_reference_v03_entry_plan import build_fax_v03_preseason_plan
from beta_engine.application.native_entry_validation import validate_native_decisions
from beta_engine.domain.calendar.season_weeks import age_at_calendar_position
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_portfolio import (
    EntryOpening, EntryPreference, FrozenEntryPortfolio, resolve_entry_portfolio,
)
from beta_engine.domain.tournaments.run_entry_decision_slot import EntryDecisionEvidence
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text
from beta_engine.experiment_gen2.native_fax_v03_publication import signed_publication

SCHEMA = "fax_v03_reviewed_first_main.v1"
AUTO_SCHEMA = "fax_v03_automatic_first_main.v1"
AUTO_POLICY = "fax-v03-automatic-unlocated-main.v1"
COMMAND_ID = "fax-v03-entry-main-w57-s1"
POLICY = "fax-v03-reviewed-first-main.v1"


class MainIntent(FrozenInput):
    player_id: str = Field(min_length=1)
    event_id: str = Field(min_length=1)
    priority: StrictInt = Field(ge=1, le=76)

    @property
    def key(self):
        return self.player_id, self.event_id


class FirstMainIntent(FrozenInput):
    schema_version: Literal["fax_v03_reviewed_first_main.v1"]
    applications: tuple[MainIntent, ...]

    @model_validator(mode="after")
    def check_keys(self):
        keys = tuple(row.key for row in self.applications)
        priorities = {(row.player_id, row.priority) for row in self.applications}
        if keys != tuple(sorted(set(keys))) or len(priorities) != len(keys):
            raise ValueError("Main intents require unique canonical applications and explicit player priorities")
        return self


def _automatic_choices(runtime, source, life, active, frozen):
    from beta_engine.core import DeterministicRng, SeedScope
    from beta_engine.domain.entries.engine import EntryEngine
    from beta_engine.domain.entries.models import EntryTarget, EntryTuningConfig
    from beta_engine.domain.players.turn_pro_perception import SelfPerceptionPolicy
    from beta_engine.experiment_gen2.native_auto_entry import _projection

    policy = source.document.entities[0].payload["automatic_entry_policy"]
    policy_fp = canonical_hash(policy)
    engine = EntryEngine(DeterministicRng(runtime.world.bootstrap_seed),
                         EntryTuningConfig.model_validate(policy["tuning"]))
    perception = SelfPerceptionPolicy.model_validate_json(u_text(policy["perception"]))
    if runtime.saved.week != life.week:
        raise G2IntegrityError("Automatic Main needs its own Saved sporting checkpoint")
    profiles = {p.player_id: p for p in runtime.world.players}
    records = {p.player_id: p for p in runtime.saved.players}
    identities = {p.player_id: p for p in life.players}
    date = life.week.calendar_position
    rngs = {item.event_id: engine.rng.branch(
        SeedScope.WEEK, date.calendar_year, date.year_week, item.event_id, frozen.slot,
    ) for item in active}
    plans = {item.event_id: item for item in active}
    categories = {
        f"FAX-V03-{row['id']}": row["category_code"]
        for row in source.document.entities[0].payload["design"]["editions"]
    }
    projected = {}
    choices = []
    counts = {target.value: 0 for target in EntryTarget}
    for pid, eid in frozen.eligible:
        if pid not in projected:
            if pid not in profiles or pid not in records:
                raise G2IntegrityError("Automatic Main requires an owned player profile and sporting record")
            projected[pid] = _projection(
                runtime, identities[pid], records[pid], profiles[pid], perception,
                runtime.world.bootstrap_seed, life.week,
            )
        player, observation = projected[pid]
        decision = engine.decide_unlocated_entry(
            player=player, event_id=eid, week=plans[eid].first_play.week,
            tour_level="WORLD_TOUR", category=categories[eid], event_rng=rngs[eid],
        )
        counts[decision.target.value] += 1
        # The Main window is an application to the whole Edition, not a
        # promise of direct Main acceptance (Master §15.1).
        choices.append(EntryPreference(
            player_id=pid, edition_id=eid, interested=decision.target != EntryTarget.NONE,
            score=decision.entry_score,
            evidence=canonical_hash([policy_fp, decision.model_dump(mode="json"), observation]),
        ))
    return tuple(choices), {
        "automatic_policy_fingerprint": policy_fp,
        "location": "not_configured",
        "target_counts": counts,
    }


def _plan(source, week):
    payload = source.document.entities[0].payload
    return build_fax_v03_preseason_plan(
        design=payload["design"], calendar=week.calendar,
        target_season_index=payload["target_season_index"],
    )


def _freeze_main(life, active, public, *, prior=()):
    if not active or public is None or any(item.event_id not in public["edition_ids"] for item in active):
        raise ValueError("First Main requires its actual Saved public announcements")
    openings = tuple(EntryOpening(
        edition_id=item.event_id, window="main",
        source_fingerprint=canonical_hash([public, item.event_id, item.preview_payload()]),
    ) for item in active)
    eligible = []
    for item in active:
        date = item.first_play.calendar_position
        for player in life.players:
            pro = player.tour_entry_week
            if (player.status == "active" and pro is not None and pro.ordinal <= life.week.ordinal
                    and age_at_calendar_position(
                        birth_year=player.birth_year, birth_year_week=player.birth_year_week,
                        calendar_year=date.calendar_year, year_week=date.year_week,
                        weeks_per_calendar_year=life.week.calendar.weeks_per_year,
                    ) < life.policy.automatic_retirement_age):
                eligible.append((player.player_id, item.event_id))
    eligible = tuple(sorted(eligible))
    return FrozenEntryPortfolio(
        run_id=life.run_id, branch_id=life.branch_id, week=life.week,
        slot=1, eligible=eligible, openings=openings, applications=prior,
    )


def _build(runtime, source, state, life, public, command):
    automatic = source.automatic_entry_enabled
    if automatic:
        if command.data != {"schema_version": AUTO_SCHEMA}:
            raise ValueError("Automatic Main accepts only its exact slot command, not caller preferences")
    else:
        intent = FirstMainIntent.model_validate_json(u_text(command.data))
    if (command.action != "resolve-live-entry" or command.command_id != COMMAND_ID
            or command.edition_id is not None or not source.entry_enabled
            or state.week.ordinal != source.announcement.ordinal + 1):
        raise ValueError("First Main requires the exact reviewed opening slot")
    if (not life.policy.requires_turn_pro or life.week != state.week
            or (life.run_id, life.branch_id, life.fingerprint) !=
            (state.run_id, state.branch_id, state.lifecycle_fingerprint)):
        raise G2IntegrityError("First Main lifecycle does not own this Saved week")
    plan = _plan(source, state.week)
    active = tuple(sorted((item for item in plan.ordinary if item.timing.main_open == state.week),
                          key=lambda item: item.event_id))
    frozen = _freeze_main(life, active, public)
    eligible, openings = frozen.eligible, frozen.openings
    frozen_fp = frozen.fingerprint
    extra = {}
    if automatic:
        choices, extra = _automatic_choices(runtime, source, life, active, frozen)
        intent_fp = canonical_hash([AUTO_SCHEMA, extra["automatic_policy_fingerprint"]])
        policy_id = AUTO_POLICY
    else:
        selected = {row.key: row.priority for row in intent.applications}
        if not selected.keys() <= set(eligible):
            raise ValueError("Main intent requires a known eligible professional and currently open Edition")
        # Omitted candidates decline this reviewed slot; explicit priority is
        # not an inferred AI score.
        intent_fp = canonical_hash(intent.model_dump(mode="json"))
        choices = tuple(EntryPreference(
            player_id=pid, edition_id=eid, interested=(pid, eid) in selected,
            score=-float(selected.get((pid, eid), 0)),
            evidence=canonical_hash([frozen_fp, intent_fp, pid, eid, selected.get((pid, eid))]),
        ) for pid, eid in eligible)
        policy_id = POLICY
    selected_count = sum(row.interested for row in choices)
    portfolio = resolve_entry_portfolio(frozen, choices)
    evidence = {row.key: row.evidence for row in choices}
    decisions = tuple(sorted((EntryDecisionEvidence(
        event_id=row.edition_id, player_id=row.player_id, target="MAIN",
        source_decision_fingerprint=evidence[row.key],
    ) for row in portfolio.applications), key=lambda row: (row.event_id, row.player_id)))
    resolution, batch = validate_native_decisions(
        life, decisions, slot_ordinal=1, batch_fp=portfolio.preferences_fingerprint,
        context=canonical_hash([frozen_fp, intent_fp, public]), policy_id=policy_id,
    )
    if len(resolution.to_validated_entry_slot().valid_applications) != selected_count:
        raise G2IntegrityError("First Main applications lack real sporting eligibility")
    return {
        "schema_version": AUTO_SCHEMA if automatic else SCHEMA, "source_fingerprint": source.document.source_fingerprint,
        "week": state.week.model_dump(mode="json"), "ordinal": 1,
        "input_mode": "automatic_unlocated" if automatic else "reviewed_explicit_intents",
        "open_event_ids": [r.edition_id for r in openings], **extra,
        "eligible_pair_count": len(eligible), "portfolio_result": portfolio.model_dump(mode="json"),
        "resolution": resolution.model_dump(mode="json"),
        "submission_batch": batch.model_dump(mode="json") if batch else None,
    }


class FirstMainEntry(CalendarTourService):
    def __init__(self, runtime):
        super().__init__(None)
        self.runtime = runtime

    def _entry_checkpoint_allowed(self, checkpoint, command):
        return checkpoint.week == self.runtime.signed.week

    def _apply(self, _session, _ctx, state, authority, command, **_kwargs):
        rt = self.runtime
        if authority is not None or state != rt.signed or rt.pending or signed_entry(rt, rt.native_fax_reference):
            raise ValueError("First Main needs its one clean Saved opening slot")
        life, _ = rt._native_inputs()
        info = _build(rt, rt.native_fax_reference, state, life,
                      signed_publication(rt, rt.native_fax_reference), command)
        return state, {"command_id": command.command_id, "action": command.action,
                       "manual_save_required": True, "entry": info}


def signed_entry(runtime, source):
    """Rebuild the Saved receipt from its own reviewed request and real lifecycle."""
    state = runtime.signed
    if source.second_entry_enabled and state.week.ordinal == source.announcement.ordinal + 2:
        from beta_engine.experiment_gen2.native_fax_v03_second_entry import historical_first

        return historical_first(runtime, source)
    if not source.entry_enabled or state.week.ordinal != source.announcement.ordinal + 1:
        return None
    receipts = [row for row in state.receipts if row.request["command"]["action"] == "resolve-live-entry"]
    if not receipts:
        return None
    if len(receipts) != 1:
        raise G2IntegrityError("Reference first Main has more than one Saved slot")
    receipt, = receipts
    request = CalendarTourCommit.model_validate(receipt.request)
    if (not request.explicit_confirmation or receipt.command_id != COMMAND_ID
            or request.command.command_id != receipt.command_id):
        raise G2IntegrityError("Reference first Main differs from the confirmed receipt")
    life = runtime.lifecycle.get(state.week.ordinal)
    if life is None:
        # A Working Draft may already have closed the last Saved week in K-27.
        life = next((row for row in runtime._saved_life if row.week == state.week), None)
    if life is None and runtime.k27_enabled:
        life, _ = runtime.history_at(state.week.ordinal)
    if life is None:
        raise G2IntegrityError("First Main lacks its Saved opening Lifecycle")
    expected = _build(runtime, source, state, life, signed_publication(runtime, source), request.command)
    if receipt.result != {"command_id": COMMAND_ID, "action": "resolve-live-entry",
                          "manual_save_required": True, "entry": expected}:
        raise G2IntegrityError("Reference first Main differs from its authenticated inputs")
    return expected
