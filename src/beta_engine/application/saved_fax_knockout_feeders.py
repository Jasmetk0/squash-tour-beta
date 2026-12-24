"""Authenticate one explicit Saved head before deriving its initial FAX feeders."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from beta_engine.application.calendar_package_run_adapter import (
    CalendarPackageRunAdapter,
)
from beta_engine.application.canonical_knockout_feeders import (
    CanonicalKnockoutFeederPlan,
    freeze_knockout_feeder_plan,
)
from beta_engine.application.fax_saved_opening_draw import saved_opening_draw
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthority,
)
from beta_engine.domain.tournaments.fax_reference_player_draw import (
    FINALS_DRAW_INPUT_VERSIONS,
    FaxReferencePlayerDraw,
)
from beta_engine.domain.tournaments.prestart_entry import (
    BINDING,
    PrestartBinding,
    confirmed_binding,
    unbound_edition,
)

if TYPE_CHECKING:
    from beta_engine.infrastructure.db.repositories import (
        BranchSavedRevisionRecord,
        SimulationPersistenceRepository,
    )


@dataclass(slots=True)
class SavedFaxKnockoutFeederService:
    repository: SimulationPersistenceRepository

    def prepare(
        self,
        *,
        run_id: str,
        branch_id: str,
        season: str,
        event_id: str,
        expected_saved_revision_id: str,
    ) -> CanonicalKnockoutFeederPlan:
        plan, _ = self.prepare_with_revision(
            run_id=run_id, branch_id=branch_id, season=season, event_id=event_id,
            expected_saved_revision_id=expected_saved_revision_id,
        )
        return plan

    def prepare_with_revision(
        self,
        *,
        run_id: str,
        branch_id: str,
        season: str,
        event_id: str,
        expected_saved_revision_id: str,
    ) -> tuple[CanonicalKnockoutFeederPlan, BranchSavedRevisionRecord]:
        """Return the exact envelope used to build the plan for companion reads."""
        state = self.repository.get_branch_revision_state(branch_id=branch_id)
        revision = state.saved_revision
        if (state.run_id, state.saved_head_revision_id, revision.branch_id) != (
            run_id,
            expected_saved_revision_id,
            branch_id,
        ):
            raise ValueError(
                "FAX feeder source changed or requires a materialized Branch-owned Saved root"
            )
        plan = self._from_revision(
            revision=revision,
            run_id=run_id,
            branch_id=branch_id,
            season=season,
            event_id=event_id,
        )
        return plan, revision

    def reload(self, plan: CanonicalKnockoutFeederPlan) -> CanonicalKnockoutFeederPlan:
        """Reauthenticate the original reachable Saved source after later Saves.

        Never resolve a serialized plan by ID alone or silently adopt the latest
        head. Native inherited-Branch remapping still needs its own v4 consumer.
        """
        run_id, branch_id = plan.source.draw.run_id, plan.source.draw.branch_id
        history = self.repository.get_branch_saved_revision_history(
            run_id=run_id,
            branch_id=branch_id,
        )
        revision = next(
            (
                r
                for r in history.saved_revisions
                if r.revision_id == plan.source_saved_revision_id
            ),
            None,
        )
        if revision is None or revision.branch_id != branch_id:
            raise ValueError(
                "Feeder source revision is not reachable in its exact owner Branch"
            )
        rebuilt = self._from_revision(
            revision=revision,
            run_id=run_id,
            branch_id=branch_id,
            season=str(plan.source.source_event.season),
            event_id=plan.source.draw.event_id,
        )
        if rebuilt != plan:
            raise ValueError(
                "Serialized feeder plan differs from authenticated Saved source"
            )
        return rebuilt

    def _from_revision(self, *, revision, run_id, branch_id, season, event_id):
        source = read_saved_fax_draw(
            revision.payload,
            run_id=run_id,
            branch_id=branch_id,
            season=season,
            event_id=event_id,
        )
        from beta_engine.application.run_calendar_read_authority import (
            resolve_revision_run_calendar,
        )

        with self.repository._session_factory() as session:
            clock = resolve_revision_run_calendar(
                session,
                run_id=run_id,
                revision_id=revision.revision_id,
                _repository=self.repository,
            )
        return freeze_knockout_feeder_plan(
            source=source,
            source_saved_revision_id=revision.revision_id,
            source_saved_content_hash=revision.content_hash,
            calendar=clock,
        )


def _planned_finals(packages, calendar, event, entity, root):
    """Only the verified optional Finals plan can use v10/v11 on a v5 root."""
    from beta_engine.application.pre_alpha_fax_reference_finals import (
        FINALS_KEY,
        FaxReferenceFinalsPlan,
    )

    raw = event.event_level_overrides.get(FINALS_KEY)
    if raw is None:
        return False
    plan = FaxReferenceFinalsPlan.model_validate(raw)
    plan.validate_calendar(calendar.calendar.events)
    versions = [
        v for v in packages.package_versions if v.package_id == calendar.package_id
        and v.source_version == entity.source_package_version
    ]
    if (
        plan.finals_event_id != event.event_id or len(versions) != 1
        or versions[0].provenance.get(FINALS_KEY) != raw
        or BINDING in event.event_level_overrides
    ):
        raise ValueError("Saved Finals must match the original Calendar plan")
    if (root.get("schema_version") == "fax_sporting_root.v1"
            and root.get("package_fingerprint") != packages.fingerprint):
        raise ValueError("Saved Finals do not match the v5 competition root")
    return True


def _read_physical_draw_component(payload, *, run_id, branch_id):
    # Native package-only Draws have no relational history projection. If a
    # component is present, even an empty or malformed one, it must still pass
    # the original complete validator before the source can be selected.
    if payload.get("content", {}).get("simulation_slot_match_state") is None:
        return {}
    from beta_engine.infrastructure.db.simulation_slot_state import (
        load_saved_simulation_slot_component,
    )

    return load_saved_simulation_slot_component(payload, run_id=run_id, branch_id=branch_id) or {}


def read_saved_fax_draw(payload, *, run_id, branch_id, season, event_id):
    """Restore-grade source extraction; caller authenticates physical Saved envelope."""
    packages = load_saved_run_package_state(payload, run_id=run_id, branch_id=branch_id)
    if packages is None:
        raise ValueError("Save the copied FAX Calendar before preparing feeders")
    calendar = CalendarPackageRunAdapter.project_calendar(
        packages,
        package_id=CalendarPackageRunAdapter.package_id_for_season(season),
    )
    event = next((e for e in calendar.calendar.events if e.event_id == event_id), None)
    if event is None:
        raise KeyError("FAX feeder Edition is absent from this Saved Calendar")
    entity = next(
        e
        for e in packages.entities
        if e.source_package_id == calendar.package_id and e.source_entity_id == event_id
    )
    if BINDING in event.event_level_overrides:
        import json
        record = PrestartBinding.model_validate_json(json.dumps(event.event_level_overrides[BINDING]))
        clock = record.timing.main_open.calendar
        play = RunWeekPosition(calendar=clock, season_index=int(season.split("/")[0]) - clock.start_year,
                               week=event.start_season_week)
        confirmed_binding(packages, entity, play)
        entity = unbound_edition(entity)
    if entity.content_fingerprint != entity.source_baseline_fingerprint:
        raise ValueError("FAX feeder source Edition was edited after Package adoption")
    component = _read_physical_draw_component(payload, run_id=run_id, branch_id=branch_id)
    if any(r["event_id"] == event_id for r in component.get("draw_revisions", ())):
        raise ValueError("Revised Draw needs its versioned native execution boundary")
    inputs = next(
        (r for r in component.get("draw_inputs", ()) if r["event_id"] == event_id),
        None,
    )
    draw = next(
        (r for r in component.get("draw_authorities", ()) if r["event_id"] == event_id),
        None,
    )
    root = (
        payload["content"]
        .get("calendar_player_sporting_checkpoint", {})
        .get("state", {})
    )
    if root.get("schema_version") == "calendar_sporting_checkpoint.v13":
        root = root["competition_root"]
    planned_finals = _planned_finals(packages, calendar, event, entity, root)
    if (
        not planned_finals and root.get("schema_version") == "fax_sporting_root.v1"
        and root.get("package_fingerprint") == packages.fingerprint
    ):
        if inputs or draw:
            raise ValueError("Ambiguous opening Draw authority")
        return saved_opening_draw(
            packages, calendar, event,
            tour=payload["content"].get("calendar_tour_authority", {}).get("state"),
        )
    if inputs is None or draw is None:
        raise ValueError("Manual Save of canonical Draw Input and Draw is required")
    draw_input = TournamentDrawInputAuthority.model_validate_json(inputs["payload_json"])
    finals = draw_input.schema_version in FINALS_DRAW_INPUT_VERSIONS
    if finals != planned_finals:
        raise ValueError("Finals Draw Input and reviewed Calendar plan disagree")
    if finals:
        from beta_engine.application.saved_fax_finals_draw_source import (
            validate_saved_fax_finals_draw_source,
        )

        validate_saved_fax_finals_draw_source(
            component, inputs, draw_input,
            event=event, calendar_content_fingerprint=calendar.content_fingerprint,
        )
    source = FaxReferencePlayerDraw(
        schema_version=(
            "fax_reference_player_draw.v2" if finals else "fax_reference_player_draw.v1"
        ),
        run_package_state_fingerprint=packages.fingerprint,
        calendar_projection_fingerprint=calendar.fingerprint,
        source_event=event,
        draw_input=draw_input,
        draw=TournamentDrawAuthority.model_validate_json(draw["payload_json"]),
    )
    return source
