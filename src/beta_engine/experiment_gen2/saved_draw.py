"""Read authenticated Saved Draw plans for migrated and continuing FAX Runs."""

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.canonical_knockout_feeders import (
    CanonicalKnockoutFeederPlan,
    freeze_knockout_feeder_plan,
)
from beta_engine.application.fax_opening_history import CALENDAR, FIRST_LIVE, following_plan
from beta_engine.application.fax_opening_play import opening_schedule
from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_ID
from beta_engine.application.pre_alpha_fax_reference_opening import opening_plan_for
from beta_engine.application.saved_fax_knockout_feeders import read_saved_fax_draw
from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt
from beta_engine.domain.tournaments.opening_main import second_week_receipt
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text

KEY = "saved_draw_plans"


def capture_migration_plans(source, events):
    """Derive plans from the L2 Saved bytes already authenticated at import."""
    payload = {
        **source.payload,
        "content": {
            **source.payload["content"],
            "calendar_player_sporting_checkpoint": {
                "fingerprint": source.cp_fp,
                "state": source.cp.model_dump(mode="json"),
            },
        },
    }
    content_hash = source.compat_content_hash()
    plans = {}
    for season, event_id in events:
        if event_id in plans:
            raise ValueError("Duplicate Saved Draw migration event")
        draw = read_saved_fax_draw(
            payload, run_id=source.run_id, branch_id=source.branch_id,
            season=season, event_id=event_id,
        )
        plan = freeze_knockout_feeder_plan(
            source=draw, source_saved_revision_id=source.head_id,
            source_saved_content_hash=content_hash, calendar=source.clock,
        )
        plans[event_id] = plan.model_dump(mode="json")
    return plans


def _closed_first_receipt(runtime, sequence):
    if sequence.pages:
        page = runtime.sink.get_json(sequence.pages[0])
        digest = page["segments"][0]
    else:
        digest = sequence.tail[0]
    segment = runtime.sink.get_json(digest)
    sequence._check_segment(segment)
    if segment["start"] != 0 or not segment["elements"]:
        raise G2IntegrityError("Closed opening receipt has a foreign position")
    return CalendarTourReceipt.model_validate_json(runtime.sink.get_blob(segment["elements"][0]))


def first_receipt(runtime):
    """Read the first receipt by sequence position, including after L5 closes it."""
    sequence = runtime.closed["tour.receipts"]
    if not sequence.base:
        if not runtime.signed.receipts:
            raise ValueError("Missing earlier live Qualification receipt")
        return runtime.signed.receipts[0]
    return _closed_first_receipt(runtime, sequence)


def pending_entry(runtime):
    """Read the v5 W1 receipt even after the L5 window has closed it.

    W2 still holds both ranking publications. Reconstruct only the read model
    used by the native resolver, preserving the original physical sequences.
    """
    state = runtime.state
    if getattr(state, "opening_finals_race", None) is None:
        return {}
    if state.week.ordinal == 60 and state.week.season_index == 0:
        from beta_engine.experiment_gen2.fax_finals_entry import pending as finals_pending

        value = finals_pending(runtime)
        if value is not None:
            return value
    if state.week.ordinal >= 2:
        from beta_engine.experiment_gen2.fax_regular_sources import pending

        return pending(runtime)
    if state.week.ordinal != 1:
        return {}
    from beta_engine.application.fax_opening_week import pending_operations

    receipt = second_week_receipt(state)
    if receipt is not None:
        if receipt not in runtime.signed.receipts:
            raise ValueError("Save the W2 Entry before adopting Draws")
        return {}
    if runtime.closed["tour.receipts"].base:
        state = state.model_copy(update={"receipts": (first_receipt(runtime), *state.receipts)})
    return pending_operations(state, runtime.payload)


def has_saved_draw_sources(runtime):
    if runtime.signed.week.ordinal == 60 and not runtime.pending:
        from beta_engine.experiment_gen2.fax_finals_entry import receipt

        if receipt(runtime.signed):
            return True
    if KEY in runtime.summary["facts"]:
        return True
    if runtime.signed.week.ordinal >= 2 and not runtime.pending:
        from beta_engine.domain.tournaments.opening_main import regular_receipt

        return regular_receipt(runtime.signed, runtime.signed.week) is not None
    if runtime.signed.week.ordinal != 1 or runtime.pending:
        return False
    return second_week_receipt(runtime.signed) is not None


def require_resolved_entry(runtime):
    if pending_entry(runtime):
        raise ValueError(f"Resolve the simultaneous W{runtime.state.week.week} opening Entry operations first")


def required_draws(runtime):
    """IDs still missing from the signed week, including a not-yet-Saved adoption."""
    from beta_engine.domain.tournaments.opening_main import regular_receipt

    state = runtime.state
    if state.week.ordinal < 2 or not getattr(state, "opening_finals_race", None):
        return ()
    receipt = regular_receipt(state, state.week)
    if state.week.ordinal == 60:
        from beta_engine.experiment_gen2.fax_finals_entry import receipt as finals_receipt

        receipt = finals_receipt(state) or receipt
    if receipt is None:
        return ()
    adopted = {a.edition.edition_id for a in runtime.signed.editions if a.canonical_binding}
    return tuple(eid for eid in receipt.result["entry"]["draws"] if eid not in adopted)


def require_signed_draws(runtime):
    if missing := required_draws(runtime):
        raise ValueError("Adopt and Save all due FAX Draws before play: " + ", ".join(missing))


def _require_clean_review(runtime):
    if runtime.pointer_id != runtime.branch_id:
        raise ValueError("Saved Draw review requires the original sporting Branch")
    if runtime.pending or runtime.state != runtime.signed:
        raise ValueError("Saved Draw review requires a clean Saved Tour")
    require_resolved_entry(runtime)
    facts = runtime.summary["facts"]
    if "native_creation" in facts:
        raise ValueError("This native custom Tour has no reviewed FAX Saved Draw source")
    if not facts["root_prefix_verified"] or not has_saved_draw_sources(runtime):
        raise ValueError("Saved Draw review requires an authenticated migration")


def eligible_sources(runtime):
    """Select reviewed Draws due at this clean, authenticated Saved position."""
    _require_clean_review(runtime)
    facts = runtime.summary["facts"]
    if runtime.head_id == facts["migrated_from"]["revision_id"]:
        return facts[KEY], None
    return _following_sources(runtime)


def _require_draw_position(runtime):
    if runtime.header["branch_id"] != runtime.branch_id:
        raise ValueError("Saved Draw review requires a Branch-owned Saved revision")
    position = (runtime.saved.competition_root.schema_version,
                runtime.signed.week.season_index, runtime.signed.slot_cursor)
    if position != ("fax_sporting_root.v1", 0, 0):
        raise ValueError("Saved Draw review requires the start of the approved FAX week")


def _following_sources(runtime):
    _require_draw_position(runtime)
    packages = load_saved_run_package_state(
        runtime.payload, run_id=runtime.run_id, branch_id=runtime.branch_id,
    )
    plan = opening_plan_for(packages, CALENDAR) if packages else None
    following = following_plan(packages) if plan else None
    if not following:
        raise ValueError("Saved Draw review requires a reviewed following FAX schedule")
    if required_draws(runtime):
        return {eid: plan["season"] for eid in required_draws(runtime)}, packages
    return {
        eid: plan["season"] for eid, row in following["editions"].items()
        if row["draw"] == runtime.signed.week.week
    }, packages


def _migrated_plan(runtime, event_id, value):
    plan = CanonicalKnockoutFeederPlan.model_validate_json(u_text(value))
    draw = plan.source.draw
    actual = (plan.source_saved_revision_id, plan.calendar, draw.run_id, draw.branch_id, draw.event_id)
    if actual != (runtime.head_id, runtime.clock, runtime.run_id, runtime.branch_id, event_id):
        raise G2IntegrityError("Migrated Saved Draw plan names a foreign source")
    return plan


def plan_for(runtime, event_id, value, packages):
    if packages is None:
        return _migrated_plan(runtime, event_id, value)

    root = runtime.saved.competition_root
    if root.package_fingerprint != packages.fingerprint:
        raise G2IntegrityError("Saved FAX packages differ from the owned checkpoint")
    if event_id == FINALS_ID:
        from beta_engine.experiment_gen2.fax_finals_entry import saved_source as finals_source

        return freeze_knockout_feeder_plan(
            source=finals_source(runtime), source_saved_revision_id=runtime.head_id,
            source_saved_content_hash=runtime.head_root, calendar=runtime.clock,
        )
    if event_id not in following_plan(packages)["editions"]:
        from beta_engine.experiment_gen2.fax_regular_draw import saved_source

        source = saved_source(runtime, event_id)
        return freeze_knockout_feeder_plan(
            source=source, source_saved_revision_id=runtime.head_id,
            source_saved_content_hash=runtime.head_root, calendar=runtime.clock,
        )
    week = runtime.signed.week
    receipts = [first_receipt(runtime).model_dump(mode="json")] if event_id == FIRST_LIVE else []
    content = {
        **runtime.payload["content"],
        "calendar_player_sporting_checkpoint": {"state": root.model_dump(mode="json")},
        "calendar_tour_authority": {"state": {
            "week": week.model_dump(mode="json"),
            "slot_cursor": runtime.signed.slot_cursor,
            "receipts": receipts,
        }},
    }
    source = read_saved_fax_draw(
        {**runtime.payload, "content": content}, run_id=runtime.run_id,
        branch_id=runtime.branch_id, season=value, event_id=event_id,
    )
    return freeze_knockout_feeder_plan(
        source=source, source_saved_revision_id=runtime.head_id,
        source_saved_content_hash=runtime.head_root, calendar=runtime.clock,
    )


def reviewed_schedule(source):
    if source.source_event.event_id == FINALS_ID and source.schema_version == "fax_reference_player_draw.v2":
        from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalRoundSchedule

        return NativeCanonicalRoundSchedule(
            schema_version="native_canonical_round_schedule.v2", qualification=(), main=(2, 4, 6),
        )
    return opening_schedule(source)


def adoption_inputs(runtime):
    values, packages = eligible_sources(runtime)
    planned = []
    for event_id, value in values.items():
        if runtime.history_edition(event_id) is not None:
            continue
        plan = plan_for(runtime, event_id, value, packages)
        planned.append({
            "season": str(plan.source.source_event.season),
            "event_id": event_id,
            "source_plan_fingerprint": plan.fingerprint,
            "schedule": reviewed_schedule(plan.source).model_dump(mode="json"),
        })
    return planned


class SavedDrawService(CalendarTourService):
    """Reuse the production adoption reducer with a verified, frozen source."""

    def __init__(self, runtime, command):
        super().__init__(None)
        values, packages = eligible_sources(runtime)
        event_id = command.data.get("event_id")
        if not isinstance(event_id, str) or event_id not in values:
            raise ValueError("Saved Draw is not due at this revision")
        plan = plan_for(runtime, event_id, values[event_id], packages)
        if command.data.get("schedule") != reviewed_schedule(plan.source).model_dump(mode="json"):
            raise ValueError("Saved Draw requires the reviewed common Q/Main slots")
        life, prospect = runtime._native_inputs()
        receipt = first_receipt(runtime) if event_id == FIRST_LIVE else None
        if plan.source.live_qualification is not None:
            from beta_engine.experiment_gen2.fax_regular_sources import previous

            receipt = previous(runtime, plan.source.live_qualification.qualification)
        self.inputs = (life, prospect, plan, receipt)

    def _apply(self, _session, ctx, state, authority, command, **kwargs):
        return super()._apply(
            None, ctx, state, authority, command, _native_inputs=self.inputs, **kwargs
        )
