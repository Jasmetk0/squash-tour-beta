"""One reviewed native Entry policy: named publication and saved decisions, never client rosters."""

from typing import Literal

from pydantic import Field, model_validator

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.native_entry_validation import (
    NativeEntryResolution,
    field_applications,
    validate_native_decisions,
)
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.core import DeterministicRng, SeedScope
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.application.native_entry_portfolio_slot import eligible_native_identities
from beta_engine.domain.entries import EntryEngine, EntryTarget, EntryTuningConfig
from beta_engine.domain.players.sport_rng_v3 import world_stream
from beta_engine.domain.players.turn_pro_perception import (
    SelfPerceptionPolicy,
    default_self_perception_policy,
    perceive_self,
)
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import CanonicalPackageDocument, canonical_hash
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
from beta_engine.domain.simulation_slots import (
    CanonicalMatchInputProjectionPolicy,
    project_player,
    projected_engine_player,
)
from beta_engine.domain.tournaments.calendar_tour import CalendarEditionAuthority
from beta_engine.domain.tournaments.edition_entry_timing import (
    EditionEntryTiming,
    resolve_entry_timing,
)
from beta_engine.domain.tournaments.entry_template import (
    entry_template_from_event_snapshot,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)
from beta_engine.domain.tournaments.run_entry_decision_slot import EntryDecisionEvidence
from beta_engine.experiment_gen2 import native_pre_draw_withdrawal as withdrawals
from beta_engine.experiment_gen2 import native_qmain
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text

KIND = "native_qmain_auto_edition.v1"
SCHEMA = "native_qmain_auto_entry.v1"
POLICY = "native-reviewed-entry.v1"
STAGES = ("announce", "main", "qualification", "draw")


class AutoQMainSpec(native_qmain.ConfiguredNativeQMainSpec):
    schema_version: Literal["native_qmain_auto_edition.v1"]
    host_country: str = Field(pattern=r"^[A-Z]{3}$")
    region: str = Field(min_length=1, max_length=80)
    entry_timing: EditionEntryTiming
    draw_week: RunWeekPosition
    tuning: EntryTuningConfig
    perception: SelfPerceptionPolicy

    @model_validator(mode="after")
    def check_entry_timing(self):
        dates = self.dates()
        if (
            self.announcement_week.week != 2
            or self.entry_timing.ranking_publication_override is not None
            or self.announcement_week.ordinal + 1 > dates["main_open"].ordinal
            or self.draw_week.calendar != self.week.calendar
            or self.draw_week.season_index != self.week.season_index
            or self.announcement_week.season_index != dates["main_close"].season_index
            or dates["qualification_close"].ordinal >= self.draw_week.ordinal
            or dates["final_commitment"] != dates["qualification_close"]
            or self.draw_week.ordinal >= self.week.ordinal
        ):
            raise ValueError("Reviewed automatic Entry needs public notice, Main, Qualification and Draw in sequence")
        return self

    def dates(self):
        return resolve_entry_timing(self.entry_timing, self.week)

    def stage_weeks(self):
        dates = self.dates()
        schedule = RunWeekPosition(calendar=self.week.calendar, season_index=self.week.season_index, week=1)
        return dict(zip(STAGES, (schedule, dates["main_close"], dates["qualification_close"], self.draw_week), strict=True))

    def source_event(self):
        base = super().source_event()
        return base.model_copy(update={
            "host_country": self.host_country,
            "region": self.region,
        })


def reviewed_package(clock, *, main_entrants=4):
    """Owned synthetic country/category profile; no third-party package admission."""
    calendar = clock.to_metadata()
    def at(n):
        return {"calendar": calendar, "season_index": 0, "week": n}
    edition = "synthetic-automatic-entry"
    payload = {
        "schema_version": KIND, "edition_id": edition, "name": "Generated native Entry W52",
        "week": at(7), "announcement_week": at(2), "draw_week": at(6),
        "host_country": "BOG", "region": "EUROPE",
        "entry_timing": {"main_open": at(3)},
        "tuning": EntryTuningConfig().model_dump(mode="json"),
        "perception": default_self_perception_policy().model_dump(mode="json"),
        "seed": 891, "qualification_slots": [1, 2], "main_slots": [3, 4],
        "geometry": {"main_entrants": 4, "qualification_entrants": 4,
                     "qualifier_spots": 1, "main_seed_count": 1},
        "point_table": {"champion": 100, "finalist": 60, "semifinal": 30,
                        "qualification_winner": 7, "qualification_final": 2,
                        "qualification_semifinal": 1},
    }
    if main_entrants == 8:
        payload["geometry"] = {"main_entrants": 8, "qualification_entrants": 4,
                               "qualifier_spots": 2, "main_seed_count": 2}
        payload["qualification_slots"] = [1]
        payload["main_slots"] = [2, 3, 4]
        payload["point_table"] = {"champion": 100, "finalist": 60, "semifinal": 30,
                                  "quarterfinal": 15, "qualification_winner": 7,
                                  "qualification_final": 2}
    elif main_entrants != 4:
        raise ValueError("Automatic Entry package supports the two reviewed Main formats")
    return CanonicalPackageDocument.model_validate({
        "schema_version": 1, "package_type": "Category", "package_id": "generated-automatic-entry-v1",
        "source_version": 1, "explicit_scope": [KIND],
        "provenance": {"purpose": "Generated owned Entry control; no historical source data"},
        "entities": [{"source_entity_id": edition, "entity_kind": KIND,
                      "entity_schema_version": 1, "scope": KIND, "payload": payload}],
    })


class AutoEntryCommand(FrozenInput):
    schema_version: Literal["native_qmain_auto_entry.v1"]
    edition_id: str
    stage: Literal["announce", "main", "qualification", "draw"]


def is_auto(command):
    return command.action == "resolve-live-entry" and command.data.get("schema_version") == SCHEMA


def command_id(spec, stage):
    return f"native-entry:{spec.edition_id}:{stage}"


def _receipt(runtime, spec, stage):
    key = command_id(spec, stage)
    return next((row for row in runtime.signed.receipts if row.command_id == key), None) or runtime.history_receipt(key)


def _signed(runtime, spec, stage):
    row = _receipt(runtime, spec, stage)
    entry = row.result.get("entry") if row else None
    if not isinstance(entry, dict) or (
        entry.get("schema_version"), entry.get("edition_id"), entry.get("stage"), entry.get("source")
    ) != (SCHEMA, spec.edition_id, stage, spec.fingerprint):
        raise ValueError(f"Save the exact owned {stage} Entry command first")
    return entry


def pending(runtime):
    spec = runtime.native_qmain
    if not isinstance(spec, AutoQMainSpec):
        return None
    for stage, date in spec.stage_weeks().items():
        if runtime.state.week == date and not _receipt(runtime, spec, stage):
            return {"edition_id": spec.edition_id, "stage": stage, "command_id": command_id(spec, stage)}
    return None


def draw_outcome(runtime, *, spec=None):
    """Expose the signed result only, never individual Entry decisions."""
    if spec is None:
        spec = runtime.native_qmain
    if not isinstance(spec, AutoQMainSpec) or runtime.state.week.ordinal < spec.stage_weeks()["draw"].ordinal:
        return None
    if not _receipt(runtime, spec, "draw"):
        return None
    entry = _signed(runtime, spec, "draw")
    outcome = entry.get("outcome")
    if outcome not in ("drawn", "insufficient_applications"):
        raise G2IntegrityError("Invalid signed automatic Entry draw outcome")
    if outcome == "insufficient_applications":
        if withdrawn := _receipt(runtime, spec, withdrawals.STAGE):
            withdrawals.verify_underfilled(
                withdrawn, entry, spec, expected_command_id=command_id(spec, withdrawals.STAGE),
            )
        elif "withdrawal_fingerprint" in entry:
            raise G2IntegrityError("Automatic Draw is missing its signed pre-draw withdrawal")
    return {"edition_id": spec.edition_id, "stage": "draw", "outcome": outcome}


def _eligible(runtime, life, event):
    """Exact active v87 roster, excluding those already at the stored retirement limit by play."""
    players = {p.player_id: p for p in runtime.cp.players}
    for identity in eligible_native_identities(
        life, calendar_year=event.calendar_year, year_week=event.year_week,
    ):
        if identity.player_id not in players:
            raise G2IntegrityError("Native professional lacks current sporting state")
        yield identity, players[identity.player_id]


def _profiles(runtime, life):
    from types import SimpleNamespace
    from beta_engine.domain.players.sport_rng_v3 import verify_cohort_traits

    profiles = {p.player_id: p for p in runtime.world.players}
    stream = world_stream(runtime.world)
    if stream is None or runtime.source is None:
        return profiles
    rows = {r["prospect_id"]: r for r in runtime.source.records}
    for identity in life.players:
        pid = identity.player_id
        if pid not in rows:
            continue
        row = rows[pid]
        verify_cohort_traits(stream, row)
        if pid in profiles:
            raise G2IntegrityError("Automatic Entry profile identity collision")
        profiles[pid] = SimpleNamespace(
            source_generation_fingerprint=identity.source_generation_fingerprint,
            name=row.get("display_name") or pid, nationality=row["country_code"],
            play_style="unspecified", archetype="unspecified", hidden_career_traits=None,
        )
    return profiles


def _projection(runtime, identity, record, profile, perception, rng_seed, week):
    traits = profile.hidden_career_traits
    stream = world_stream(runtime.world)
    own = traits
    if own is None and stream:
        from beta_engine.domain.players.sport_rng_v3 import cohort_personality

        own = cohort_personality(stream, identity.player_id)
    observed = perceive_self(
        policy=perception, run_id=runtime.run_id, player_id=identity.player_id,
        attributes=record.attributes, seed=rng_seed, week_ordinal=week.ordinal,
        stream=stream.player(identity.player_id) if stream else None,
        ambition=own.ambition, professionalism=own.professionalism,
    )
    perceived = record.model_copy(update={
        "attributes": tuple((name, min(200, max(0, round(value)))) for name, value in observed.perceived_attributes),
    })
    obs_fp = canonical_hash(observed.model_dump(mode="json"))
    projected = project_player(
        perceived, source_sporting_fingerprint=obs_fp,
        profile_source_fingerprint=profile.source_generation_fingerprint,
        profile_provenance="Current Saved native self-perception and owned player profile",
        policy=CanonicalMatchInputProjectionPolicy(), age=identity.age, name=profile.name,
        nationality=profile.nationality or profile.country_code, play_style=profile.play_style,
        archetype=profile.archetype, hidden_career_traits=traits,
    )
    return projected_engine_player(projected), obs_fp


def _countries(runtime, event):
    package = load_saved_run_package_state(runtime.payload, run_id=runtime.run_id, branch_id=runtime.branch_id)
    countries = {c.code: c for c in WorldPackageRunAdapter.project_countries(
        package, package_id=runtime.world.world_package_id,
    ).countries}
    if event.host_country not in countries:
        raise ValueError("Automatic Entry requires the owned saved host Country")
    if countries[event.host_country].region != event.region:
        raise ValueError(f"Automatic Entry host region must match the owned saved Country: {countries[event.host_country].region}")
    return countries


def _applications(runtime, spec, life, stage, excluded):
    event = spec.source_event()
    countries = _countries(runtime, event)
    templates = entry_template_from_event_snapshot(event)
    engine = EntryEngine(DeterministicRng(spec.seed), spec.tuning, world_stream(runtime.world))
    date = life.week.calendar_position
    rng = engine.rng.branch(SeedScope.WEEK, date.calendar_year, date.year_week, event.event_id)
    perception = spec.perception
    profiles = _profiles(runtime, life)
    choices, selected = [], []
    target = EntryTarget.MAIN if stage == "main" else EntryTarget.QUALIFICATION
    for identity, record in _eligible(runtime, life, event):
        if identity.player_id in excluded:
            continue
        if identity.player_id not in profiles:
            raise ValueError("Reviewed automatic Entry requires an owned player profile")
        player, observation = _projection(runtime, identity, record, profiles[identity.player_id], perception, spec.seed, life.week)
        decision = engine.decide_entry(player=player, player_country=countries[player.nationality],
                                       event=event, template=templates, event_rng=rng)
        fact = {"decision": decision.model_dump(mode="json"), "self_perception": observation}
        choices.append(fact)
        if decision.target == target or (target == EntryTarget.QUALIFICATION and decision.target == EntryTarget.MAIN):
            selected.append(EntryDecisionEvidence(
                event_id=spec.edition_id, player_id=identity.player_id, target=target.value,
                source_decision_fingerprint=canonical_hash(fact),
            ))
    publications = spec.dates()["ranking_publication_week"]
    snapshot = runtime.ranking_at(publications.ordinal)
    if snapshot is None or (snapshot.week.season_index, snapshot.week.week) != (publications.season_index, publications.week):
        raise ValueError("Automatic Entry requires the exact Main-close Official publication")
    resolved, batch = validate_native_decisions(
        life, tuple(selected), slot_ordinal=1, batch_fp=canonical_hash(choices),
        context=canonical_hash([spec.fingerprint, snapshot.fingerprint, stage, POLICY]),
        policy_id=POLICY,
    )
    return {
        "resolution": resolved.model_dump(mode="json"),
        "ranking": snapshot.fingerprint,
        "ranking_week": publications.model_dump(mode="json"),
        "application_count": len(batch.submissions) if batch else 0,
        "decisions_fingerprint": canonical_hash(choices),
        "considered_count": len(choices),
    }


def _rows(runtime, spec, stage, snapshot):
    entry = _signed(runtime, spec, stage)
    resolved = NativeEntryResolution.model_validate_json(u_text(entry["resolution"]))
    if (
        entry["ranking"] != snapshot.fingerprint
        or entry["ranking_week"] != spec.dates()["ranking_publication_week"].model_dump(mode="json")
        or resolved.slot.week != spec.stage_weeks()[stage]
        or (resolved.slot.run_id, resolved.slot.branch_id) != (runtime.run_id, runtime.branch_id)
    ):
        raise G2IntegrityError("Saved automatic Entry differs from exact ranking or owner")
    batch = resolved.to_validated_entry_slot().to_submission_batch()
    rows = batch.submissions if batch else ()
    if len(rows) != entry["application_count"] or any(
        row.event_id != spec.edition_id or row.entry_window != stage for row in rows
    ):
        raise G2IntegrityError("Saved automatic Entry contains a foreign submission")
    return rows


def _frozen_draw_field(rt, spec, state, life, snapshot, main):
    q = _rows(rt, spec, "qualification", snapshot)
    eligible = {identity.player_id for identity, _ in _eligible(rt, life, spec.source_event())}
    apps = field_applications(tuple(row for row in (*main, *q) if row.player_id in eligible))
    ranking = TournamentRankingSnapshotAuthority(
        schema_version="tournament_ranking_snapshot_authority.v2",
        run_id=state.run_id, branch_id=state.branch_id, event_id=spec.edition_id,
        ranking_week=spec.dates()["ranking_publication_week"], ranking_snapshot=snapshot,
        adopted_by_command_id=command_id(spec, "draw"),
    )
    return native_qmain.build_field(spec, ranking, apps), ranking, apps


def withdrawal_options(runtime):
    """Only Managed Admin candidates, from the same exact field used by Preview."""
    spec = runtime.native_qmain
    if (
        not isinstance(spec, AutoQMainSpec) or runtime.pending or runtime.state != runtime.signed
        or runtime.state.week != spec.draw_week
        or _receipt(runtime, spec, "draw") or _receipt(runtime, spec, withdrawals.STAGE)
    ):
        return None
    state = runtime.signed
    from beta_engine.experiment_gen2.edition_promotion import _announced

    _signed(runtime, spec, "announce")
    if not _announced(state, spec):
        raise G2IntegrityError("Pre-draw options lack the actual Saved public announcement")
    life, _ = runtime._native_inputs()
    if (
        not life.policy.requires_turn_pro or life.week != state.week
        or (life.run_id, life.branch_id, life.fingerprint) != (state.run_id, state.branch_id, state.lifecycle_fingerprint)
    ):
        raise G2IntegrityError("Pre-draw options lack the exact owned lifecycle")
    publication = spec.dates()["ranking_publication_week"]
    snapshot = runtime.ranking_at(publication.ordinal)
    if snapshot is None or (snapshot.week.season_index, snapshot.week.week) != (publication.season_index, publication.week):
        raise G2IntegrityError("Pre-draw options lack the exact Main-close ranking")
    main = _rows(runtime, spec, "main", snapshot)
    field, _, _ = _frozen_draw_field(runtime, spec, state, life, snapshot, main)
    candidates = [
        {"player_id": pid, "field": lane}
        for lane, ids in (
            ("main", field.direct_main_player_ids),
            ("qualification", field.qualification_player_ids),
            ("reserve", field.below_qualification_cut_player_ids),
        )
        for pid in ids
    ]
    if not candidates:
        return None
    return {
        "schema_version": "native_pre_draw_withdrawal_options.v1",
        "edition_id": spec.edition_id,
        "command_id": command_id(spec, withdrawals.STAGE),
        "saved_revision_id": runtime.head_id,
        "week": state.week.model_dump(mode="json"),
        "candidates": candidates,
    }


class AutoEntryService(CalendarTourService):
    def __init__(self, runtime):
        super().__init__(None)
        self.runtime = runtime

    def _entry_checkpoint_allowed(self, checkpoint, command):
        return isinstance(self.runtime.native_qmain, AutoQMainSpec) and checkpoint.week == self.runtime.signed.week

    def _apply(self, _session, _ctx, state, authority, command, **_kwargs):
        rt = self.runtime
        spec = rt.native_qmain
        is_withdrawal = command.data.get("stage") == withdrawals.STAGE
        intent = withdrawals.intent(command.data) if is_withdrawal else AutoEntryCommand.model_validate_json(u_text(command.data))
        stage = intent.stage
        active_stage = "draw" if is_withdrawal else stage
        if (
            not isinstance(spec, AutoQMainSpec) or not is_auto(command)
            or command.edition_id is not None or authority is not None
            or intent.edition_id != spec.edition_id or command.command_id != command_id(spec, stage)
            or state.week != spec.stage_weeks()[active_stage] or state != rt.signed
            or rt.pending or _receipt(rt, spec, stage)
            or (is_withdrawal and _receipt(rt, spec, "draw"))
        ):
            raise ValueError("Automatic Entry needs the exact owned clean Saved week and stage")
        life, _ = rt._native_inputs()
        if (
            not life.policy.requires_turn_pro or life.week != state.week
            or (life.run_id, life.branch_id, life.fingerprint) != (state.run_id, state.branch_id, state.lifecycle_fingerprint)
        ):
            raise G2IntegrityError("Entry lifecycle does not own this Saved native week")
        info = {"schema_version": SCHEMA, "source": spec.fingerprint,
                "edition_id": spec.edition_id, "stage": stage, "week": state.week.model_dump(mode="json")}
        result = {"command_id": command.command_id, "action": command.action,
                  "manual_save_required": True, "entry": info}
        from beta_engine.experiment_gen2.edition_promotion import (
            _announced,
            _planned_edition,
        )

        if stage == "announce":
            planned = CalendarEditionAuthority(
                edition=_planned_edition(spec), created_command_id=command.command_id, created_saved_head=rt.head_id,
            )
            return state.model_copy(update={"editions": (*state.editions, planned)}), result
        _signed(rt, spec, "announce")
        if not _announced(state, spec):
            raise ValueError("Automatic Entry requires the actual Saved public announcement")
        if stage == "main":
            return state, {**result, "entry": {**info, **_applications(rt, spec, life, stage, set())}}
        publication = spec.dates()["ranking_publication_week"]
        snapshot = rt.ranking_at(publication.ordinal)
        if snapshot is None or (snapshot.week.season_index, snapshot.week.week) != (publication.season_index, publication.week):
            raise ValueError("Official Main-close ranking unavailable")
        main = _rows(rt, spec, "main", snapshot)
        if stage == "qualification":
            payload = _applications(rt, spec, life, stage, {row.player_id for row in main})
            return state, {**result, "entry": {**info, **payload}}
        field, ranking, apps = _frozen_draw_field(rt, spec, state, life, snapshot, main)
        if is_withdrawal:
            repaired = withdrawals.repair(intent, ranking=ranking, applications=apps, initial=field)
            proof = withdrawals.record(command, spec, field, repaired)
            return state, {**result, "withdrawal": proof, "withdrawal_fingerprint": canonical_hash(proof)}
        if withdrawn := _receipt(rt, spec, withdrawals.STAGE):
            field, proof_fingerprint = withdrawals.signed_repair(
                withdrawn, spec, expected_command_id=command_id(spec, withdrawals.STAGE),
                ranking=ranking, applications=apps, initial=field,
            )
            info["withdrawal_fingerprint"] = proof_fingerprint
        others = tuple(row for row in state.editions if row.edition.edition_id != spec.edition_id)
        if (len(field.direct_main_player_ids) != spec.shape.main_entrants - spec.shape.qualifier_spots
                or len(field.qualification_player_ids) != spec.shape.qualification_entrants):
            # Neither invent applicants nor silently choose a different format.
            return state.model_copy(update={"editions": others}), {
                **result, "entry": {**info, "outcome": "insufficient_applications",
                           "ranking": snapshot.fingerprint, "field": field.model_dump(mode="json")}}
        adopted, detail = native_qmain.bind_draw(rt, spec, command, ranking, field)
        return state.model_copy(update={"editions": (*others, adopted)}), {
            **result, **detail, "entry": {**info, "outcome": "drawn", "ranking": snapshot.fingerprint},
        }


def verify_draw_receipt(runtime, spec, binding, receipt, selected):
    command = receipt.request.get("command", {})
    try:
        entry = _signed(runtime, spec, "draw")
        snapshot = runtime.ranking_at(spec.dates()["ranking_publication_week"].ordinal)
        main = _rows(runtime, spec, "main", snapshot)
        qualification = _rows(runtime, spec, "qualification", snapshot)
    except (ValueError, AttributeError) as exc:
        raise G2IntegrityError("Automatic Draw is missing its exact saved Entry history") from exc
    if (
        command != {**command, "action": "resolve-live-entry", "edition_id": None,
                    "command_id": command_id(spec, "draw"), "expected_saved_head": binding.saved_revision_id,
                    "data": {"schema_version": SCHEMA, "edition_id": spec.edition_id, "stage": "draw"}}
        or not receipt.request.get("explicit_confirmation")
        or entry.get("outcome") != "drawn" or entry.get("ranking") != snapshot.fingerprint
        or binding.draw_input.ranking_snapshot_fingerprint != snapshot.fingerprint
        or not selected <= {row.player_id for row in (*main, *qualification)}
        or receipt.result.get("adopted_source_plan_fingerprint") != binding.source_plan_fingerprint
    ):
        raise G2IntegrityError("Automatic Draw differs from its owned signed Entry evidence")

    if withdrawn := _receipt(runtime, spec, withdrawals.STAGE):
        withdrawals.verify_binding(
            withdrawn, receipt, spec, binding, selected,
            expected_command_id=command_id(spec, withdrawals.STAGE),
        )
    elif binding.draw_input.withdrawn_player_ids or "withdrawal_fingerprint" in entry:
        raise G2IntegrityError("Automatic Draw is missing its signed pre-draw withdrawal")
