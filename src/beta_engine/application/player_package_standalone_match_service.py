"""Opening Player Package standalone command on existing SQLite/match authority."""
from __future__ import annotations

import json
from dataclasses import dataclass

from sqlalchemy import select, text, update

from beta_engine.application.calendar_standalone_match_service import CalendarStandaloneMatchCommand
from beta_engine.application.run_calendar_read_authority import resolve_saved_run_calendar
from beta_engine.core import DeterministicRng
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.matches.match_engine import MatchEngine
from beta_engine.domain.matches.models import MatchContext
from beta_engine.domain.players.player_package_match import (
    PlayerPackageCanonicalMatchSource, PlayerPackageStandaloneMatch,
    player_package_match_anchor, player_package_participant, verify_player_package_match,
)
from beta_engine.domain.players.player_package_runtime import PlayerPackageInitialWorldState
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.run_revisions import DIRTY_WORKING_DRAFT_STATUS, RUN_WORKING_DRAFT_SCHEMA_VERSION


@dataclass(slots=True)
class PlayerPackageStandaloneMatchService:
    repository: object

    def _context(self, session, *, run_id, branch_id):
        from beta_engine.infrastructure.db.initial_world_state import get_initial_world, load_saved_initial_world
        from beta_engine.infrastructure.db.models import RunBranchModel, RunContainerModel, BranchSavedRevisionModel

        run, branch = session.get(RunContainerModel, run_id), session.get(RunBranchModel, branch_id)
        if run is None or branch is None or branch.run_id != run_id:
            raise KeyError("Player Package match Run/Branch not found")
        if (
            run.read_only or run.storage_kind != "custom_local" or branch.read_only
            or branch.status != "active" or run.status not in ("working", "completed")
        ):
            raise ValueError("Player Package match requires an active writable custom Run/Branch")
        head = session.get(BranchSavedRevisionModel, branch.saved_head_revision_id)
        if head is None or head.payload_schema_version in ("native_fork_saved_root.v1", "native_fork_saved_root.v2"):
            raise ValueError("Player Package match cannot write a native fork aggregate")
        revision = self.repository._validated_branch_revision_state_in_session(session=session, branch=branch)
        clock = resolve_saved_run_calendar(
            session, run_id=run_id, branch_id=branch_id, _repository=self.repository
        )
        world = get_initial_world(session, run_id=run_id, branch_id=branch_id)
        saved = load_saved_initial_world(revision.saved_revision.payload, run_id=run_id, branch_id=branch_id)
        if (
            not isinstance(world, PlayerPackageInitialWorldState)
            or not isinstance(saved, PlayerPackageInitialWorldState)
            or world.fingerprint != saved.fingerprint
        ):
            raise ValueError("Explicitly Save the Player Package population before playing")
        if (
            clock.schema_version != "run_calendar.v1"
            or (clock.weeks_per_year, clock.season_start_year_week, clock.start_year)
            != (world.run_calendar.weeks_per_year, world.run_calendar.season_start_year_week,
                world.run_calendar.start_year)
            or clock.season_count < world.run_calendar.season_count
        ):
            raise ValueError("Player Package match clock differs from its Saved population")
        return clock, revision, world

    @staticmethod
    def _require_opening_workspace(session, *, run_id, branch_id):
        from beta_engine.infrastructure.db.models import (
            AuthoritativeWorldStateModel, CalendarPlayerSportingCheckpointModel,
            CalendarTourAuthorityModel, PlayerHealthWeekStateModel,
            PlayerSportingWeekStateModel, SimulationSlotModel,
        )
        for model in (
            AuthoritativeWorldStateModel, CalendarPlayerSportingCheckpointModel,
            CalendarTourAuthorityModel, PlayerHealthWeekStateModel,
            PlayerSportingWeekStateModel, SimulationSlotModel,
        ):
            if session.scalar(select(model.run_id).where(
                model.run_id == run_id, model.branch_id == branch_id
            ).limit(1)) is not None:
                raise ValueError("Standalone Player match cannot bypass existing sporting/Health authority")

    def inspect(self, *, run_id: str, branch_id: str) -> dict:
        from beta_engine.infrastructure.db.calendar_standalone_match_state import load_match_rows, load_saved_calendar_match

        with self.repository._session_factory() as session:
            session.execute(text("BEGIN"))
            clock, revision, world = self._context(session, run_id=run_id, branch_id=branch_id)
            rows = load_match_rows(session, run_id=run_id, branch_id=branch_id)
            if len(rows) > 1 or any(not isinstance(row, PlayerPackageStandaloneMatch) for row in rows):
                raise ValueError("Another sporting owner occupies this standalone workspace")
            saved = load_saved_calendar_match(
                revision.saved_revision.payload, run_id=run_id, branch_id=branch_id
            )
            if saved is not None and (not rows or saved.fingerprint != rows[0].fingerprint):
                raise ValueError("Saved Player match differs from live evidence")
            if rows:
                verify_player_package_match(world, rows[0], replay=False)
            return {
                "schema_version": "calendar_standalone_match_inspection.v2",
                "run_id": run_id, "branch_id": branch_id, "run_calendar": clock.to_metadata(),
                "saved_head_revision_id": revision.saved_head_revision_id,
                "draft_version": revision.working_draft.draft_version,
                "initial_world_fingerprint": world.fingerprint,
                "player_ids": [player.player_id for player in world.players],
                "match": rows[0].model_dump(mode="json") if rows else None,
                "match_fingerprint": rows[0].fingerprint if rows else None,
                "saved": saved is not None,
                "working_status": revision.working_draft.status,
            }

    def simulate(self, *, run_id: str, branch_id: str, command: CalendarStandaloneMatchCommand) -> dict:
        from beta_engine.infrastructure.db.calendar_standalone_match_state import load_match_rows, put_match
        from beta_engine.infrastructure.db.models import BranchWorkingDraftModel

        request_fp = canonical_hash({
            "schema_version": "player_package_standalone_command.v1",
            "run_id": run_id, "branch_id": branch_id, "command": command.model_dump(mode="json"),
        })
        with self.repository._session_factory.begin() as session:
            session.execute(text("BEGIN IMMEDIATE"))
            _clock, revision, world = self._context(session, run_id=run_id, branch_id=branch_id)
            rows = load_match_rows(session, run_id=run_id, branch_id=branch_id)
            if rows:
                match = rows[0]
                if (
                    len(rows) != 1 or not isinstance(match, PlayerPackageStandaloneMatch)
                    or match.command_id != command.command_id or match.request_fingerprint != request_fp
                ):
                    raise ValueError("Standalone match already played; conflicting command")
                verify_player_package_match(world, match, replay=False)
                return {"match": match.model_dump(mode="json"), "fingerprint": match.fingerprint}
            if revision.working_draft.status != "clean":
                raise ValueError("Save or discard pending Working Draft before playing")
            if revision.saved_head_revision_id != command.expected_saved_head:
                raise ValueError("Player match Saved HEAD changed since review")
            if world.fingerprint != command.expected_initial_world_fingerprint:
                raise ValueError("Player match population changed since review")
            self._require_opening_workspace(session, run_id=run_id, branch_id=branch_id)
            source = PlayerPackageCanonicalMatchSource.from_world(
                world, (command.player_a_id, command.player_b_id)
            )
            projections = (
                source.project(command.player_a_id), source.project(command.player_b_id)
            )
            context = MatchContext(
                match_id=command.match_id,
                player_a=player_package_participant(projections[0]),
                player_b=player_package_participant(projections[1]),
                best_of=5, games_to=11, win_by=2,
            )
            week = RunWeekPosition(calendar=world.run_calendar, season_index=0, week=1)
            anchor = player_package_match_anchor(
                run_id=run_id, branch_id=branch_id, source_saved_head=revision.saved_head_revision_id,
                week=week, seed=command.seed, canonical_source=source,
                projections=projections, input_context=context,
            )
            result = MatchEngine(DeterministicRng(command.seed)).simulate(context, log_anchor_hash=anchor)
            match = PlayerPackageStandaloneMatch(
                run_id=run_id, branch_id=branch_id,
                match_id=command.match_id, command_id=command.command_id,
                request_fingerprint=request_fp,
                source_saved_head=revision.saved_head_revision_id,
                source_initial_world_fingerprint=world.fingerprint,
                week=week, seed=command.seed, canonical_source=source,
                player_projections=projections, input_context=context, result=result,
                operator_label=command.operator_label, audit_reason=command.audit_reason,
            )
            put_match(session, match)
            draft = session.scalar(select(BranchWorkingDraftModel).where(
                BranchWorkingDraftModel.run_id == run_id, BranchWorkingDraftModel.branch_id == branch_id
            ))
            if draft is None or draft.draft_version != revision.working_draft.draft_version:
                raise ValueError("Player match Working Draft changed concurrently")
            updated = session.execute(update(BranchWorkingDraftModel).where(
                BranchWorkingDraftModel.draft_id == draft.draft_id,
                BranchWorkingDraftModel.draft_version == revision.working_draft.draft_version,
            ).values(
                status=DIRTY_WORKING_DRAFT_STATUS,
                change_count=draft.change_count + 1,
                draft_version=draft.draft_version + 1,
                draft_schema_version=RUN_WORKING_DRAFT_SCHEMA_VERSION,
                changes_json=json.dumps(
                    json.loads(draft.changes_json) + [{
                        "kind": "player_package_standalone_match", "fingerprint": match.fingerprint,
                    }], sort_keys=True, separators=(",", ":"),
                ),
            )).rowcount
            if updated != 1:
                raise ValueError("Player match Working Draft CAS failed")
            return {"match": match.model_dump(mode="json"), "fingerprint": match.fingerprint}

    def replay(self, *, run_id: str, branch_id: str, match_id: str) -> dict:
        from beta_engine.infrastructure.db.calendar_standalone_match_state import load_match_rows

        with self.repository._session_factory() as session:
            session.execute(text("BEGIN"))
            _clock, _revision, world = self._context(session, run_id=run_id, branch_id=branch_id)
            matches = load_match_rows(session, run_id=run_id, branch_id=branch_id)
            match = next((match for match in matches if match.match_id == match_id), None)
            if match is None:
                raise KeyError("Player Package standalone match not found")
            if not isinstance(match, PlayerPackageStandaloneMatch):
                raise ValueError("Match belongs to another sporting authority")
            verify_player_package_match(world, match)
            return {
                "match_id": match_id, "fingerprint": match.fingerprint,
                "result": match.result.model_dump(mode="json"),
                "rally_count": len(match.result.rally_log.events), "exact_replay": True,
            }
