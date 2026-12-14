"""Resolve the first live slot from the exact native W1 opening sources."""

from sqlalchemy import text

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.fax_opening_draw import HistoricalCut
from beta_engine.application.fax_opening_history import (
    CALENDAR,
    EIGHT_MAIN,
    ELEVEN_NOTICE,
    FIRST_LIVE,
    HISTORY,
    following_plan,
    window_choices,
)
from beta_engine.application.native_entry_validation import (
    close_native_qualification,
    opening_wild_cards,
    require_active_professional,
)
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.core import DeterministicRng
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.entries import EntryEngine, EntryTarget, EntryTuningConfig
from beta_engine.domain.players.prestart_turn_pro import historical_professionals
from beta_engine.domain.players.turn_pro import require_professional_for_entry
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.fax_reference_player_draw import fax_reference_entry_capacity
from beta_engine.domain.tournaments.models import SeasonCalendarEvent
from beta_engine.domain.tournaments.prestart_entry import confirmed_binding, unbound_edition
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from beta_engine.infrastructure.db.tournament_application_submissions import (
    load_saved_application_submissions,
)


def _require_live_cut(binding, week, play):
    public = binding.public_at(week, play=play)
    error = "Qualification requires an open window and public Entry ranking"
    if not public or public["window"] != "qualification":
        raise ValueError(error)
    if not public["ranking"]:
        raise ValueError(error)
    if (binding.publication.effective.ordinal, binding.timing.main_open.ordinal) != (-1, -2):
        raise ValueError("The W1 Qualification must use the YW36 Entry cutoff")


def _original_live_event(packages):
    (entity,) = [
        e for e in packages.entities
        if e.source_package_id == CALENDAR and e.source_entity_id == FIRST_LIVE
    ]
    original = unbound_edition(entity)
    if original.content_fingerprint != entity.source_baseline_fingerprint:
        raise ValueError("The opening Edition was edited")
    return entity, SeasonCalendarEvent.model_validate(original.payload)


def _source(packages, week, *, joint=False):
    if not packages or following_plan(packages) != (ELEVEN_NOTICE if joint else EIGHT_MAIN):
        raise ValueError("This Run has no reviewed transition from historical Main to live Q")
    entity, event = _original_live_event(packages)
    play = entry_position(week.calendar, event.start_season_week - 1)
    binding = confirmed_binding(packages, entity, play)
    _require_live_cut(binding, week, play)
    return event, binding


def _is_original_main(item):
    return item.entry_window == "main" and item.submission_week.ordinal == -2


def _require_original_main(rows):
    error = "Expected distinct original YW35 Main submissions"
    if not rows or len({item.player_id for item in rows}) != len(rows):
        raise ValueError(error)
    if not all(map(_is_original_main, rows)):
        raise ValueError(error)


def _main_submissions(payload, scope):
    saved = load_saved_application_submissions(payload, **scope) or ()
    rows = tuple(item for item in saved if item.event_id == FIRST_LIVE)
    _require_original_main(rows)
    return rows, canonical_hash(sorted(item.fingerprint for item in rows))


def _live_candidates(life, event_id, main, choices):
    active = {p.player_id for p in life.players if p.status == "active"}
    proposals = {}
    for player, decision, source in choices:
        pid = player.player_id
        if pid in main or pid in proposals or pid not in active or decision.event_id != event_id:
            raise ValueError("Invalid live Entry candidate")
        require_professional_for_entry(life, pid, life.week)
        proposals[pid] = canonical_hash(source)
    return dict(sorted(proposals.items()))


def _entry_engine(world, packages):
    (version,) = [v for v in packages.package_versions if v.package_id == HISTORY]
    tuning = EntryTuningConfig.model_validate(version.provenance["tuning"])
    return EntryEngine(rng=DeterministicRng(world.bootstrap_seed), tuning=tuning)


def _choices(world, life, event, packages, main, *, target=EntryTarget.QUALIFICATION):
    engine = _entry_engine(world, packages)
    countries = WorldPackageRunAdapter.project_countries(
        packages, package_id=world.world_package_id
    ).countries
    choices = window_choices(
        world, life, historical_professionals(packages), {c.code: c for c in countries},
        [event], engine, life.week, target, main, check_retirement=True,
    )
    return _live_candidates(life, event.event_id, main, choices)


def _is_unplayed(checkpoint, state):
    return (
        getattr(checkpoint, "schema_version", None) == "fax_sporting_root.v1"
        and state.week.ordinal == 0
        and not state.slot_cursor
        and not state.editions
    )


def _saved_inputs(repository, scope, expected_revision_id):
    """Match native Inspect's single physical SQLite snapshot for every source."""
    with repository._session_factory() as session:
        session.execute(text("BEGIN"))
        ctx, current, signed = CalendarTourService(repository)._context(session, **scope)
        _, revision, world, _, checkpoint, saved, _ = ctx
        if (
            revision.saved_head_revision_id != expected_revision_id
            or revision.working_draft.status != "clean"
            or signed is None or current != signed or checkpoint != saved
            or not _is_unplayed(checkpoint, signed)
        ):
            raise ValueError("Live Q preview requires the clean unplayed native W1 head")
        return revision.saved_revision.payload, world, signed


def preview_first_live_qualification(repository, *, run_id, branch_id, expected_revision_id):
    """Use only the clean native root at slot zero, before any W1 action."""
    scope = {"run_id": run_id, "branch_id": branch_id}
    payload, world, signed = _saved_inputs(repository, scope, expected_revision_id)
    (life,) = load_saved_lifecycle(payload, **scope)
    return _review(payload, world, signed, life, expected_revision_id)[0]


def _review(payload, world, signed, life, expected_revision_id, *, joint=False):
    scope = {"run_id": signed.run_id, "branch_id": signed.branch_id}
    packages = load_saved_run_package_state(payload, **scope)
    event, binding = _source(packages, signed.week, joint=joint)
    if life.week != signed.week or life.fingerprint != signed.lifecycle_fingerprint:
        raise ValueError("The W1 roster differs from its Saved lifecycle")
    main, main_fp = _main_submissions(payload, scope)
    proposals = _choices(world, life, event, packages, {s.player_id for s in main})
    report = {
        "schema_version": "fax_first_live_qualification_preview.v1",
        **scope, "saved_revision_id": expected_revision_id,
        "event_id": event.event_id,
        "tour_fingerprint": signed.fingerprint,
        "week": life.week.model_dump(mode="json"),
        "announcement_fingerprint": binding.announcement.fingerprint,
        "entry_ranking_fingerprint": binding.publication.fingerprint,
        "main_count": len(main), "main_fingerprint": main_fp,
        "candidate_fingerprints": proposals,
    }
    return {**report, "preview_fingerprint": canonical_hash(report)}, event, binding, main


def nominate_next_below_cut(life, field):
    """Apply the approved test-world WC rule after the whole field is frozen."""
    capacity = field.capacity
    nominations = field.below_qualification_cut_player_ids[:capacity.wild_card_slots]
    if (
        len(field.direct_main_player_ids) != capacity.direct_main_slots
        or len(field.qualification_player_ids) != capacity.qualification_draw_size
        or len(nominations) != capacity.wild_card_slots
    ):
        raise ValueError("Incomplete field or WC candidates at Qualification closing")
    players = {p.player_id: p for p in life.players}
    for pid in nominations:
        require_active_professional(life, players, pid)
    return opening_wild_cards(field, field.event_id)


def _require_first_operation(checkpoint, state, command, joint):
    if (
        not _is_unplayed(checkpoint, state)
        or state.receipts
        or command.edition_id is not None
        or (command.data and not joint)
    ):
        raise ValueError("Live Entry must be the first native operation with no supplied choices")


def _concurrent_operations(joint, payload, world, state, life, command):
    if not joint:
        return None, {}
    from beta_engine.application.fax_opening_week import simultaneous_operations

    return simultaneous_operations(payload, world, state, life, command, choices=_choices)


def resolve_opening_qualification(ctx, state, command, *, native_inputs):
    """Build the same outcome during review, execution and complete native replay."""
    _, revision, world, _, checkpoint, _, _ = ctx
    joint = command.data == {"scope": "fax-opening-week.v1"}
    _require_first_operation(checkpoint, state, command, joint)
    payload = revision.saved_revision.payload
    if native_inputs is None:
        (life,) = load_saved_lifecycle(payload, run_id=state.run_id, branch_id=state.branch_id)
    else:
        # The final payload can include later weeks. Replay uses only the W1 owner.
        life = native_inputs[0]
    review, event, binding, main = _review(
        payload, world, state, life, command.expected_saved_head, joint=joint
    )
    concurrent, operations = _concurrent_operations(joint, payload, world, state, life, command)
    play = entry_position(life.week.calendar, event.start_season_week - 1)
    resolved, batch, field = close_native_qualification(
        life=life, play=play, binding=binding, authority=HistoricalCut(binding),
        capacity=fax_reference_entry_capacity(event), main=main,
        candidates=review["candidate_fingerprints"], slot_ordinal=1,
        concurrent_main=concurrent,
    )
    wc = nominate_next_below_cut(life, field)
    return {
        "schema_version": "fax_opening_week.v1" if joint else "fax_live_qualification.v1",
        **operations,
        "event_id": event.event_id,
        "review_fingerprint": review["preview_fingerprint"],
        "week": review["week"],
        "main_count": len(main),
        "main_fingerprint": review["main_fingerprint"],
        "entry_ranking_fingerprint": binding.publication.fingerprint,
        "qualification_count": len(review["candidate_fingerprints"]),
        "validation": resolved.model_dump(mode="json"),
        "submission_batch_fingerprint": batch.fingerprint if batch else None,
        "field": field.model_dump(mode="json"),
        "wc_policy": "fax-next-below-cut.v1",
        "wild_cards": wc.model_dump(mode="json"),
        "draw_week": binding.timing.draw.model_dump(mode="json"),
        "seed": int(canonical_hash([world.bootstrap_seed, event.event_id, "draw"])[:12], 16),
    }
