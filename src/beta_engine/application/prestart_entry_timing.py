"""Historical preparation within the same reviewed Calendar command."""

from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.edition_entry_timing import PrestartEntryTiming
from beta_engine.domain.tournaments.prestart_entry import (
    BINDING,
    edition_version,
    resolve_records,
)

# Digest of the reviewed #2080 fixture. No dependency on that draft's materializer.
FAX_OPENING = "a1ebbba477f368c3ee789dae896f1f02ff27e640fd244aa49ffe77dc5fe7cd18"


def _require_opening_clock(play, entity, plan, version):
    if (
        play.calendar.weeks_per_year,
        play.calendar.season_start_year_week,
        play.calendar.start_year,
        play.ordinal,
        entity.source_package_fingerprint,
    ) != (
        61,
        plan["play_year_week"],
        plan["calendar_year"],
        0,
        version.source_fingerprint,
    ):
        raise ValueError("Opening plan differs from the copied FAX Calendar")


def _require_opening_edition(entity, plan):
    row = entity.payload
    shape = (
        ("GOLD", 24, 16)
        if entity.source_entity_id == plan["edition_ids"][0]
        else ("PLATINUM", 32, 24)
    )
    if (
        row.get("season"),
        row.get("calendar_year"),
        row.get("year_week"),
        row.get("end_season_week"),
        row.get("category"),
        row.get("main_draw_size"),
        row.get("qualification_draw_size"),
        row.get("qualifier_spots"),
        row.get("ranking_status"),
        row.get("tour_level"),
    ) != (
        plan["season"],
        plan["calendar_year"],
        plan["play_year_week"],
        1,
        *shape,
        4,
        "ranked",
        "WORLD_TOUR",
    ):
        raise ValueError("Opening plan differs from its reviewed Edition")


def _timing_for_plan(play, plan):
    def at(week, year=plan["calendar_year"]):
        return PrestartWeek(
            calendar=play.calendar,
            calendar_year=year,
            year_week=week,
        )

    return PrestartEntryTiming(
        schema_version="prestart_entry_timing.v1",
        announcement=at(plan["announcement_year_week"]),
        main_open=at(plan["main_entry_year_weeks"][0]),
        main_duration_weeks=len(plan["main_entry_year_weeks"]),
        qualification_duration_weeks=len(plan["qualification_entry_year_weeks"]),
        draw=at(plan["draw_year_week"]),
    )


def planned_opening(state, entity, play):
    for version in state.package_versions:
        if (
            version.package_id != entity.source_package_id
            or "fax_reference_opening" not in version.provenance
        ):
            continue
        plan = version.provenance["fax_reference_opening"]
        if canonical_hash(plan) != FAX_OPENING:
            raise ValueError("Unreviewed FAX opening dates")
        if entity.source_entity_id not in plan["edition_ids"]:
            return None
        _require_opening_clock(play, entity, plan, version)
        _require_opening_edition(entity, plan)
        return _timing_for_plan(play, plan)
    return None


def _checked_binding(state, entity, play, timing, old, blockers):
    planned = planned_opening(state, entity, play)
    if planned is not None and timing != planned:
        raise ValueError("Entry timing differs from the approved FAX opening")
    overrides = entity.payload.get("event_level_overrides", {})
    if (
        old is not None
        and old != timing.model_dump(mode="json")
        or "native_announcement_week" in overrides
    ):
        raise ValueError("Cannot replace existing Entry history")
    binding, missing = resolve_records(state, entity, timing, play)
    blockers.extend(missing)
    bound = BINDING in overrides
    if bound and (
        not binding or overrides[BINDING] != binding.model_dump(mode="json") or not old
    ):
        raise ValueError("Historical binding no longer matches the imported records")
    return bound, binding, missing


def _binding_status(bound, blockers):
    if bound:
        return "bound"
    return "missing_prerequisite" if blockers else "ready_for_explicit_confirmation"


def _preflight_status(missing, blockers):
    if missing:
        return "missing_content"
    return "blocked" if blockers else "ready"


def historical_preview(
    *, state, entity, play, timing, old, resolved, branch, draft, blockers
):
    bound, binding, missing = _checked_binding(state, entity, play, timing, old, blockers)
    body = {
        "schema_version": "run_edition_entry_timing_preview.v2",
        "run_id": state.run_id,
        "branch_id": state.branch_id,
        "package_id": entity.source_package_id,
        "event_id": entity.source_entity_id,
        "saved_head_revision_id": branch.saved_head_revision_id,
        "draft_version": draft.draft_version,
        "state_fingerprint": state.fingerprint,
        "edition_fingerprint": entity.content_fingerprint,
        "edition_version": edition_version(entity),
        "timing": timing.model_dump(mode="json"),
        "before": old,
        "resolved": {
            k: v if isinstance(v, str) else v.model_dump(mode="json")
            for k, v in resolved.items()
        },
        "ranking_snapshot_fingerprint": binding.publication.fingerprint
        if binding
        else None,
        "ranking_authority_fingerprint": binding.fingerprint if bound else None,
        "ranking_will_be_bound": not blockers and not bound,
        "ranking_binding_status": _binding_status(bound, blockers),
        "configuration_state": "working_draft",
        "timing_and_ranking_ready": bound and not blockers,
        "preflight_status": _preflight_status(missing, blockers),
        "automatic_eligibility_status": "requires_saved_participation" if bound else "missing_history",
        "can_confirm_configuration": not blockers and not bound,
        "blockers": blockers,
    }
    return body | {"preview_fingerprint": canonical_hash(body)}
