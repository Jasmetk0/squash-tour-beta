"""Opt-in native automatic Entry for multiple owned generated Editions."""

from typing import Literal

from pydantic import Field, StrictInt, model_validator

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.native_entry_validation import (
    NativeEntryResolution,
    field_applications,
    validate_native_decisions,
)
from beta_engine.domain.entries.engine import EntryEngine
from beta_engine.domain.entries.models import EntryTarget
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import CanonicalPackageDocument, canonical_hash
from beta_engine.domain.tournaments.calendar_tour import CalendarEditionAuthority
from beta_engine.domain.tournaments.edition_entry_timing import entry_window_at
from beta_engine.domain.tournaments.entry_portfolio import (
    EntryOpening,
    EntryPortfolioResult,
    EntryPreference,
    FrozenEntryPortfolio,
    resolve_entry_portfolio,
)
from beta_engine.domain.tournaments.entry_template import (
    entry_template_from_event_snapshot,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)
from beta_engine.domain.tournaments.run_entry_decision_slot import EntryDecisionEvidence
from beta_engine.experiment_gen2 import native_auto_entry as legacy
from beta_engine.experiment_gen2 import native_qmain
from beta_engine.experiment_gen2.edition_promotion import _announced, _planned_edition
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text

SCOPE = "native_entry_portfolio_edition.v1"
SCHEMA = "native_entry_portfolio_slot.v1"
POLICY = "native-reviewed-portfolio.v1"


class PortfolioEdition(legacy.AutoQMainSpec):
    schema_version: Literal["native_entry_portfolio_edition.v1"]
    decision_slots_per_week: StrictInt = Field(default=1, ge=1, le=8)
    site_id: str | None = Field(default=None, min_length=1, max_length=120, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def check_entry_timing(self):
        dates = self.dates()
        if (
            self.announcement_week.ordinal < 1
            or self.announcement_week.ordinal + 1 > dates["main_open"].ordinal
            or self.draw_week.calendar != self.week.calendar
            or self.draw_week.season_index != self.week.season_index
            or dates["main_open"].season_index != self.week.season_index
            or dates["qualification_close"].ordinal >= self.draw_week.ordinal
            or dates["final_commitment"] != dates["qualification_close"]
            or self.draw_week.ordinal >= self.week.ordinal
            or (self.entry_timing.ranking_publication_override is not None
                and self.entry_timing.ranking_publication_override.ordinal > dates["main_close"].ordinal)
        ):
            raise ValueError("Portfolio requires reviewed notice, entry, commitment, draw and play chronology")
        return self


class EntryPortfolio(native_qmain.NativeQMainPair):
    """Reuse the existing composed-source lifecycle, not its manual adoption."""

    def __post_init__(self):
        if (not 2 <= len(self.editions) <= 24
                or any(not isinstance(edition, PortfolioEdition) for edition in self.editions)
                or len({edition.week.calendar for edition in self.editions}) != 1
                or tuple(e.edition_id for e in self.editions) != tuple(sorted({e.edition_id for e in self.editions}))):
            raise ValueError("Native Entry Portfolio needs two to twenty-four distinct owned Editions")

    @property
    def population(self):
        return max(edition.shape.population for edition in self.editions)

    @property
    def fingerprint(self):
        return canonical_hash([edition.fingerprint for edition in self.editions])


class PortfolioCommand(FrozenInput):
    schema_version: Literal["native_entry_portfolio_slot.v1"] = SCHEMA
    stage: Literal["schedule", "decide", "draw"]
    ordinal: StrictInt = Field(ge=1)
    edition_id: str | None = None


def is_portfolio(command):
    return command.action == "resolve-live-entry" and command.data.get("schema_version") == SCHEMA


def key(week, stage, ordinal=1, edition_id=None):
    if stage == "draw":
        return f"native-portfolio:draw:{edition_id}"
    return f"native-portfolio:{stage}:{week}:{ordinal}"


def receipt(rt, command_id):
    return next((row for row in rt.signed.receipts if row.command_id == command_id), None) or rt.history_receipt(command_id)


def _windows(pilot, week):
    return tuple((e, window) for e in pilot.editions
                 if (window := entry_window_at(e.dates(), week)) in ("main", "qualification"))


def pending(rt):
    pilot = rt.native_qmain
    if not isinstance(pilot, EntryPortfolio):
        return None
    week = rt.state.week
    schedule_week = min(e.announcement_week.ordinal for e in pilot.editions) - 1
    candidates = []
    if week.ordinal == schedule_week:
        candidates.append(PortfolioCommand(stage="schedule", ordinal=1))
    openings = _windows(pilot, week)
    if openings:
        candidates.extend(PortfolioCommand(stage="decide", ordinal=slot) for slot in
                          range(1, max(e.decision_slots_per_week for e, _ in openings) + 1))
    candidates.extend(PortfolioCommand(stage="draw", ordinal=1, edition_id=e.edition_id)
                      for e in pilot.editions if e.draw_week == week)
    for command in candidates:
        command_id = key(week.ordinal, command.stage, command.ordinal, command.edition_id)
        if not receipt(rt, command_id):
            return {"edition_id": command.edition_id or "entry-portfolio", "stage": command.stage,
                    "command_id": command_id, "data": command.model_dump(mode="json")}
    return None


def _entry(rt, pilot, command_id):
    signed = receipt(rt, command_id)
    result = signed.result.get("entry") if signed else None
    if not isinstance(result, dict) or result.get("portfolio") != pilot.fingerprint:
        raise G2IntegrityError("Automatic Entry Portfolio lacks exact Saved history")
    return result


def _previous(rt, pilot, position):
    """Read one exact earlier slot; it retains all then-current applications."""
    current, slot = position
    previous = []
    for spec in pilot.editions:
        dates = spec.dates()
        ordinal = min(current, dates["qualification_close"].ordinal)
        count = spec.decision_slots_per_week
        if ordinal == current:
            count = min(count, slot - 1)
            if count == 0:
                ordinal -= 1
                count = spec.decision_slots_per_week
        if ordinal >= dates["main_open"].ordinal:
            previous.append((ordinal, count))
    if previous:
        ordinal, count = max(previous)
        return _entry(rt, pilot, key(ordinal, "decide", count))
    return None


def public_inspection(rt):
    """Saved-only list, with no technical provenance, hidden score or private priorities."""
    pilot = rt.native_qmain
    if not isinstance(pilot, EntryPortfolio):
        return None
    week = rt.signed.week
    openings = _windows(pilot, week)
    maximum = max((spec.decision_slots_per_week for spec, _ in openings), default=0)
    # A same-week future decision must not look like missing persisted history.
    pending = next((slot for slot in range(1, maximum + 1)
                    if not receipt(rt, key(week.ordinal, "decide", slot))), maximum + 1)
    last = _previous(rt, pilot, (week.ordinal, pending))
    apps = EntryPortfolioResult.model_validate_json(u_text(last["portfolio_result"])).applications if last else ()
    editions = []
    for spec in pilot.editions:
        row = _entry(rt, pilot, key(spec.draw_week.ordinal, "draw", edition_id=spec.edition_id)) if receipt(
            rt, key(spec.draw_week.ordinal, "draw", edition_id=spec.edition_id)
        ) else None
        if row is None and not _announced(rt.signed, spec):
            continue
        editions.append({
            "edition_id": spec.edition_id,
            "applications": [{"player_id": app.player_id, "origin": app.origin, "status": app.status}
                             for app in apps if app.edition_id == spec.edition_id and app.status != "withdrawn"],
            "draw_outcome": row.get("outcome") if row else None,
        })
    return {"edition_lists": editions, "saved_slot": [last["week"], last["ordinal"]] if last else None}


def _snapshot(rt, spec):
    publication = spec.dates()["ranking_publication_week"]
    snapshot = rt.ranking_at(publication.ordinal)
    if snapshot is None or (snapshot.week.season_index, snapshot.week.week) != (publication.season_index, publication.week):
        raise ValueError("Portfolio Draw requires its exact Official ranking")
    return snapshot


def _preferences(rt, life, openings, ordinal):
    from beta_engine.core import DeterministicRng, SeedScope

    choices = []
    for spec, _ in openings:
        event = spec.source_event()
        countries = legacy._countries(rt, event)
        profiles = {p.player_id: p for p in rt.world.players}
        engine = EntryEngine(DeterministicRng(spec.seed), spec.tuning)
        templates = entry_template_from_event_snapshot(event)
        date = life.week.calendar_position
        rng = engine.rng.branch(SeedScope.WEEK, date.calendar_year, date.year_week, event.event_id, ordinal)
        for identity, record in legacy._eligible(rt, life, event):
            if identity.player_id not in profiles:
                raise ValueError("Automatic Portfolio requires the owned saved player profile")
            player, observation = legacy._projection(
                rt, identity, record, profiles[identity.player_id], spec.perception, spec.seed, life.week,
            )
            decision = engine.decide_entry(player=player, player_country=countries[player.nationality],
                                           event=event, template=templates, event_rng=rng)
            choices.append(EntryPreference(
                player_id=identity.player_id, edition_id=spec.edition_id,
                interested=decision.target != EntryTarget.NONE, score=decision.entry_score,
                evidence=canonical_hash([decision.model_dump(mode="json"), observation]),
            ))
    return tuple(sorted(choices, key=lambda row: row.key))


class PortfolioEntryService(CalendarTourService):
    def __init__(self, runtime):
        super().__init__(None)
        self.runtime = runtime

    def _entry_checkpoint_allowed(self, checkpoint, command):
        return isinstance(self.runtime.native_qmain, EntryPortfolio) and checkpoint.week == self.runtime.signed.week

    def _apply(self, _session, _ctx, state, authority, command, **_kwargs):
        rt = self.runtime
        pilot = rt.native_qmain
        intent = PortfolioCommand.model_validate_json(u_text(command.data))
        due = pending(rt)
        if (not isinstance(pilot, EntryPortfolio) or command.edition_id is not None or authority is not None
                or not due or command.command_id != due["command_id"] or due["data"] != intent.model_dump(mode="json")
                or state != rt.signed or rt.pending):
            raise ValueError("Entry Portfolio needs the exact next clean Saved slot")
        result = {"command_id": command.command_id, "action": command.action, "manual_save_required": True}
        info = {"portfolio": pilot.fingerprint, "stage": intent.stage, "week": state.week.ordinal,
                "ordinal": intent.ordinal}
        if intent.stage == "schedule":
            planned = tuple(CalendarEditionAuthority(
                edition=_planned_edition(spec), created_command_id=command.command_id, created_saved_head=rt.head_id,
            ) for spec in pilot.editions)
            return state.model_copy(update={"editions": (*state.editions, *planned)}), {**result, "entry": info}
        life, _ = rt._native_inputs()
        if (not life.policy.requires_turn_pro or life.week != state.week
                or (life.run_id, life.branch_id, life.fingerprint) != (state.run_id, state.branch_id, state.lifecycle_fingerprint)):
            raise G2IntegrityError("Portfolio lifecycle does not own this Saved week")
        previous = _previous(rt, pilot, (life.week.ordinal, intent.ordinal if intent.stage == "decide" else 1))
        previous_apps = EntryPortfolioResult.model_validate_json(u_text(previous["portfolio_result"])).applications if previous else ()
        if intent.stage == "decide":
            active = tuple((edition, window) for edition, window in _windows(pilot, life.week)
                           if intent.ordinal <= edition.decision_slots_per_week)
            if any(not _announced(state, spec) for spec, _ in active):
                raise ValueError("Entry Portfolio requires actual Saved public announcements")
            choices = _preferences(rt, life, active, intent.ordinal)
            openings = tuple(EntryOpening(
                edition_id=spec.edition_id, window=window, source_fingerprint=spec.fingerprint,
                final_commitment=(life.week == spec.dates()["final_commitment"]
                                  and intent.ordinal == spec.decision_slots_per_week),
            ) for spec, window in active)
            frozen = FrozenEntryPortfolio(run_id=life.run_id, branch_id=life.branch_id, week=life.week,
                                          slot=intent.ordinal, eligible=tuple(c.key for c in choices),
                                          openings=openings, applications=previous_apps)
            changed = resolve_entry_portfolio(frozen, choices)
            source = {c.key: c.evidence for c in choices}
            decisions = tuple(sorted((
                EntryDecisionEvidence(event_id=app.edition_id, player_id=app.player_id,
                                      target=app.origin.upper(), source_decision_fingerprint=source[app.key])
                for app in changed.applications if app.origin_position == frozen.position and app.status != "withdrawn"
            ), key=lambda row: (row.event_id, row.player_id, row.target)))
            resolution, _ = validate_native_decisions(
                life, decisions, slot_ordinal=intent.ordinal, batch_fp=changed.preferences_fingerprint,
                context=frozen.fingerprint, policy_id=POLICY,
            )
            if len(resolution.to_validated_entry_slot().valid_applications) != len(decisions):
                raise G2IntegrityError("Portfolio application lacks real sporting eligibility")
            rankings = {spec.edition_id: _snapshot(rt, spec).fingerprint for spec, window in active
                        if life.week.ordinal >= spec.dates()["main_close"].ordinal}
            return state, {**result, "entry": {**info, "portfolio_result": changed.model_dump(mode="json"),
                                              "resolution": resolution.model_dump(mode="json"), "rankings": rankings}}
        spec = next(e for e in pilot.editions if e.edition_id == intent.edition_id)
        snapshot, ranking, field = _build_field(rt, pilot, spec, state, life, previous_apps, command.command_id)
        others = tuple(row for row in state.editions if row.edition.edition_id != spec.edition_id)
        info = {**info, "edition_id": spec.edition_id, "ranking": snapshot.fingerprint}
        if not _complete(spec, field):
            return state.model_copy(update={"editions": others}), {
                **result, "entry": {**info, "outcome": "insufficient_applications"}}
        _require_available_draw(pilot, spec, field, others)
        for other in pilot.editions:
            if other.edition_id == spec.edition_id or other.draw_week != spec.draw_week:
                continue
            if receipt(rt, key(other.draw_week.ordinal, "draw", edition_id=other.edition_id)):
                continue
            other_id = key(other.draw_week.ordinal, "draw", edition_id=other.edition_id)
            _, _, other_field = _build_field(rt, pilot, other, state, life, previous_apps, other_id)
            if _complete(other, other_field):
                _check_pair(spec, _participants(field), other, _participants(other_field))
        adopted, detail = native_qmain.bind_draw(rt, spec, command, ranking, field)
        return state.model_copy(update={"editions": (*others, adopted)}), {
            **result, **detail, "entry": {**info, "outcome": "drawn"}}


def _build_field(rt, pilot, spec, state, life, previous_apps, command_id):
    if not _announced(state, spec):
        raise ValueError("Portfolio Draw requires its actual Saved announcement")
    snapshot = _snapshot(rt, spec)
    main_close = spec.dates()["main_close"]
    close_count = spec.decision_slots_per_week
    if _entry(rt, pilot, key(main_close.ordinal, "decide", close_count))["rankings"].get(spec.edition_id) != snapshot.fingerprint:
        raise G2IntegrityError("Portfolio Draw changed the frozen Main close ranking")
    eligible = {identity.player_id for identity, _ in legacy._eligible(rt, life, spec.source_event())}
    apps = tuple(app for app in previous_apps if app.edition_id == spec.edition_id
                 and app.status == "confirmed" and app.player_id in eligible)
    rows = []
    origins = {}
    for app in apps:
        if app.origin_position not in origins:
            proof = _entry(rt, pilot, key(app.origin_position[0], "decide", app.origin_position[1]))
            resolution = NativeEntryResolution.model_validate_json(u_text(proof["resolution"]))
            batch = resolution.to_validated_entry_slot().to_submission_batch()
            origins[app.origin_position] = {(s.event_id, s.player_id, s.entry_window): s for s in batch.submissions} if batch else {}
        row = origins[app.origin_position].get((app.edition_id, app.player_id, app.origin))
        if row is None:
            raise G2IntegrityError("Portfolio field applicant lacks original eligibility evidence")
        rows.append(row)
    ranking = TournamentRankingSnapshotAuthority(
        schema_version="tournament_ranking_snapshot_authority.v2",
        run_id=state.run_id, branch_id=state.branch_id, event_id=spec.edition_id,
        ranking_week=main_close if spec.entry_timing.ranking_publication_override is None else spec.entry_timing.ranking_publication_override,
        ranking_snapshot=snapshot, adopted_by_command_id=command_id,
    )
    return snapshot, ranking, native_qmain.build_field(spec, ranking, field_applications(tuple(rows)))


def _complete(spec, field):
    return (len(field.direct_main_player_ids) == spec.shape.main_entrants - spec.shape.qualifier_spots
            and len(field.qualification_player_ids) == spec.shape.qualification_entrants)


def _participants(field):
    return set(field.direct_main_player_ids) | set(field.qualification_player_ids)


def _check_pair(spec, own, other, theirs):
    if not own & theirs or spec.week.ordinal != other.week.ordinal:
        return
    slots = _slots(spec.schedule(), spec.week.ordinal)
    other_slots = _slots(other.schedule(), other.week.ordinal)
    if slots & other_slots:
        reason = "share potential match slots"
    elif not spec.site_id or spec.site_id != other.site_id:
        reason = "lack reviewed movement availability"
    else:
        return
    raise ValueError(f"Unresolved player commitments: Editions {spec.edition_id} and {other.edition_id}"
                     f" {reason}. No automatic priority or sanction applied.")


def _require_available_draw(pilot, spec, field, others):
    for row in others:
        if not row.canonical_binding:
            continue
        other = native_qmain.owned_edition(pilot, row.edition.edition_id)
        if other is None:
            raise G2IntegrityError("Portfolio Draw conflicts are scoped to exact owned Editions")
        _check_pair(spec, _participants(field), other, native_qmain._draw_participants(row.canonical_binding))


def _slots(schedule, week):
    return {(week, position) if isinstance(position, int) else (position.week.ordinal, position.slot)
            for position in (*schedule.qualification, *schedule.main)}


def reviewed_package(clock):
    """Two owned same-site synthetic Editions with different Entry windows."""
    base = legacy.reviewed_package(clock).model_dump(mode="json")
    payload = base["entities"][0]["payload"]
    def at(week):
        return {"calendar": clock.to_metadata(), "season_index": 0, "week": week}
    editions = []
    for code, main_start, draw, q_slots, m_slots in (
        ("a", 3, 7, [1, 2], [3, 4]), ("b", 4, 8, [5, 6], [7, 8]),
    ):
        eid = f"synthetic-portfolio-{code}"
        edition = {**payload, "schema_version": SCOPE, "edition_id": eid,
                   "name": f"Generated native portfolio {code.upper()}",
                   "week": at(9), "draw_week": at(draw), "entry_timing": {"main_open": at(main_start)},
                   "qualification_slots": q_slots, "main_slots": m_slots, "decision_slots_per_week": 2,
                   "site_id": "generated-common-site"}
        editions.append({"source_entity_id": eid, "entity_kind": SCOPE, "entity_schema_version": 1,
                         "scope": SCOPE, "payload": edition})
    return CanonicalPackageDocument.model_validate({
        **base, "package_id": "generated-automatic-portfolio-v1", "explicit_scope": [SCOPE], "entities": editions,
    })


def archived_authorities(rt, pilot, active):
    active_ids = {row.edition.edition_id for row in active}
    archived = []
    for spec in pilot.editions:
        if rt.state.week.ordinal <= spec.week.ordinal or spec.edition_id in active_ids:
            continue
        row = _entry(rt, pilot, key(spec.draw_week.ordinal, "draw", edition_id=spec.edition_id))
        if row.get("outcome") == "drawn":
            historical = rt.history_edition(spec.edition_id)
            if historical is None:
                raise G2IntegrityError("Portfolio Draw lacks its Played Saved Edition")
            archived.append(historical)
        elif row.get("outcome") != "insufficient_applications":
            raise G2IntegrityError("Invalid Saved Portfolio Draw outcome")
    return (*active, *archived)


def verify_draw(rt, pilot, spec, binding, receipt_row):
    command_id = key(spec.draw_week.ordinal, "draw", edition_id=spec.edition_id)
    row = _entry(rt, pilot, command_id)
    expected_data = PortfolioCommand(stage="draw", ordinal=1, edition_id=spec.edition_id).model_dump(mode="json")
    command = receipt_row.request.get("command", {})
    if (
        receipt_row.command_id != command_id or not receipt_row.request.get("explicit_confirmation")
        or command.get("command_id") != command_id or command.get("action") != "resolve-live-entry"
        or command.get("data") != expected_data or command.get("edition_id") is not None
        or command.get("expected_saved_head") != binding.saved_revision_id
        or row.get("outcome") != "drawn" or row.get("ranking") != binding.draw_input.ranking_snapshot_fingerprint
        or row.get("ranking") != _snapshot(rt, spec).fingerprint
        or receipt_row.result.get("adopted_source_plan_fingerprint") != binding.source_plan_fingerprint
    ):
        raise G2IntegrityError("Portfolio Draw differs from its signed owned plan")



def verify_planned(rt, pilot, authority):
    spec = native_qmain.owned_edition(pilot, authority.edition.edition_id)
    schedule_week = min(e.announcement_week.ordinal for e in pilot.editions) - 1
    schedule_id = key(schedule_week, "schedule")
    signed = receipt(rt, schedule_id)
    command = signed.request.get("command", {}) if signed else {}
    if (
        spec is None or authority.canonical_binding is not None or authority.draft_promotion is not None
        or authority.edition != _planned_edition(spec) or authority.created_command_id != schedule_id
        or authority.created_saved_head != command.get("expected_saved_head")
        or command.get("command_id") != schedule_id or command.get("action") != "resolve-live-entry"
        or command.get("edition_id") is not None
        or command.get("data") != PortfolioCommand(stage="schedule", ordinal=1).model_dump(mode="json")
        or not signed.request.get("explicit_confirmation")
        or _entry(rt, pilot, schedule_id).get("week") != schedule_week
    ):
        raise G2IntegrityError("Portfolio planning differs from its owned signed Schedule")
