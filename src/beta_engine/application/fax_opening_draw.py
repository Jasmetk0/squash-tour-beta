"""Rebuild both W1 Draws from the actual Saved automatic submission ledger."""

from dataclasses import dataclass

from beta_engine.application.fax_opening_history import (
    CALENDAR,
    EIGHT_MAIN,
    ELEVEN_NOTICE,
    FIRST_LIVE,
    HISTORY,
    SEVEN,
    document,
    following_plan,
    generate_history,
    opening_events,
    participation,
)
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.entries import EntryTuningConfig
from beta_engine.domain.players.prestart_turn_pro import historical_professionals
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.simulation_slots import fingerprint
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthorityBuilder,
    requires_padded_qualification_sections,
)
from beta_engine.domain.tournaments.edition_entry_timing import resolve_entry_timing
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldResolver
from beta_engine.domain.tournaments.fax_reference_player_draw import (
    fax_reference_entry_capacity,
)
from beta_engine.domain.tournaments.prestart_entry import (
    PrestartBinding,
    confirmed_binding,
)
from beta_engine.domain.tournaments.prestart_participation import participation_index
from beta_engine.domain.tournaments.saved_application_validation_slots import (
    load_saved_application_validation_slots,
)
from beta_engine.domain.tournaments.saved_run_entry_decision_slots import (
    load_saved_run_entry_decision_slots,
)
from beta_engine.domain.tournaments.saved_tournament_application_submissions import (
    load_saved_application_submissions,
)
from beta_engine.domain.tournaments.wild_card_authority import (
    TournamentWildCardAuthorityBuilder,
)

DRAWS = "fax-opening-draws-v1"


@dataclass(frozen=True)
class HistoricalCut:
    """The ranking interface used by the canonical cut and Draw Input builders."""

    binding: PrestartBinding

    @property
    def run_id(self):
        return self.binding.announcement.run_id

    @property
    def branch_id(self):
        return self.binding.announcement.branch_id

    @property
    def event_id(self):
        return self.binding.announcement.event_id

    @property
    def ranking_snapshot(self):
        return self.binding.publication

    @property
    def ranking_snapshot_fingerprint(self):
        return self.ranking_snapshot.fingerprint

    @property
    def fingerprint(self):
        return self.binding.fingerprint


def _intact_entity(entities, row):
    entity = entities.get(row.source_entity_id)
    return (
        entity is not None
        and entity.content_fingerprint == row.fingerprint
        and entity.source_baseline_fingerprint == row.fingerprint
        and entity.provenance == "package"
    )


def require_document(packages, doc):
    versions = [v for v in packages.package_versions if v.package_id == doc.package_id]
    entities = {
        e.source_entity_id: e
        for e in packages.entities
        if e.source_package_id == doc.package_id
    }
    if (
        len(versions) != 1
        or versions[0].source_fingerprint != doc.source_fingerprint
        or len(entities) != len(doc.entities)
        or not all(_intact_entity(entities, row) for row in doc.entities)
    ):
        raise ValueError(f"Saved {doc.package_id} differs from its reproduced source")


def _validation_audit(packages):
    metadata = [
        entity for entity in packages.entities
        if entity.source_package_id == CALENDAR and entity.entity_kind == "calendar.metadata.v1"
    ]
    if len(metadata) != 1:
        raise ValueError("Missing or ambiguous opening Calendar metadata")
    return metadata[0].payload.get("prestart_validations")


def _require_saved_slots(payload, life, resolved):
    source = load_saved_run_entry_decision_slots(
        payload, run_id=life.run_id, branch_id=life.branch_id
    )
    if not source or source != tuple(row.slot for row in resolved):
        raise ValueError("Opening validations differ from the original Saved Entry slots")
    life_fp = life.fingerprint
    if any(slot.source_active_players_fingerprint != life_fp for slot in source):
        raise ValueError("Opening Entry slot differs from its Saved lifecycle")


def _original_action(decision, slot, actions):
    action = actions.get(decision.source_decision_fingerprint)
    if action is None:
        raise ValueError("Missing original opening application")
    if (action.event_id, action.player_id, action.action) != (
        decision.event_id, decision.player_id, decision.target.lower()
    ):
        raise ValueError("Saved Entry decision differs from the original application")
    if (action.effective, action.decision_slot_ordinal) != (slot.week, slot.decision_slot_ordinal):
        raise ValueError("Saved Entry decision differs from the original application date")
    return action.fingerprint


def _require_original_batch(slot, actions):
    originals = [_original_action(d, slot, actions) for d in slot.decisions]
    if canonical_hash(originals) != slot.source_entry_batch_fingerprint:
        raise ValueError("Opening Entry slot differs from its original application batch")
    decisions = [d.model_dump(mode="json") for d in slot.decisions]
    if fingerprint(decisions) != slot.source_application_decisions_fingerprint:
        raise ValueError("Opening Entry slot differs from its original decisions")


def _project_submissions(slots, actions):
    # Both Saved readers enforce the same order by week, slot and application ID.
    # Replay the writer's projection instead of reimplementing a subset of its fields.
    for resolved in slots:
        if len(resolved.slot.decisions) != len(resolved.validations):
            raise ValueError("Each opening decision requires exactly one verdict")
        _require_original_batch(resolved.slot, actions)
        batch = resolved.to_validated_entry_slot().to_submission_batch()
        if batch is None:
            raise ValueError("Missing valid opening submissions")
        yield from batch.submissions


def _historical_applications(packages):
    actions = {}
    for action in participation_index(packages).values():
        if action.action == "definitive_wc":
            continue
        if action.source_fingerprint in actions:
            raise ValueError("Duplicate historical application source")
        actions[action.source_fingerprint] = action
    return actions


def _submission_verdicts(slots):
    verdicts = {}
    for slot in slots:
        for verdict in slot.validations:
            if verdict.application_id in verdicts:
                raise ValueError("Duplicate Saved application verdict")
            verdicts[verdict.application_id] = verdict
    return verdicts


def _require_complete_windows(actions, verdicts, submissions):
    error = "Validate and Save both complete historical application windows before drawing"
    if not (actions and len(actions) == len(verdicts) == len(submissions)):
        raise ValueError(error)
    if set(actions) != {v.source_decision_fingerprint for v in verdicts.values()}:
        raise ValueError(error)


def _applications(payload, packages, life):
    if (packages.run_id, packages.branch_id) != (life.run_id, life.branch_id):
        raise ValueError("Foreign opening application history")
    scope = {"run_id": life.run_id, "branch_id": life.branch_id}
    slots = load_saved_application_validation_slots(payload, **scope) or ()
    submissions = load_saved_application_submissions(payload, **scope) or ()
    actions = _historical_applications(packages)
    verdicts = _submission_verdicts(slots)
    _require_complete_windows(actions, verdicts, submissions)
    _require_saved_slots(payload, life, slots)
    if _validation_audit(packages) != {row.slot.fingerprint: row.fingerprint for row in slots}:
        raise ValueError("Opening validations differ from their Saved audit")
    if tuple(_project_submissions(slots, actions)) != submissions:
        raise ValueError("Saved submissions differ from the original validation outcomes")
    return submissions


def first_live_mains(payload, packages, life):
    """Recover 008 from the complete Saved ledger before excluding anyone from live Q."""
    return tuple(s for s in _applications(payload, packages, life) if s.event_id == FIRST_LIVE)


def _opening_field(event, authority, apps, following):
    eid = event.event_id
    field = TournamentEntryFieldResolver.build_initial(
        authority=authority,
        applications=[s.to_entry_field_application() for s in apps],
        capacity=fax_reference_entry_capacity(event),
    )
    # Test-only nomination policy: best remaining committed applicants after the Q cut.
    nominations = field.below_qualification_cut_player_ids[
        : field.capacity.wild_card_slots
    ]
    if following in (SEVEN, EIGHT_MAIN, ELEVEN_NOTICE) and len(nominations) != field.capacity.wild_card_slots:
        raise ValueError(
            f"{eid} requires enough available applicants below the Q cut"
        )
    wc = TournamentWildCardAuthorityBuilder.build(
        field=field,
        field_sequence=1,
        command_id="fax-wc-" + eid,
        original_wild_card_player_ids=nominations,
    )
    return field, wc, nominations


@dataclass(frozen=True)
class _OpeningRoster:
    life: object
    players: dict
    professionals: dict

    def awards(self, play, binding, field, wc, nominations):
        at = resolve_entry_timing(binding.timing, play)["qualification_close"]
        for pid in nominations:
            source = {
                "policy": "fax-next-below-cut.v1",
                "player": pid,
                "field": field.fingerprint,
                "wc": wc.fingerprint,
            }
            action = participation(
                self.life,
                self.players[pid],
                binding.announcement,
                at,
                "definitive_wc",
                source,
                binding.publication.fingerprint,
            )
            action.verify(
                binding=binding,
                play=play,
                lifecycle=self.life,
                professional=self.professionals.get(pid),
            )
            yield action.model_dump(mode="json")


def _draw_record(authority, field, wc, seed, play, used):
    eid = authority.event_id
    timing = authority.binding.timing
    source = {
        "event_id": eid,
        "draw_week": timing.draw.model_dump(mode="json"),
        "field": field.model_dump(mode="json"),
        "wild_cards": wc.model_dump(mode="json"),
    }
    if play.ordinal:
        # Keep the bracket unassigned until the approved Draw week.
        return {
            "schema_version": "fax_following_field.v1",
            "record_id": "field-" + eid,
            **source,
            "seed": seed,
        }
    inputs, draw = draw_from_field(authority, field, wc, seed)
    ids = {
        *inputs.direct_main_player_ids,
        *inputs.qualification_player_ids,
        *inputs.wild_card_player_ids,
    }
    if used.intersection(ids):
        raise ValueError("Conflicting opening commitments")
    used.update(ids)
    return {
        "schema_version": "fax_opening_draw.v1",
        "record_id": "draw-" + eid,
        **source,
        "draw_input": inputs.model_dump(mode="json"),
        "draw": draw.model_dump(mode="json"),
    }


def _requires_live_qualification(following, eid, apps):
    if following not in (EIGHT_MAIN, ELEVEN_NOTICE) or eid != FIRST_LIVE:
        return False
    if not apps or any(s.entry_window != "main" for s in apps):
        raise ValueError("008 requires historical Main submissions only")
    # Main closes in YW36. No field, WC or bracket exists before live Q.
    return True


def build_draws(payload, packages, world, life):
    (version,) = [v for v in packages.package_versions if v.package_id == HISTORY]
    following = following_plan(packages)
    history, publications, _ = generate_history(
        world,
        life,
        packages,
        EntryTuningConfig.model_validate(version.provenance["tuning"]),
        following=following,
    )
    require_document(packages, history)
    submissions = _applications(payload, packages, life)
    players = {p.player_id: p for p in life.players}
    professionals = historical_professionals(packages)
    roster = _OpeningRoster(life, players, professionals)
    records = []
    used = set()
    for event, entity, timing in opening_events(
        packages, life.week, following=following
    ):
        play = entry_position(life.week.calendar, event.start_season_week - 1)
        binding = confirmed_binding(packages, entity, play)
        publication = publications[event.event_id]
        if binding.publication != publication or binding.timing != timing:
            raise ValueError("Draw requires the reproduced historical publication")
        authority = HistoricalCut(binding)
        eid = event.event_id
        apps = [s for s in submissions if s.event_id == eid]
        if _requires_live_qualification(following, eid, apps):
            continue
        field, wc, nominations = _opening_field(event, authority, apps, following)
        records.extend(roster.awards(play, binding, field, wc, nominations))
        seed = int(canonical_hash([world.bootstrap_seed, eid, "draw"])[:12], 16)
        records.append(_draw_record(authority, field, wc, seed, play, used))
    return document(
        DRAWS,
        records,
        {
            "publication": next(iter(publications.values())).fingerprint,
            "submissions": canonical_hash(sorted(s.fingerprint for s in submissions)),
            "wc_policy": "fax-next-below-cut.v1",
        },
    )


def draw_from_field(authority, field, wc, seed):
    eid = authority.event_id
    inputs = TournamentDrawInputAuthorityBuilder.build(
        authority=authority,
        field=field,
        field_sequence=1,
        command_id="fax-input-" + eid,
        draw_seed=seed,
        main_seed_count=None,
        qualification_seed_count=None,
        schema_version=(
            "tournament_draw_input_authority.v12"
            if requires_padded_qualification_sections(field.capacity)
            else "tournament_draw_input_authority.v3"
        ),
        wild_card_authority=wc,
    )
    draw = TournamentDrawAuthorityBuilder.build(
        draw_input=inputs, command_id="fax-draw-" + eid
    )
    return inputs, draw
