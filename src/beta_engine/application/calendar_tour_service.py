"""Confirmed native Tour commands; one SQLite transaction owns every write.

Uses production application-submission/first-entry writers, canonical field/draw
rules, native persisted MatchEngine execution and the existing W-aware ranking
calculator. Save remains a separate, ordinary immutable revision operation.
"""

import json
from dataclasses import dataclass
from typing import Literal

from pydantic import Field
from sqlalchemy import select, text

from beta_engine.application.calendar_followup_knockout_service import (
    CalendarFollowupEightScoredCommand,
    CalendarFollowupKnockoutService,
    CalendarFollowupScoredCommand,
)
from beta_engine.application.calendar_sporting_week_service import (
    CalendarSportingWeekCommand,
    CalendarSportingWeekService,
)
from beta_engine.application.calendar_tour_season_summary import (
    compare_completed_seasons,
    completed_season_indices,
    saved_final_closure,
)
from beta_engine.application.calendar_tour_signed_records import signed_tour_records
from beta_engine.infrastructure.db.cyclic_gc import with_paused_cyclic_gc
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.calendar_followup_points import (
    CalendarFollowupEightPointPolicy,
    CalendarFollowupPointPolicy,
)
from beta_engine.domain.players.calendar_lifecycle import calendar_lifecycle_history
from beta_engine.domain.players.calendar_lifecycle import advance_calendar_lifecycle
from beta_engine.domain.players.turn_pro import (
    PlayerTurnProDecision,
    require_professional_for_entry,
)
from beta_engine.domain.players.turn_pro_model import (
    TurnProModelPolicy,
    build_turn_pro_candidates,
    decide_turn_pro,
    default_turn_pro_model_policy,
    traits_from_world,
    turn_pro_candidates_for,
)
from beta_engine.domain.players.calendar_sporting_week import age_in_run_years
from beta_engine.domain.rankings.calendar_official import (
    calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.calendar_terminal_result import (
    CalendarTerminalRankingResult,
    result_activation_ordinal,
)
from beta_engine.domain.rankings.official import FrozenInput, OfficialRankingPolicy
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.application_submission_authority import (
    TournamentApplicationSubmissionAuthority,
    TournamentApplicationSubmissionBatchAuthority,
)
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarEditionAuthority,
    CalendarTourEdition,
    CalendarTourPolicy,
    CalendarTourReceipt,
    CalendarTourState,
    CalendarTourTransition,
    build_draw,
    calculate_tour_ranking,
    player_turn_pro_history,
    tour_turn_pro_decisions,
    turn_pro_home_opportunities,
    turn_pro_public_fields,
    edition_results,
    effective_policy,
    lifecycle_calendars,
    ranking_week,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldResolver
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)
from beta_engine.infrastructure.db.calendar_sporting_checkpoint import (
    replace_checkpoint,
)
from beta_engine.infrastructure.db.calendar_tour import (
    load_tour,
    put_tour,
    verify_tour,
    verify_tour_origins,
)
from beta_engine.infrastructure.db.player_lifecycle_state import (
    _load as load_lifecycle_row,
)
from beta_engine.infrastructure.db.player_lifecycle_state import (
    decode_prevalidated_lifecycle,
    get_lifecycle,
    put_lifecycle,
)
from beta_engine.infrastructure.db.tournament_application_submissions import (
    TournamentApplicationSubmissionStore,
    record_valid_application_submission_batch,
)


def _lifecycle_history(world, week, state, *, pre_tour=None):
    """Lifecycle weeks 1..``week``. ``pre_tour`` serves Tour initialization only."""
    from beta_engine.application.calendar_initial_world import (
        derive_calendar_bootstrap_lifecycle,
    )

    return calendar_lifecycle_history(
        derive_calendar_bootstrap_lifecycle(world),
        week,
        tuple(s for a in state.editions for s in a.submissions) if state else (),
        effective_calendars=lifecycle_calendars(state) if state else None,
        turn_pro=tour_turn_pro_decisions(state)
        if state
        else (pre_tour.decisions if pre_tour is not None else ()),
    )


def _turn_pro_week(world, state, target, checkpoint, seed):
    """Master v87: run the player-AI model at this Week Transition.

    Uses only the completed week's lifecycle and sporting checkpoint. Returns the
    target lifecycle including new decisions, plus the decisions and the policy.
    Under the historical rule it returns the unchanged lifecycle and no decisions.
    """
    history = _lifecycle_history(world, target, state)
    if not history[-1].policy.requires_turn_pro:
        return history[-1], (), None
    predecessor, plain_target = history[-2], history[-1]
    model = default_turn_pro_model_policy()
    candidates = turn_pro_candidates_for(
        model,
        predecessor,
        plain_target,
        checkpoint.players,
        seed=seed,
        target=target,
        traits_by_player=traits_from_world(world),
        home_opportunity_by_player=turn_pro_home_opportunities(
            state,
            target,
            {p.player_id: p.country_code for p in getattr(world, "players", ())},
        ),
    )
    decisions = decide_turn_pro(
        predecessor=predecessor,
        target=target,
        candidates=candidates,
        policy=model,
        seed=seed,
    )
    lifecycle = advance_calendar_lifecycle(
        predecessor,
        target,
        tuple(s for a in state.editions for s in a.submissions),
        (*tour_turn_pro_decisions(state), *decisions),
    )
    return lifecycle, decisions, model


def _scheduled_transition_blockers(authority, cp):
    """A cross-week Edition may leave its Q week only with every Q match accepted."""
    eid = authority.edition.edition_id
    binding = authority.scheduled_binding
    if authority.edition.week.ordinal > cp.week.ordinal:
        return []
    if binding.final_round.week.ordinal <= cp.week.ordinal:
        return [] if authority.result_confirmed else ["edition_not_terminal:" + eid]
    if authority.draw is None:
        return ["scheduled_edition_draw_missing:" + eid]
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
    from beta_engine.domain.tournaments.native_scheduled_knockout import (
        scheduled_edition_plan, scheduled_expected_positions,
    )

    history = getattr(cp, "history_global_slots", getattr(cp, "events", ()))
    accepted = {m.match_id for s in history if isinstance(s, GlobalSlot) for m in s.accepted}
    expected = scheduled_expected_positions(scheduled_edition_plan(authority))
    if any(
        mid not in accepted and position.week.ordinal <= cp.week.ordinal
        for mid, position in expected.items()
    ):
        return ["scheduled_round_incomplete:" + eid]
    return []


class CalendarTourCommand(FrozenInput):
    action: Literal[
        "initialize",
        "create-edition",
        "adopt-saved-draw",
        "submit",
        "approve",
        "draw",
        "play",
        "next-slot",
        "next-match",
        "resolve-group-tie",
        "withdraw-group",
        "confirm-result",
        "policy",
        "transition",
        "season-transition",
    ]
    command_id: str = Field(min_length=1, max_length=100)
    expected_saved_head: str = Field(min_length=1)
    expected_checkpoint_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_tour_fingerprint: str | None = None
    edition_id: str | None = None
    seed: int = 1
    operator_label: str = Field(min_length=1, max_length=160)
    audit_reason: str = Field(min_length=1, max_length=1000)
    data: dict = Field(default_factory=dict)


class CalendarTourCommit(FrozenInput):
    command: CalendarTourCommand
    expected_preview_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    explicit_confirmation: Literal[True]


def _fault_injection_point(name):
    """Late-write failure seam used only by rollback tests."""


@dataclass
class CalendarTourService:
    repository: object

    def _context(self, session, run_id, branch_id, *, _fingerprints=None, _save_values=None,
                 _saved_sources=None):
        from beta_engine.application.calendar_standalone_match_service import (
            CalendarStandaloneMatchService,
        )
        from beta_engine.domain.tournaments.calendar_global_slots import global_replay_projection_scope
        from beta_engine.infrastructure.db.calendar_tour import borrow_origin_projection_values, retain_origin_projection_values

        proofs = {}
        borrow_origin_projection_values(self.repository, proofs)
        clock, revision, world = CalendarStandaloneMatchService(
            self.repository
        )._context(
            session, run_id=run_id, branch_id=branch_id,
            allow_calendar_health=True, allow_calendar_sporting=True,
            allow_completed=True, _sporting_component_proofs=proofs,
        )
        # Physical Saved verification above has its own scopes. Everything below
        # owns fresh decoded/copy-isolated frozen values, never exposed until
        # return. Memoize their derived fingerprints only inside this assembly;
        # no model/projection proof survives it or authorizes a physical read.
        with global_replay_projection_scope():
            result = self._context_from_saved(
                session, run_id, branch_id, proofs, clock, revision, world,
                _save_values=_save_values, _saved_sources=_saved_sources,
            )
            if _fingerprints is not None:
                # Carry only this operation's already computed canonical hashes
                # alongside its private models, never a cross-request proof.
                for value in (result[0][4], result[0][5], result[1], result[2]):
                    if getattr(value, 'schema_version', None) in {
                        'calendar_sporting_checkpoint.v13', 'calendar_tour_authority.v5',
                    }:
                        _fingerprints[id(value)] = (value, value.fingerprint)
            retain_origin_projection_values(self.repository, proofs)
            return result

    def _context_from_saved(self, session, run_id, branch_id, proofs, clock, revision, world, *, _save_values=None,
                            _saved_sources=None):
        from beta_engine.application.calendar_knockout_health import saved_knockout_health
        from beta_engine.infrastructure.db.calendar_sporting_checkpoint import (
            load_checkpoint, verify_checkpoint,
        )
        from beta_engine.infrastructure.db.calendar_standalone_match_state import (
            decode_prevalidated_calendar_sources, load_match_rows,
        )

        # CalendarStandaloneMatchService._context has just authenticated this
        # exact Saved HEAD via the repository's signed lineage validator. The
        # latter either strictly folds all sporting/Tour sources or reuses an
        # identical-byte verified signature. Do not fold the same 14 real matches
        # and all ranking publications a second time on every Admin operation.
        from beta_engine.infrastructure.db.native_fork_source_projection import (
            decoded_global_tour_source,
        )
        payload = revision.saved_revision.payload
        global_components = payload.get('content', {})
        current_global = (
            global_components.get('calendar_player_sporting_checkpoint', {}).get('state', {}).get('schema_version') == 'calendar_sporting_checkpoint.v13'
            and global_components.get('calendar_tour_authority', {}).get('state', {}).get('schema_version') == 'calendar_tour_authority.v5'
        )
        if current_global:
            # This same physical read authenticated the complete Saved owner.
            # The internal decoder rebinds the actual component hashes/scope
            # and original match evidence on a miss. The whole-DTO adapter and
            # unchanged-checkpoint reader share one retained checkpoint under
            # complete-value keys and the existing bounded data-cache budget.
            from beta_engine.application.calendar_tour_saved_source_reuse import (
                remember_saved_sources, reusable_saved_sources,
            )

            # Execute's post-write context may reuse ONLY its own pre-write
            # decode of this identical, just re-authenticated Saved HEAD in the
            # same transaction (see calendar_tour_saved_source_reuse).
            reused = reusable_saved_sources(_saved_sources, session, revision)
            if reused is not None:
                saved_evidence, saved, signed = reused
            else:
                saved_evidence, saved, signed = decoded_global_tour_source(
                    self.repository, revision.saved_revision,
                    lambda source: decode_prevalidated_calendar_sources(
                        source.payload, run_id=run_id, branch_id=branch_id,
                        _global_value_proofs=proofs, _repository=self.repository,
                    ),
                    _retain_miss=False,
                )
                remember_saved_sources(_saved_sources, session, revision, (saved_evidence, saved, signed))
        else:
            saved_evidence, saved, signed = decoded_global_tour_source(
                self.repository, revision.saved_revision,
                lambda source: decode_prevalidated_calendar_sources(
                    source.payload, run_id=run_id, branch_id=branch_id,
                ),
            )
        rows = load_match_rows(
            session,
            run_id=run_id,
            branch_id=branch_id,
            _verified_source=saved_evidence,
        )
        evidence = rows[0] if len(rows) == 1 else None
        checkpoint = load_checkpoint(
            session, run_id=run_id, branch_id=branch_id, _verified_source=saved,
            _repository=self.repository,
        )
        if saved and (
            checkpoint is None
            or getattr(evidence, "knockout", evidence)
            != getattr(saved_evidence, "knockout", saved_evidence)
        ):
            raise ValueError(
                "Live sporting owner or original knockout differs from Saved history"
            )
        # The exact same Saved and live owner needs one full sporting fold, not
        # independent Opening + Continuation + Tour folds of identical inputs.
        # A distinct unsaved owner still receives its own complete verification.

        native = checkpoint is not None and checkpoint.schema_version in {
            "calendar_sporting_checkpoint.v11",
            "calendar_sporting_checkpoint.v12", "calendar_sporting_checkpoint.v13",
        }
        state = load_tour(session, run_id=run_id, branch_id=branch_id, _repository=self.repository)
        if native:
            from beta_engine.application.calendar_native_tour_context import (
                native_working_context,
            )

            health = native_working_context(
                session,
                revision=revision,
                checkpoint=checkpoint,
                saved=saved,
                state=state,
                signed=signed,
                evidence=evidence,
                repository=self.repository,
                _verified_payload_out=_save_values,
            )
        else:
            health = saved_knockout_health(
                session, revision=revision, run_id=run_id, branch_id=branch_id
            )
        if checkpoint != saved and not native:
            # This exact Saved predecessor was authenticated above, just as in
            # the Save coordinator. Rebuild the complete NEW live suffix and
            # compare the full successor; divergence falls back to full replay.
            verify_checkpoint(
                checkpoint,
                world,
                evidence,
                _verified_saved_prefix=saved,
            )
        if checkpoint and checkpoint.week.calendar.season_count > clock.season_count:
            raise ValueError("Native sporting owner exceeds the available Run horizon")
        context = (clock, revision, world, health, checkpoint, saved, evidence)
        if not native and (state != signed or checkpoint != saved):
            verify_tour(state, checkpoint, world)
        global_prefix = (
            signed if state is not None and signed is not None
            and state.schema_version == signed.schema_version == 'calendar_tour_authority.v5'
            else None
        )
        # The exact Saved Tour just passed the full physical source gate. An
        # unchanged live Tour has no new origins; a changed one must authenticate
        # every new command against that actual immutable predecessor.
        if global_prefix is None or state != signed:
            verify_tour_origins(session, state,
                _origin_cache=proofs.setdefault('_global_origin_inputs', {})
                    if state is not None and state.schema_version == 'calendar_tour_authority.v5' else None,
                _verified_global_prefix=global_prefix)
        # The exact Saved HEAD has been fully authenticated in _context's
        # repository lineage walk. Comparing immutable Saved lifecycle bytes
        # to independently parsed live rows is sufficient for unchanged Tour
        # state; a changed Working Draft still gets the full birth/Entry fold.
        signed_life = decode_prevalidated_lifecycle(
            revision.saved_revision.payload, run_id=run_id, branch_id=branch_id
        )
        live_life = self._live_lifecycle(session, run_id, branch_id)
        expected_life = (
            signed_life
            if state is None or (state == signed and checkpoint == saved)
            else live_life
            if native
            else _lifecycle_history(world, state.week, state)
        )
        self._verify_lifecycle_and_entry(session, run_id, branch_id, state, live_life, expected_life)
        return context, state, signed

    @staticmethod
    def _live_lifecycle(session, run_id, branch_id):
        from beta_engine.infrastructure.db.models import PlayerLifecycleWeekStateModel

        return tuple(
            load_lifecycle_row(row, run_id, branch_id, row.week_ordinal)
            for row in session.scalars(
                select(PlayerLifecycleWeekStateModel)
                .where(
                    PlayerLifecycleWeekStateModel.run_id == run_id,
                    PlayerLifecycleWeekStateModel.branch_id == branch_id,
                )
                .order_by(PlayerLifecycleWeekStateModel.week_ordinal)
            )
        )

    @staticmethod
    def _verify_lifecycle_and_entry(session, run_id, branch_id, state, live_life, expected_life):
        if live_life != expected_life or (
            state and live_life[-1].fingerprint != state.lifecycle_fingerprint
        ):
            raise ValueError(
                "Native Tour lifecycle differs from its authoritative birth/Entry history"
            )
        if state:
            stored = tuple(
                s
                for s in TournamentApplicationSubmissionStore(session).list(
                    run_id=run_id, branch_id=branch_id
                )
                if s.schema_version.endswith(".v2")
            )
            expected = tuple(s for a in state.editions for s in a.submissions)
            if {s.fingerprint for s in stored} != {s.fingerprint for s in expected}:
                raise ValueError(
                    "Tour submissions differ from production Entry authority"
                )

    @with_paused_cyclic_gc
    def records(
        self,
        *,
        run_id,
        branch_id,
        as_of_season_index=None,
        from_season_index=0,
        country_code=None,
        leaderboard_limit=20,
    ):
        """Read only the authenticated Saved Tour, not newer Working changes."""
        from beta_engine.application.native_fork_runtime_service import (
            NativeForkRuntimeService,
            is_native_fork,
        )
        if is_native_fork(self.repository, run_id, branch_id):
            return NativeForkRuntimeService(self.repository).report(run_id=run_id, branch_id=branch_id, kind="records", as_of_season_index=as_of_season_index, from_season_index=from_season_index, country_code=country_code, leaderboard_limit=leaderboard_limit)
        with self.repository._session_factory() as session:
            session.execute(text("BEGIN"))
            ctx, _working, signed = self._context(session, run_id, branch_id)
            _clock, rev, world, _health, _checkpoint, _saved, _evidence = ctx
            if signed is None or world is None:
                raise ValueError("Native Records require a Saved configured Tour")
            report = signed_tour_records(
                signed,
                world,
                as_of_season_index=as_of_season_index,
                from_season_index=from_season_index,
                country_code=country_code,
                leaderboard_limit=leaderboard_limit,
                closure=saved_final_closure(rev.saved_revision.payload, branch_id),
            )
            return {
                **report,
                "schema_version": "calendar_tour_signed_records_response.v1",
                "saved_head_revision_id": rev.saved_head_revision_id,
            }

    @with_paused_cyclic_gc
    def player_career(self, *, run_id, branch_id, player_id, as_of_ordinal=None):
        """Read only the authenticated Saved Tour; never Working changes or other Branches."""
        from beta_engine.application.calendar_tour_player_career import native_player_career
        from beta_engine.application.native_fork_runtime_service import (
            NativeForkRuntimeService,
            is_native_fork,
        )
        if is_native_fork(self.repository, run_id, branch_id):
            return NativeForkRuntimeService(self.repository).report(
                run_id=run_id, branch_id=branch_id, kind="career",
                player_id=player_id, as_of_ordinal=as_of_ordinal,
            )
        with self.repository._session_factory() as session:
            session.execute(text("BEGIN"))
            ctx, _working, signed = self._context(session, run_id, branch_id)
            _clock, rev, world, _health, _checkpoint, _saved, _evidence = ctx
            if signed is None or world is None:
                raise ValueError("Player career requires a Saved configured Tour")
            from beta_engine.application.native_career_identity import saved_career_world
            world = saved_career_world(world, signed, rev.saved_revision.payload)
            return {
                **native_player_career(signed, world, player_id, as_of_ordinal=as_of_ordinal),
                "saved_head_revision_id": rev.saved_head_revision_id,
            }

    @with_paused_cyclic_gc
    def season_summary(self, *, run_id, branch_id, season_index, compare_to=None):
        """Read only an already authenticated Saved Tour, never the Working candidate."""
        from beta_engine.application.native_fork_runtime_service import (
            NativeForkRuntimeService,
            is_native_fork,
        )
        if is_native_fork(self.repository, run_id, branch_id):
            return NativeForkRuntimeService(self.repository).report(run_id=run_id, branch_id=branch_id, kind="summary", season_index=season_index, compare_to=compare_to)
        with self.repository._session_factory() as session:
            session.execute(text("BEGIN"))
            ctx, _working, signed = self._context(session, run_id, branch_id)
            _clock, rev, world, _health, _checkpoint, _saved, _evidence = ctx
            if signed is None or world is None:
                raise ValueError("Season summary requires a Saved configured Tour")
            summary = compare_completed_seasons(
                signed,
                world,
                season_index,
                compare_to,
                closure=saved_final_closure(rev.saved_revision.payload, branch_id),
            )
            from beta_engine.application.calendar_tour_season_archive import (
                season_summary_extras,
            )

            closure = saved_final_closure(rev.saved_revision.payload, branch_id)
            return {
                "schema_version": "calendar_tour_season_comparison.v1",
                "run_id": run_id,
                "branch_id": branch_id,
                "saved_head_revision_id": rev.saved_head_revision_id,
                **summary,
                **season_summary_extras(signed, world, season_index, summary, compare_to, closure=closure),
            }

    @with_paused_cyclic_gc
    def season_archive(self, *, run_id, branch_id):
        """Every completed season of the authenticated Saved Tour, oldest first."""
        from beta_engine.application.calendar_tour_season_archive import season_archive
        from beta_engine.application.native_fork_runtime_service import (
            NativeForkRuntimeService,
            is_native_fork,
        )
        if is_native_fork(self.repository, run_id, branch_id):
            return NativeForkRuntimeService(self.repository).report(
                run_id=run_id, branch_id=branch_id, kind="archive"
            )
        with self.repository._session_factory() as session:
            session.execute(text("BEGIN"))
            ctx, _working, signed = self._context(session, run_id, branch_id)
            _clock, rev, world, _health, _checkpoint, _saved, _evidence = ctx
            if signed is None or world is None:
                raise ValueError("Season archive requires a Saved configured Tour")
            return {
                **season_archive(
                    signed, world,
                    closure=saved_final_closure(rev.saved_revision.payload, branch_id),
                ),
                "saved_head_revision_id": rev.saved_head_revision_id,
            }

    @with_paused_cyclic_gc
    def inspect(self, *, run_id, branch_id):
        from beta_engine.application.native_fork_runtime_service import (
            NativeForkRuntimeService,
            is_native_fork,
        )
        if is_native_fork(self.repository, run_id, branch_id):
            return NativeForkRuntimeService(self.repository).inspect(run_id=run_id, branch_id=branch_id)
        with self.repository._session_factory() as session:
            session.execute(text("BEGIN"))
            fingerprints = {}
            save_values = {}
            loaded = self._context(session, run_id, branch_id, _fingerprints=fingerprints, _save_values=save_values)
            return self._project_inspection(session, run_id, branch_id, loaded, fingerprints, save_values)

    def _project_inspection(self, session, run_id, branch_id, loaded, fingerprints, save_values=None):
        from beta_engine.domain.tournaments.calendar_global_slots import (
            _prime_private_fingerprint,
            global_replay_projection_scope,
        )

        # Project only after this snapshot's complete physical context gate.
        # Mutation callers use the independent POST-WRITE context, never their
        # pre-command models or the calculated successor as read authority.
        with global_replay_projection_scope():
            for value, fingerprint in fingerprints.values():
                _prime_private_fingerprint(value, fingerprint)
            result = self._inspection_from_context(
                session, run_id, branch_id, *loaded, fingerprints,
            )
            if save_values and "payload" in save_values:
                from beta_engine.application.calendar_tour_save_projection import (
                    saved_inspection_value_fingerprint,
                )

                result["save_projection_fingerprint"] = saved_inspection_value_fingerprint(
                    session, save_values["payload"], expected_head=result["saved_head_revision_id"],
                )
            return result

    def _execution_inspection(self, session, run_id, branch_id, result, loaded, fingerprints, save_values=None):
        return {
            "schema_version": "calendar_tour_execution_inspection.v1",
            "result": result,
            "inspection": self._project_inspection(
                session, run_id, branch_id, loaded, fingerprints, save_values,
            ),
        }

    def _inspection_from_context(self, session, run_id, branch_id, ctx, state, signed, fingerprints):
        _clock, rev, world, _health, cp, saved, _ = ctx
        checkpoint_fingerprint = (fingerprints[id(cp)][1] if id(cp) in fingerprints
            else cp.fingerprint if cp else None)
        # _context verified the full live lifecycle against its Saved
        # owner (or rebuilt an unsaved one). Read the authenticated current
        # row instead of replaying every historical birth/Entry week again.
        lifecycle = (
            get_lifecycle(
                session, run_id=run_id, branch_id=branch_id, week=state.week
            )
            if state
            else None
        )
        identities = (
            {p.player_id: p for p in lifecycle.players} if lifecycle else {}
        )
        sporting = {p.player_id: p for p in cp.players} if cp else {}
        names = {p.player_id: p.name for p in world.players}
        if identities.keys() - names.keys():
            from beta_engine.infrastructure.db.run_prospect_source_state import (
                load_saved_run_prospect_source,
            )

            source = load_saved_run_prospect_source(
                rev.saved_revision.payload, run_id=run_id
            )
            names.update(
                {
                    r["prospect_id"]: r.get("display_name") or r["prospect_id"]
                    for r in source.records
                    if r["prospect_id"] in identities
                }
            )
        population = tuple(identities) if identities else tuple(names)
        evidence = {}
        contributions = {}
        if state and cp:
            for a in state.editions:
                event = next(
                    (
                        t
                        for t in cp.tournaments
                        if t.tournament_id == a.edition.edition_id
                    ),
                    None,
                )
                if event is None or not a.tournament_fingerprint:
                    continue
                from beta_engine.domain.players.calendar_native_competition import (
                    native_match_slot,
                )

                evidence[a.edition.edition_id] = {
                    "results": [
                        {**r.model_dump(mode="json"), "stage": award.reached_stage}
                        for r, award in zip(
                            edition_results(a, event),
                            event.ranking_awards
                            if event.schema_version in {"native_canonical_tournament_result.v2", "native_scheduled_knockout_result.v1"}
                            else event.prepared_awards,
                            strict=True,
                        )
                    ],
                    "matches": [
                        {
                            "match_id": m.match_id,
                            "slot": next((slot.number for slot in getattr(cp, "history_global_slots", getattr(cp, "events", ())) if hasattr(slot, "accepted") and any(x.match_id == m.match_id for x in slot.accepted)), None) if a.edition.schema_version in {"calendar_tournament_edition.v3", "calendar_tournament_edition.v4"} else native_match_slot(a, i)
                            if event.schema_version
                            in {"calendar_followup_knockout.v6", "calendar_followup_knockout.v7", "calendar_followup_knockout.v8", "native_scheduled_knockout_result.v1"}
                            else a.edition.start_slot + 3 + i,
                            "player_a_id": m.result.player_a_id,
                            "player_b_id": m.result.player_b_id,
                            "winner_player_id": m.result.winner_player_id,
                            "rally_count": len(m.result.rally_log.events),
                        }
                        for i, m in enumerate(event.matches)
                    ],
                }
                if a.result_confirmed:
                    counted = {
                        r.source_fingerprint
                        for row in state.rankings[-1].rows
                        for r in row.counted_results
                    }
                    for r in edition_results(a, event):
                        age = state.week.ordinal - result_activation_ordinal(r, state.week.calendar)
                        status = (
                            "closing_only"
                            if isinstance(r, CalendarTerminalRankingResult) and age < 0
                            else "awaiting_activation"
                            if age < 0
                            else "expired"
                            if age >= r.validity_weeks
                            else "counted"
                            if r.source_fingerprint in counted
                            else "excluded_best_n"
                        )
                        contributions.setdefault(r.player_id, []).append(
                            {**r.model_dump(mode="json"), "status": status}
                        )
        from beta_engine.application.calendar_global_slot_service import (
            slot_inspection,
        )
        from beta_engine.application.calendar_native_groups import inspect_groups
        return {
            "groups": inspect_groups(state, cp),
            "schema_version": "calendar_tour_inspection.v1",
            "run_id": run_id,
            "branch_id": branch_id,
            "saved_head_revision_id": rev.saved_head_revision_id,
            "draft_version": rev.working_draft.draft_version,
            "run_calendar": _clock.to_metadata(),
            "saved_completed_seasons": (
                completed_season_indices(signed, saved_final_closure(rev.saved_revision.payload, branch_id)) if signed else ()
            ),
            "checkpoint_fingerprint": checkpoint_fingerprint,
            "tour_fingerprint": state.fingerprint if state else None,
            "saved": bool(state and signed == state and cp == saved),
            "sporting_saved": bool(cp and cp == saved),
            "post_birth_competition_supported": bool(
                cp
                and cp.schema_version
                in {
                    "calendar_sporting_checkpoint.v11",
                    "calendar_sporting_checkpoint.v12", "calendar_sporting_checkpoint.v13",
                }
            ),
            "can_initialize": state is None
            and cp is not None
            and cp == saved
            and cp.week.week >= 2,
            "players": [
                {
                    "player_id": pid,
                    "name": names[pid],
                    "age": identities[pid].age
                    if pid in identities
                    else next(
                        p.age_years_at_season_start
                        for p in world.players
                        if p.player_id == pid
                    ),
                    "status": identities[pid].status
                    if pid in identities
                    else "active",
                    "form": sporting[pid].current_form if pid in sporting else None,
                    "sharpness": sporting[pid].match_sharpness
                    if pid in sporting
                    else None,
                    "fatigue": sporting[pid].long_term_fatigue
                    if pid in sporting
                    else None,
                }
                for pid in population
            ],
            "state": state.model_dump(mode="json") if state else None,
            "edition_evidence": evidence,
            "next_slot": slot_inspection(state, cp) if state and cp and any(a.edition.schema_version in {"calendar_tournament_edition.v2", "calendar_tournament_edition.v3", "calendar_tournament_edition.v4", "calendar_tournament_edition.v5"} for a in state.editions) else None,
            "contributions": contributions,
            "transition_blockers": self._transition_blockers(
                state, ctx, session, _checkpoint_fingerprint=checkpoint_fingerprint
            )
            if state
            else ["tour_authority_missing"],
            "season_transition_blockers": self._transition_blockers(
                state,
                ctx,
                session,
                _checkpoint_fingerprint=checkpoint_fingerprint,
                season=True,
            )
            if state
            else ["tour_authority_missing"],
        }

    @with_paused_cyclic_gc
    def player(self, *, run_id, branch_id, player_id):
        from beta_engine.application.native_fork_runtime_service import (
            NativeForkRuntimeService,
            is_native_fork,
        )
        if is_native_fork(self.repository, run_id, branch_id):
            return NativeForkRuntimeService(self.repository).player(run_id=run_id, branch_id=branch_id, player_id=player_id)
        with self.repository._session_factory() as session:
            session.execute(text("BEGIN"))
            ctx, state, _signed = self._context(session, run_id, branch_id)
            record = (
                next((p for p in ctx[4].players if p.player_id == player_id), None)
                if ctx[4]
                else None
            )
            if record is None:
                raise KeyError(
                    "Player does not belong to this Run/Branch sporting owner"
                )
            life = (
                get_lifecycle(
                    session, run_id=run_id, branch_id=branch_id, week=state.week
                )
                if state
                else None
            )
            identity = (
                next((p for p in life.players if p.player_id == player_id), None)
                if life
                else None
            )
            history = (
                player_turn_pro_history(identity, life.policy, tour_turn_pro_decisions(state))
                if life
                else None
            )
            return {
                "run_id": run_id,
                "branch_id": branch_id,
                "saved_head_revision_id": ctx[1].saved_head_revision_id,
                "checkpoint_fingerprint": ctx[4].fingerprint,
                "record": record.model_dump(mode="json"),
                "lifecycle": identity.model_dump(mode="json") if identity else None,
                **({"turn_pro": history} if history is not None else {}),
            }

    def _prepare(self, session, run_id, branch_id, command, *, loaded=None):
        from beta_engine.domain.tournaments.calendar_global_slots import global_replay_projection_scope, _prime_private_fingerprint

        fingerprints = {}
        ctx, state, signed = (
            loaded if loaded is not None else self._context(session, run_id, branch_id, _fingerprints=fingerprints)
        )
        with global_replay_projection_scope():
            for value, fingerprint in fingerprints.values():
                _prime_private_fingerprint(value, fingerprint)
            return self._prepare_from_context(session, run_id, branch_id, command, ctx, state, signed)

    def _prepare_from_context(self, session, run_id, branch_id, command, ctx, state, signed):
        _clock, rev, _world, _health, cp, saved, evidence = ctx
        from beta_engine.application.native_full_simulation_closure import (
            saved_native_closure,
        )
        if saved_native_closure(rev.saved_revision.payload, branch_id=branch_id, calendar=_clock):
            raise ValueError("This native Branch has a Saved final closure; explicitly extend the Run before new Tour work")
        if (
            cp is None
            or (cp != saved and command.action not in {"next-slot", "next-match"})
            or rev.saved_head_revision_id != command.expected_saved_head
            or cp.fingerprint != command.expected_checkpoint_fingerprint
            or (state.fingerprint if state else None)
            != command.expected_tour_fingerprint
        ):
            raise ValueError(
                "Source HEAD or sporting/Tour input changed; Save and review again"
            )
        # Non-sporting configuration can be reviewed and staged together in
        # one Working Draft. Playing a real match, confirming its result and
        # advancing the public week must still start from an immutable Save.
        if state != signed and command.action in (
            "play",
            "withdraw-group",
            "confirm-result",
            "transition",
            "season-transition",
        ):
            raise ValueError(
                "Manual Save of the configured Tour authority is required first"
            )
        if command.action != "initialize" and state is None:
            raise ValueError("Initialize the native Tour authority first")
        if command.action == "initialize" and (state is not None or cp.week.week < 2):
            raise ValueError(
                "Native Tour requires one Saved population and Week 2+ sporting checkpoint"
            )

        if cp.schema_version in {
            "calendar_sporting_checkpoint.v11",
            "calendar_sporting_checkpoint.v12", "calendar_sporting_checkpoint.v13",
        } and (
            command.action in {"initialize", "policy"}
            or (
                command.action in {"transition", "season-transition"}
                and (command.data or command.edition_id)
            )
        ):
            raise ValueError(
                "Native competition keeps policy edits and extra transition inputs unsupported"
            )
        # All native writes share the identity namespace, including nested matches.
        reserved = {
            e.command_id for e in (*cp.week_events, *cp.continuations, *cp.closures)
        }
        reserved.update(e.command_id for e in cp.played_continuations)
        root = getattr(evidence, "knockout", evidence)
        reserved.add(root.command_id)
        if command.command_id in reserved:
            raise ValueError("Command ID collides with existing sporting history")
        if state and command.action in {"transition", "season-transition"}:
            season = command.action == "season-transition"
            blockers = self._transition_blockers(
                state,
                ctx,
                session,
                season=season,
            )
            if blockers:
                raise ValueError(
                    ("Season Transition" if season else "Week Transition")
                    + " blocked: "
                    + ", ".join(blockers)
                )
        authority = None
        if command.edition_id:
            authority = (
                next(
                    (
                        a
                        for a in state.editions
                        if a.edition.edition_id == command.edition_id
                    ),
                    None,
                )
                if state
                else None
            )
            if authority is None:
                raise ValueError("Edition does not belong to the selected Run/Branch")
            offsets = {
                "submit": 0,
                "approve": 1,
                "draw": 2,
                "play": 3,
                "confirm-result": authority.edition.main_entrant_count + 2,
            }
            if authority.edition.schema_version.endswith(".v1") and command.action in offsets and any(
                a.edition.week.ordinal == cp.week.ordinal
                and a.edition.start_slot < authority.edition.start_slot
                and not a.result_confirmed
                for a in state.editions
            ):
                raise ValueError("Complete the nearest earlier mandatory Edition first")
            if (
                authority.edition.schema_version.endswith(".v1")
                and command.action in offsets
                and authority.edition.start_slot + offsets[command.action]
                < state.slot_cursor
            ):
                raise ValueError(
                    "Operation precedes the current global Simulation Slot"
                )
        if authority is not None and authority.canonical_binding is not None and command.action != "confirm-result":
            raise ValueError("Adopted Saved Draw is immutable; use Next Match / Next Slot or independent result confirmation")
        if state and command.action == "play":
            if authority and authority.edition.schema_version in {"calendar_tournament_edition.v2", "calendar_tournament_edition.v3", "calendar_tournament_edition.v4", "calendar_tournament_edition.v5"}:
                raise ValueError("Use Next Slot / Next Match for a shared-slot Edition")
            if authority.draw is None or authority.tournament_fingerprint:
                raise ValueError(
                    "Play requires a pre-existing Saved draw and unplayed Edition"
                )
            if ctx[3] is None:
                raise ValueError("Configured Tour play requires Saved Health authority")
            from beta_engine.domain.matches.health import project_player_health

            entrants = (
                {s.player_id for s in authority.draw.main.slots}
                if authority.draw
                else set()
            )
            if any(
                project_player_health(p).numeric_calibration_required
                for p in ctx[3].players
                if p.player_id in entrants
            ):
                raise ValueError(
                    "Official play is blocked by unresolved numeric Health effects for a participant"
                )
            from beta_engine.domain.players.calendar_followup_knockout import (
                ROUNDS,
                ROUNDS_EIGHT,
            )

            suffixes = (
                ROUNDS_EIGHT if authority.edition.main_entrant_count == 8 else ROUNDS
            )
            if {f"{command.command_id}:{s}" for s in suffixes} & {
                r.command_id for r in state.receipts
            }:
                raise ValueError(
                    "Nested match command collides with Tour command history"
                )
        preview = {
            "schema_version": "calendar_tour_command_preview.v1",
            "run_id": run_id,
            "branch_id": branch_id,
            "command": command.model_dump(mode="json"),
            "week": cp.week.model_dump(mode="json"),
            "edition": authority.model_dump(mode="json") if authority else None,
        }
        successor = None
        if command.action in {"next-slot", "next-match"}:
            from beta_engine.application.calendar_global_slot_service import (
                prepare_global_slot,
            )
            _slot, preview["impact"] = prepare_global_slot(session, ctx, state, command, signed=signed)
        elif command.action in {"transition", "season-transition"}:
            candidate, successor = self._transition_candidate(
                session, ctx, state, command
            )
            preview["impact"] = candidate
        else:
            if command.action == "play":
                preview["impact"] = {
                    "action": "play",
                    "manual_save_required": True,
                    "edition_authority_fingerprint": authority.execution_fingerprint,
                    "entrant_ids": [s.player_id for s in authority.draw.main.slots],
                    "point_table": authority.edition.point_table,
                }
            else:
                planned, impact = self._apply(
                    session, ctx, state, authority, command, persist=False
                )
                type(planned).model_validate_json(planned.model_dump_json())
                preview["impact"] = impact
        preview["preview_fingerprint"] = canonical_hash(preview)
        return preview, ctx, state, authority, successor

    @with_paused_cyclic_gc
    def preview(self, *, run_id, branch_id, command):
        from beta_engine.application.native_fork_runtime_service import (
            NativeForkRuntimeService,
            is_native_fork,
        )
        if is_native_fork(self.repository, run_id, branch_id):
            return NativeForkRuntimeService(self.repository).preview(run_id=run_id, branch_id=branch_id, command=command)
        with self.repository._session_factory() as session:
            session.execute(text("BEGIN"))
            return self._prepare(session, run_id, branch_id, command)[0]

    @with_paused_cyclic_gc
    def execute(self, *, run_id, branch_id, request, include_inspection=False):
        from beta_engine.application.native_fork_runtime_service import (
            NativeForkRuntimeService,
            is_native_fork,
        )
        if is_native_fork(self.repository, run_id, branch_id):
            service = NativeForkRuntimeService(self.repository)
            result = service.execute(run_id=run_id, branch_id=branch_id, request=request)
            # Forks retain their existing independent read and transaction path.
            if include_inspection:
                return {"schema_version": "calendar_tour_execution_inspection.v1",
                    "result": result,
                    "inspection": service.inspect(run_id=run_id, branch_id=branch_id)}
            return result
        command = request.command
        with self.repository._session_factory.begin() as session:
            session.execute(text("BEGIN IMMEDIATE"))
            # Authenticate the live/signed owners even on exact retries.
            fingerprints = {}
            save_values = {} if include_inspection else None
            # One ordinary native next-slot may later verify only its appended
            # increment against exactly this authenticated pre-write snapshot.
            appended_slot = command.action == "next-slot"
            pre_values = save_values if save_values is not None or not appended_slot else {}
            # One carrier per Execute transaction: the pre-write decode of the
            # authenticated Saved HEAD, offered only to this post-write check.
            saved_sources = {}
            loaded = self._context(session, run_id, branch_id, _fingerprints=fingerprints, _save_values=pre_values,
                                   _saved_sources=saved_sources)
            _, current, _ = loaded
            if current:
                for receipt in current.receipts:
                    if receipt.command_id == command.command_id:
                        if receipt.request != request.model_dump(mode="json"):
                            raise ValueError(
                                "Command ID already has a different payload or confirmation"
                            )
                        if include_inspection:
                            return self._execution_inspection(
                                session, run_id, branch_id, receipt.result, loaded, fingerprints, save_values,
                            )
                        return receipt.result
            from beta_engine.domain.tournaments.calendar_global_slots import global_replay_projection_scope, _prime_private_fingerprint

            increment = None
            if appended_slot:
                from beta_engine.application.calendar_tour_appended_slot_verification import (
                    begin_appended_slot,
                )

                increment = begin_appended_slot(session, loaded, fingerprints, pre_values)
            # The authenticated private inputs remain frozen through this
            # calculation. End the projection scope BEFORE independently reading
            # and verifying the actual coupled rows written below.
            with global_replay_projection_scope():
                for value, fingerprint in fingerprints.values():
                    _prime_private_fingerprint(value, fingerprint)
                prepared = self._prepare(
                    session, run_id, branch_id, command, loaded=loaded
                )
                result, successor = self._install_prepared(session, request, prepared)
            post_fingerprints = {} if include_inspection else None
            if save_values is not None:
                save_values.clear()
            post_context = self._verify_installed(
                session, run_id, branch_id, successor,
                _fingerprints=post_fingerprints, _save_values=save_values,
                _increment=increment, _saved_sources=saved_sources,
            )
            if include_inspection:
                if post_context is None:
                    post_context = self._context(session, run_id, branch_id, _fingerprints=post_fingerprints, _save_values=save_values,
                                                 _saved_sources=saved_sources)
                # Returning exits the transaction context first: a failed
                # projection/commit cannot deliver a successful inspection.
                # The receipt stored above remains the original small result.
                return self._execution_inspection(
                    session, run_id, branch_id, result, post_context, post_fingerprints, save_values,
                )
            return result

    def _install_prepared(self, session, request, prepared):
        """Write one reviewed, deterministically prepared command in ``session``.

        ``prepared`` is the exact ``_prepare`` output for this command. The
        caller owns the BEGIN IMMEDIATE transaction and the private projection
        scope, and must call ``_verify_installed`` before it commits. Native
        Full Simulation uses it only for a step prepared in the same unchanged
        SQLite snapshot; every other caller prepares inside this transaction.
        """
        command = request.command
        preview, ctx, state, authority, transition_successor = prepared
        if preview["preview_fingerprint"] != request.expected_preview_fingerprint:
            raise ValueError(
                "Confirmation is stale; review the current inputs again"
            )
        successor, result = self._apply(
            session, ctx, state, authority, command,
            transition_candidate=(preview["impact"], transition_successor),
        )
        successor = successor.model_copy(
            update={
                "receipts": successor.receipts
                + (
                    CalendarTourReceipt(
                        command_id=command.command_id,
                        request=request.model_dump(mode="json"),
                        result=result,
                    ),
                )
            }
        )
        put_tour(session, successor)
        _fault_injection_point("after_tour_write")
        return result, successor

    def _verify_installed(self, session, run_id, branch_id, successor, *, _fingerprints=None, _save_values=None,
                          _increment=None, _saved_sources=None):
        """Independently re-read and authenticate the coupled rows just written.

        Returns the post-write context, or None for legacy Tour schemas that
        never had this pre-commit replay. Rejects before the caller commits.
        ``_increment`` is Execute's own authenticated pre-write snapshot of an
        ordinary native next-slot; an unproven increment uses the full path.
        ``_saved_sources`` is Execute's own carrier of its pre-write Saved HEAD
        decode; it is reused only for the identical re-authenticated HEAD.
        """
        if successor.schema_version not in {
            "calendar_tour_authority.v3",
            "calendar_tour_authority.v4", "calendar_tour_authority.v5",
        }:
            return None
        if _increment is not None:
            from beta_engine.application.calendar_tour_appended_slot_verification import (
                verify_appended_slot,
            )

            post_context = verify_appended_slot(
                self, session, run_id, branch_id, successor, _increment,
                _fingerprints=_fingerprints, _save_values=_save_values,
            )
            if post_context is not None:
                _fault_injection_point("after_native_replay")
                return post_context
        # Reject any coupled-write discrepancy before this transaction
        # commits, not on the next inspection or eventual manual Save.
        post_context = self._context(session, run_id, branch_id, _fingerprints=_fingerprints, _save_values=_save_values,
                                     _saved_sources=_saved_sources)
        _fault_injection_point("after_native_replay")
        return post_context

    def _play_native(
        self, session, ctx, state, authority, command, *, persist, native_inputs=None
    ):
        from beta_engine.application.calendar_followup_knockout_service import (
            CalendarFollowupKnockoutService,
        )
        from beta_engine.domain.players.calendar_native_competition import (
            play_native_tournament,
        )
        from beta_engine.infrastructure.db.run_prospect_source_state import (
            load_saved_run_prospect_source,
        )

        clock, revision, world, health, cp, _, _ = ctx
        event, successor = (
            native_inputs[2]
            if native_inputs is not None and len(native_inputs) > 2
            else play_native_tournament(
                checkpoint=cp,
                world=world,
                lifecycle=native_inputs[0]
                if native_inputs is not None
                else get_lifecycle(
                    session,
                    run_id=state.run_id,
                    branch_id=state.branch_id,
                    week=cp.week,
                ),
                health=health,
                source=(
                    native_inputs[1].for_week(cp.week.ordinal)
                    if native_inputs is not None
                    else load_saved_run_prospect_source(
                        revision.saved_revision.payload, run_id=state.run_id
                    ).for_week(cp.week.ordinal)
                ),
                clock=clock,
                authority=authority,
                command=command,
                knockout=getattr(ctx[6], "knockout", ctx[6]),
            )
        )
        if persist:
            replace_checkpoint(session, previous=cp, successor=successor, _verified_previous=cp, _repository=self.repository)
            _fault_injection_point("after_native_matches_write")
        receipt = CalendarFollowupKnockoutService._receipt(event, successor)
        receipt["participant_identities"] = {
            p.player_id: {"name": p.name, "country_code": p.nationality}
            for m in event.matches
            for p in m.canonical_projections
        }
        return receipt

    @staticmethod
    def _transition_blockers(
        state, ctx, session=None, *, _checkpoint_fingerprint=None, season=False
    ):
        clock, _rev, _world, health, cp, _saved, _evidence = ctx
        blockers = []
        if season:
            if cp.week.week != clock.weeks_per_year:
                blockers.append("season_transition_requires_last_week")
            if cp.week.season_index + 1 >= clock.season_count:
                blockers.append("season_transition_horizon_exhausted")
        elif cp.week.week >= clock.weeks_per_year:
            blockers.append("season_transition_required")
        if health is None:
            blockers.append("saved_health_baseline_missing")
        elif any(
            any(r.lifecycle != "Recovered" for r in p.records)
            or p.permanent_consequences
            for p in health.players
        ):
            blockers.append("health_healing_or_permanent_effect_authority_unsupported")
        for authority in state.editions:
            if authority.scheduled_binding is not None:
                blockers.extend(_scheduled_transition_blockers(authority, cp))
                continue
            if (
                authority.edition.week.ordinal <= cp.week.ordinal
                and not authority.result_confirmed
            ):
                blockers.append("edition_not_terminal:" + authority.edition.edition_id)
        checkpoint_fingerprint = (
            cp.fingerprint
            if _checkpoint_fingerprint is None
            else _checkpoint_fingerprint
        )
        if state.checkpoint_fingerprint != checkpoint_fingerprint:
            blockers.append("sporting_owner_drift")
        if session is not None:
            from beta_engine.infrastructure.db.models import (
                RunProspectModel,
                StagedCalendarRankingResultVersionModel,
                StagedCalendarRankingZeroVersionModel,
            )

            if (
                session.scalar(
                    select(RunProspectModel.prospect_id)
                    .where(RunProspectModel.run_id == state.run_id)
                    .limit(1)
                )
                is not None
            ):
                from beta_engine.domain.players.calendar_prospect_birth import (
                    build_calendar_prospect_birth_event,
                )
                from beta_engine.infrastructure.db.run_prospect_source_state import (
                    validate_live_run_prospect_source_against_saved,
                )

                try:
                    source = validate_live_run_prospect_source_against_saved(
                        session, _rev.saved_revision.payload, run_id=state.run_id
                    )
                    if cp.week.ordinal + 1 < clock.season_count * clock.weeks_per_year:
                        position = clock.position_at_ordinal(cp.week.ordinal + 1)
                        target = RunWeekPosition(
                            calendar=clock,
                            season_index=position.season_index,
                            week=position.season_week,
                        )
                        life = get_lifecycle(
                            session,
                            run_id=state.run_id,
                            branch_id=state.branch_id,
                            week=cp.week,
                        )
                        build_calendar_prospect_birth_event(
                            predecessor=life,
                            target=target,
                            source=source.for_week(target.ordinal),
                            world_package_id=_world.world_package_id,
                        )
                except ValueError:
                    blockers.append(
                        "intake_source_requires_native_calendar_materialization"
                    )
            if (
                session.scalar(
                    select(StagedCalendarRankingZeroVersionModel.run_id)
                    .where(
                        StagedCalendarRankingZeroVersionModel.run_id == state.run_id,
                        StagedCalendarRankingZeroVersionModel.branch_id
                        == state.branch_id,
                        StagedCalendarRankingZeroVersionModel.effective_ordinal
                        <= cp.week.ordinal + 1,
                    )
                    .limit(1)
                )
                is not None
            ):
                blockers.append(
                    "disciplinary_source_requires_native_activation_authority"
                )
            if (
                session.scalar(
                    select(StagedCalendarRankingResultVersionModel.run_id)
                    .where(
                        StagedCalendarRankingResultVersionModel.run_id == state.run_id,
                        StagedCalendarRankingResultVersionModel.branch_id
                        == state.branch_id,
                        StagedCalendarRankingResultVersionModel.effective_ordinal
                        <= cp.week.ordinal + 1,
                    )
                    .limit(1)
                )
                is not None
            ):
                blockers.append("ranking_source_requires_edition_binding_or_correction")
        return blockers

    def _transition_candidate(self, session, ctx, state, command):
        clock, rev, world, health, cp, saved, evidence = ctx
        from beta_engine.domain.tournaments.calendar_native_tour_week import (
            prepare_native_tour_week,
        )
        from beta_engine.infrastructure.db.player_health_state import load_saved_health
        from beta_engine.infrastructure.db.player_lifecycle_state import (
            load_saved_lifecycle,
        )
        from beta_engine.infrastructure.db.run_prospect_source_state import (
            validate_live_run_prospect_source_against_saved,
        )

        source = validate_live_run_prospect_source_against_saved(
            session, rev.saved_revision.payload, run_id=state.run_id
        )
        if source is None and cp.schema_version == "calendar_sporting_checkpoint.v13":
            from beta_engine.infrastructure.db.run_prospect_source_state import (
                RunProspectSourceSnapshot,
            )
            source = RunProspectSourceSnapshot("run_prospect_source.v1", state.run_id, (), canonical_hash([]))
        if source is not None:
            from beta_engine.infrastructure.db.initial_world_state import (
                saved_initial_world_parse_scope,
            )

            # Both loaders (and Health's own lifecycle load) authenticate the
            # same Saved InitialWorld text: parse it once for this preparation.
            with saved_initial_world_parse_scope():
                lifecycle = load_saved_lifecycle(
                    rev.saved_revision.payload,
                    run_id=state.run_id,
                    branch_id=state.branch_id,
                )
                saved_health = load_saved_health(
                    rev.saved_revision.payload,
                    run_id=state.run_id,
                    branch_id=state.branch_id,
                )
            native = prepare_native_tour_week(
                state=state,
                checkpoint=cp,
                world=world,
                source=source,
                lifecycle=lifecycle,
                health=saved_health,
                clock=clock,
                knockout=getattr(evidence, "knockout", evidence),
                command=command.model_dump(mode="json"),
            )
            if native is not None:
                if command.data or command.edition_id is not None:
                    raise ValueError(
                        "Native birth transition cannot contain Edition or extra command data"
                    )
                return native
        policy = effective_policy(state, cp.week)
        sporting_cmd = CalendarSportingWeekCommand(
            command_id=command.command_id,
            expected_saved_head=command.expected_saved_head,
            expected_checkpoint_fingerprint=cp.fingerprint,
            seed=command.seed,
            operator_label=command.operator_label,
            audit_reason=command.audit_reason,
        )
        prepared, successor = CalendarSportingWeekService(self.repository)._preview(
            clock,
            rev,
            world,
            cp,
            saved,
            evidence,
            sporting_cmd,
            policy=policy.development,
            official=True,
            season=command.action == "season-transition",
        )
        target = successor.week
        lifecycle, turn_pro_decisions, turn_pro_model = _turn_pro_week(
            world, state, target, cp, command.seed
        )
        ages = tuple((p.player_id, p.age) for p in lifecycle.players)
        retired = tuple(p.player_id for p in lifecycle.players if p.status == "retired")
        ranking = calculate_tour_ranking(
            state, cp, target=target, retired=retired, lifecycle=lifecycle
        )
        return {
            "completed_week": prepared["advance"]["completed_week"],
            "target_week": target.model_dump(mode="json"),
            "development_policy": policy.development.model_dump(mode="json"),
            "target_ranking_policy": effective_policy(state, target).ranking.model_dump(
                mode="json"
            ),
            "sporting": prepared,
            "ranking": ranking.model_dump(mode="json"),
            "ranking_fingerprint": ranking.fingerprint,
            "ages": ages,
            "retired_player_ids": retired,
            "health_fingerprint": health.fingerprint,
            "lifecycle": lifecycle.model_dump(mode="json"),
            "lifecycle_fingerprint": lifecycle.fingerprint,
            **(
                {
                    "turn_pro_decisions": [
                        d.model_dump(mode="json") for d in turn_pro_decisions
                    ],
                    "turn_pro_model": turn_pro_model.model_dump(mode="json"),
                }
                if turn_pro_model is not None
                else {}
            ),
        }, successor

    def _scheduled_binding(self, session, state, command, edition):
        """Server-side derivation from the exact Saved profile; never client data."""
        from beta_engine.domain.tournaments.calendar_tour import build_scheduled_edition
        from beta_engine.domain.tournaments.native_scheduled_knockout import (
            NativeScheduledKnockoutBinding,
        )

        raw = command.data.get("scheduled_binding")
        if not isinstance(raw, dict):
            raise ValueError("Scheduled v5 Edition requires its reviewed Saved profile binding")
        binding = NativeScheduledKnockoutBinding.model_validate_json(json.dumps(raw))
        if binding.source_saved_revision_id != command.expected_saved_head:
            raise ValueError("Scheduled profile binding differs from the reviewed Saved head")
        if session is not None:
            from beta_engine.application.atp_knockout_schedule_preview import (
                ATPKnockoutSchedulePreviewRequest,
                validate_saved_atp_knockout_schedule,
            )
            from beta_engine.application.atp_saved_tour_source import read_saved_atp_source

            calendar, revision, package_state = read_saved_atp_source(
                session, run_id=state.run_id, branch_id=state.branch_id
            )
            if (
                revision.revision_id,
                revision.branch_id,
                revision.content_hash,
            ) != (
                binding.source_saved_revision_id,
                state.branch_id,
                binding.source_saved_content_hash,
            ):
                raise ValueError(
                    "Scheduled ATP source is not this Branch's current Saved head"
                )
            profile, fingerprint, _source, _geometry = validate_saved_atp_knockout_schedule(
                calendar=calendar,
                state=package_state,
                occurrence_id=edition.edition_id,
                request=ATPKnockoutSchedulePreviewRequest(
                    expected_saved_head=revision.revision_id,
                    expected_profile_fingerprint=binding.source_profile_fingerprint,
                    schedule=binding.schedule,
                ),
            )
            if profile != binding.profile or fingerprint != binding.source_profile_fingerprint:
                raise ValueError("Scheduled Edition differs from its copied Saved profile")
        if edition != build_scheduled_edition(binding):
            raise ValueError("Scheduled Edition differs from its copied Saved profile/schedule")
        return binding

    def _scheduled_wild_cards(self, session, ctx, state, authority, command, native_inputs):
        """Admin-named Wild Cards resolved by the existing WC rules."""
        from beta_engine.domain.tournaments.wild_card_authority import (
            TournamentWildCardAuthorityBuilder,
        )

        _clock, _rev, world, _health, cp, _saved, _evidence = ctx
        count = authority.scheduled_binding.profile.wild_cards
        if set(command.data) - {"wild_card_player_ids"}:
            raise ValueError("Scheduled Draw accepts only Admin Wild Card nominations")
        ids = command.data.get("wild_card_player_ids", [])
        if (
            not isinstance(ids, list)
            or len(ids) != count
            or any(type(p) is not str for p in ids)
            or len(set(ids)) != len(ids)
        ):
            raise ValueError(f"Scheduled Draw requires exactly {count} distinct Wild Card players")
        if not count:
            return authority
        lifecycle = (
            native_inputs[0]
            if native_inputs is not None
            else get_lifecycle(session, run_id=state.run_id, branch_id=state.branch_id, week=cp.week)
        )
        owned = {p.player_id: p for p in lifecycle.players}
        direct = set(authority.field.direct_main_player_ids)
        applicants = {s.player_id for s in authority.submissions}
        for pid in ids:
            if pid not in owned or owned[pid].status == "retired" or pid in direct:
                raise ValueError("Wild Card player is foreign, retired or already in Direct Main")
            if lifecycle.policy.requires_turn_pro:
                require_professional_for_entry(lifecycle, pid, cp.week)
            elif pid not in applicants:
                # Historical rule: only an application creates Tour entry and
                # ranking membership; a WC cannot silently create it.
                raise ValueError("Historical-rule Wild Card requires a valid application")
        wc = TournamentWildCardAuthorityBuilder.build(
            field=authority.field,
            field_sequence=1,
            command_id=command.command_id,
            original_wild_card_player_ids=tuple(ids),
        )
        if len(wc.active_wild_card_player_ids) != count:
            raise ValueError("Every reserved Wild Card slot must be filled")
        return authority.model_copy(update={"wild_card_authority": wc})

    def _apply(
        self,
        session,
        ctx,
        state,
        authority,
        command,
        *,
        transition_candidate=None,
        persist=True,
        _native_inputs=None,
    ):
        if authority is not None and authority.canonical_binding is not None and command.action != "confirm-result":
            raise ValueError("Adopted Saved Draw cannot acquire new Entry or Draw mutations")
        clock, _rev, world, _health, cp, _saved, evidence = ctx
        result = {
            "command_id": command.command_id,
            "action": command.action,
            "manual_save_required": True,
        }
        if (
            state is not None
            and state.schema_version == "calendar_tour_authority.v3"
            and command.action not in {"transition", "season-transition"}
            and not (
                command.action == "adopt-saved-draw" or (command.action == "create-edition"
                and command.data.get("schema_version") in {"calendar_tournament_edition.v2", "calendar_tournament_edition.v3", "calendar_tournament_edition.v4", "calendar_tournament_edition.v5"})
            )
        ):
            from beta_engine.domain.tournaments.calendar_native_tour import (
                competition_tour,
            )

            state = competition_tour(state, command.expected_saved_head)
            from beta_engine.domain.players.calendar_native_competition import (
                competition_checkpoint,
            )

            previous_cp = cp
            cp = competition_checkpoint(cp)
            if persist:
                replace_checkpoint(session, previous=previous_cp, successor=cp, _verified_previous=previous_cp, _repository=self.repository)
            state = state.model_copy(update={"checkpoint_fingerprint": cp.fingerprint})
            ctx = (*ctx[:4], cp, *ctx[5:])
        if (command.action == "adopt-saved-draw" or (command.action == "create-edition" and command.data.get("schema_version") in {"calendar_tournament_edition.v2", "calendar_tournament_edition.v3", "calendar_tournament_edition.v4", "calendar_tournament_edition.v5"})) and state.schema_version != "native_fork_tour.v1":
            from beta_engine.domain.tournaments.calendar_global_slots import upgrade
            previous_cp = cp
            state, cp = upgrade(state, cp, command.expected_saved_head)
            if persist and cp != previous_cp:
                replace_checkpoint(session, previous=previous_cp, successor=cp, _verified_previous=previous_cp, _repository=self.repository)
            ctx = (*ctx[:4], cp, *ctx[5:])
        if command.action in {"resolve-group-tie", "withdraw-group"}:
            from beta_engine.application.calendar_native_groups import apply_group_tie, apply_group_withdrawal
            apply = apply_group_tie if command.action == 'resolve-group-tie' else apply_group_withdrawal
            return apply(session, ctx, state, authority, command, persist=persist, _repository=self.repository)
        if command.action in {"next-slot", "next-match"}:
            from beta_engine.application.calendar_global_slot_service import (
                apply_global_slot,
            )
            return apply_global_slot(session, ctx, state, command, persist=persist, native_inputs=_native_inputs, _repository=self.repository)
        if command.action == "initialize":
            from beta_engine.infrastructure.db.models import RunProspectModel

            if session.scalar(
                select(RunProspectModel.prospect_id)
                .where(RunProspectModel.run_id == cp.run_id)
                .limit(1)
            ):
                raise ValueError(
                    "Native intake source requires calendar materialization before Tour initialization"
                )
            effective_week = RunWeekPosition(
                calendar=clock, season_index=cp.week.season_index, week=cp.week.week
            )
            from beta_engine.application.calendar_pre_tour_turn_pro import (
                derive_pre_tour_turn_pro,
            )

            # Master v87: the exhibition weeks before the Tour are Week Transitions
            # too. Evaluate Turn Pro for each of them from the signed history.
            pre_tour = derive_pre_tour_turn_pro(world, cp, evidence)
            life = _lifecycle_history(world, effective_week, None, pre_tour=pre_tour)
            if persist:
                for item in life:
                    put_lifecycle(session, item)
            policy = CalendarTourPolicy(
                effective_week=effective_week,
                ranking=OfficialRankingPolicy(
                    policy_id="native-tour.initial.v1",
                    best_n=command.data.get("best_n", 15),
                ),
            )
            ranking = calculate_calendar_official_ranking(
                run_id=cp.run_id,
                branch_id=cp.branch_id,
                run_calendar=clock,
                week=ranking_week(cp.week),
                policy=policy.ranking,
                players=(),
                results=(),
            )
            state = CalendarTourState(
                run_id=cp.run_id,
                branch_id=cp.branch_id,
                week=effective_week,
                checkpoint_fingerprint=cp.fingerprint,
                lifecycle_fingerprint=life[-1].fingerprint,
                policies=(policy,),
                rankings=(ranking,),
                pre_tour_turn_pro=pre_tour,
            )
        elif command.action == "adopt-saved-draw":
            from beta_engine.application.native_canonical_draw_adoption import (
                adopt_saved_draw,
                require_professional_saved_draw,
                require_ranked_draw_tour_entry,
            )

            adopted = adopt_saved_draw(
                self.repository, ctx, state, command,
                replay_plan=_native_inputs[2] if session is None and _native_inputs else None,
            )
            turn_pro_rule = world is not None and world.lifecycle_policy.requires_turn_pro
            if adopted.edition.ranked or turn_pro_rule:
                lifecycle = (
                    _native_inputs[0]
                    if _native_inputs is not None
                    else get_lifecycle(
                        session, run_id=state.run_id, branch_id=state.branch_id,
                        week=state.week,
                    )
                )
                if turn_pro_rule:
                    # Master v87: Ranked or not, only professionals may play.
                    require_professional_saved_draw(adopted, state, lifecycle)
                else:
                    require_ranked_draw_tour_entry(adopted, state, lifecycle)
            state = state.model_copy(update={"editions": (*state.editions, adopted)})
            result["adopted_source_plan_fingerprint"] = adopted.canonical_binding.source_plan_fingerprint
        elif command.action == "create-edition":
            edition = CalendarTourEdition.model_validate_json(json.dumps(
                {k: v for k, v in command.data.items() if k != "scheduled_binding"}
            ))
            if (
                edition.week.calendar != clock
                or edition.week.ordinal < cp.week.ordinal
                or edition.announcement_week.ordinal <= cp.week.ordinal
            ):
                raise ValueError(
                    "New Edition must use this Run clock, announce at a future Week Transition and allow a full week before operations"
                )
            if any(a.edition.edition_id == edition.edition_id for a in state.editions):
                raise ValueError("Edition identity already exists")
            scheduled_binding = None
            if edition.schema_version == "calendar_tournament_edition.v5":
                scheduled_binding = self._scheduled_binding(session, state, command, edition)
            elif "scheduled_binding" in command.data:
                raise ValueError("Only a scheduled v5 Edition may carry a scheduled binding")
            if edition.schema_version not in {"calendar_tournament_edition.v3", "calendar_tournament_edition.v5"} and (edition.main_entrant_count not in (4, 8) or not edition.ranked):
                raise ValueError(
                    "Current executor supports full Ranked main-only 4/8 fields"
                )
            if edition.schema_version == "calendar_tournament_edition.v3":
                if (edition.group_configuration.rules.run_id, edition.group_configuration.rules.branch_id) != (state.run_id, state.branch_id):
                    raise ValueError("Group rules have a foreign Run/Branch source")
            elif edition.schema_version != "calendar_tournament_edition.v5":
                policy_type = (
                    CalendarFollowupEightPointPolicy
                    if edition.main_entrant_count == 8
                    else CalendarFollowupPointPolicy
                )
                policy_type(
                    category_label=edition.edition_id,
                    validity_weeks=edition.validity_weeks,
                    **edition.point_table,
                )
            if any(
                a.edition.week.ordinal == edition.week.ordinal
                and not (edition.schema_version in {"calendar_tournament_edition.v2", "calendar_tournament_edition.v3", "calendar_tournament_edition.v4", "calendar_tournament_edition.v5"} and a.edition.schema_version in {"calendar_tournament_edition.v2", "calendar_tournament_edition.v3", "calendar_tournament_edition.v4", "calendar_tournament_edition.v5"})
                and not (
                    edition.start_slot
                    > a.edition.start_slot + a.edition.main_entrant_count + 2
                    or a.edition.start_slot
                    > edition.start_slot + edition.main_entrant_count + 2
                )
                for a in state.editions
            ):
                raise ValueError(
                    "Edition global slots overlap; shared simultaneous cross-Edition authority is unsupported"
                )
            if edition.edition_id in {
                getattr(evidence, "knockout", evidence).match_id,
                *(t.tournament_id for t in cp.tournaments),
            }:
                raise ValueError(
                    "Existing exhibition cannot be promoted to an Official Edition"
                )
            state = state.model_copy(
                update={
                    "editions": state.editions
                    + (
                        CalendarEditionAuthority(
                            edition=edition,
                            created_command_id=command.command_id,
                            created_saved_head=command.expected_saved_head,
                            scheduled_binding=scheduled_binding,
                        ),
                    )
                }
            )
        elif command.action == "policy":
            policy = CalendarTourPolicy.model_validate_json(json.dumps(command.data))
            if (
                policy.effective_week.calendar != clock
                or policy.effective_week.ordinal <= cp.week.ordinal
            ):
                raise ValueError(
                    "Policy changes must be prospectively effective on this Run clock"
                )
            if any(
                p.effective_week.ordinal == policy.effective_week.ordinal
                for p in state.policies
            ):
                raise ValueError("An effective policy already exists at this week")
            state = state.model_copy(
                update={
                    "policies": tuple(
                        sorted(
                            (*state.policies, policy),
                            key=lambda p: p.effective_week.ordinal,
                        )
                    )
                }
            )
        elif command.action in {"transition", "season-transition"}:
            impact, successor = transition_candidate
            if persist:
                replace_checkpoint(session, previous=cp, successor=successor, _verified_previous=cp, _repository=self.repository)
            _fault_injection_point("after_development_write")
            from beta_engine.domain.rankings.calendar_official import (
                CalendarOfficialRankingSnapshot,
            )

            ranking = CalendarOfficialRankingSnapshot.model_validate_json(
                json.dumps(impact["ranking"])
            )
            from beta_engine.infrastructure.db.player_lifecycle_state import (
                _parse_lifecycle_json,
            )

            lifecycle = _parse_lifecycle_json(json.dumps(impact["lifecycle"]))
            if impact.get("native_transition"):
                from beta_engine.infrastructure.db.player_health_state import (
                    _parse_health_json,
                    put_health,
                )

                if persist:
                    for raw in impact["health_states"]:
                        put_health(session, _parse_health_json(json.dumps(raw)))
                _fault_injection_point("after_health_write")
            if persist:
                put_lifecycle(session, lifecycle)
            _fault_injection_point("after_lifecycle_write")
            event = {
                "kind": (
                    "season_transition_completed"
                    if command.action == "season-transition"
                    else "week_transition_completed"
                ),
                "week": successor.week.model_dump(mode="json"),
                "ranking_fingerprint": ranking.fingerprint,
                "source_command_id": command.command_id,
                "announced_edition_ids": [
                    a.edition.edition_id
                    for a in state.editions
                    if a.edition.announcement_week.ordinal == successor.week.ordinal
                ],
            }
            # Master v87 public World Event fields; omitted when empty.
            event.update(
                turn_pro_public_fields(
                    impact.get("turn_pro_decisions", ()), lifecycle, successor.week
                )
            )
            transition = CalendarTourTransition(
                command_id=command.command_id,
                completed_week=RunWeekPosition.model_validate_json(
                    json.dumps(impact["completed_week"])
                ),
                target_week=successor.week,
                sporting_advance_fingerprint=impact["sporting"]["advance_fingerprint"],
                ranking_fingerprint=ranking.fingerprint,
                health_fingerprint=impact["health_fingerprint"],
                ages=impact["ages"],
                retired_player_ids=impact["retired_player_ids"],
                public_event=event,
                turn_pro_decisions=tuple(
                    PlayerTurnProDecision.model_validate_json(json.dumps(raw))
                    for raw in impact.get("turn_pro_decisions", ())
                ),
                turn_pro_model=(
                    TurnProModelPolicy.model_validate_json(
                        json.dumps(impact["turn_pro_model"])
                    )
                    if impact.get("turn_pro_model") is not None
                    else None
                ),
            )
            updates = {
                "schema_version": (
                    "calendar_tour_authority.v5" if state.schema_version == "calendar_tour_authority.v5" else
                    "calendar_tour_authority.v4"
                    if state.schema_version in {"calendar_tour_authority.v4", "calendar_tour_authority.v5", "native_fork_tour.v1"}
                    else "calendar_tour_authority.v3"
                    if impact.get("native_transition")
                    else "calendar_tour_authority.v2"
                    if command.action == "season-transition"
                    else state.schema_version
                ),
                "week": successor.week,
                "slot_cursor": 0,
                "checkpoint_fingerprint": successor.fingerprint,
                "lifecycle_fingerprint": lifecycle.fingerprint,
                "rankings": state.rankings + (ranking,),
                "transitions": state.transitions + (transition,),
            }
            if (
                impact.get("native_transition")
                and state.schema_version not in {"calendar_tour_authority.v4", "calendar_tour_authority.v5"}
            ):
                from beta_engine.domain.tournaments.calendar_native_tour import (
                    CalendarNativeTourState,
                )

                values = {key: getattr(state, key) for key in type(state).model_fields}
                values.update(updates)
                values.update(
                    schema_version="calendar_tour_authority.v3",
                    native_root_tour=getattr(state, "native_root_tour", state),
                    native_root_saved_head=getattr(
                        state, "native_root_saved_head", command.expected_saved_head
                    ),
                    native_root_health_state_count=getattr(
                        state,
                        "native_root_health_state_count",
                        impact["source_health_state_count"],
                    ),
                )
                # Receipt is attached immediately below in execute, before the
                # strict persisted v3 validator sees this staged aggregate.
                state = CalendarNativeTourState.model_construct(**values)
            else:
                state = state.model_copy(update=updates)
            result["impact"] = impact
            _fault_injection_point("after_ranking_and_public_event_staging")
        else:
            if authority is None:
                raise ValueError("This command requires an Edition")
            operation_week = (
                authority.scheduled_binding.final_round.week
                if authority.scheduled_binding is not None and command.action == "confirm-result"
                else authority.edition.week
            )
            if operation_week.ordinal != cp.week.ordinal:
                raise ValueError(
                    "Edition operation is outside its scheduled current week"
                )
            if (
                authority.scheduled_binding is not None
                and command.action in {"submit", "approve", "draw"}
                and state.slot_cursor >= authority.edition.start_slot
            ):
                raise ValueError("Scheduled Entry/Draw must precede its first Qualification round")
            if not any(
                authority.edition.edition_id
                in t.public_event.get("announced_edition_ids", [])
                for t in state.transitions
                if t.target_week.ordinal < cp.week.ordinal
            ):
                raise ValueError(
                    "Edition requires its public announcement at least one whole week before operations"
                )
            if command.action == "submit":
                if authority.field:
                    raise ValueError("Applications are closed by field approval")
                ids = command.data.get("player_ids")
                if (
                    not isinstance(ids, list)
                    or not ids
                    or len(set(ids)) != len(ids)
                    or any(type(p) is not str for p in ids)
                ):
                    raise ValueError(
                        "Select distinct player IDs for the application batch"
                    )
                native_competition = (
                    state.schema_version in {"calendar_tour_authority.v4", "calendar_tour_authority.v5", "native_fork_tour.v1"}
                )
                current_lifecycle = (
                    (
                        _native_inputs[0]
                        if _native_inputs is not None
                        else get_lifecycle(
                            session,
                            run_id=state.run_id,
                            branch_id=state.branch_id,
                            week=cp.week,
                        )
                    )
                    if native_competition
                    else None
                )
                owned = {
                    p.player_id: p
                    for p in (
                        current_lifecycle.players
                        if current_lifecycle is not None
                        else world.players
                    )
                }
                if set(ids) - owned.keys() or set(ids) & {
                    s.player_id for s in authority.submissions
                }:
                    raise ValueError(
                        "Application player is foreign or already submitted"
                    )
                entry_policy = (
                    current_lifecycle.policy
                    if current_lifecycle is not None
                    else world.lifecycle_policy
                )
                if entry_policy.requires_turn_pro:
                    # Master v87: only a player who already turned pro may apply.
                    # Without a stored native lifecycle, use the same derived
                    # history (World + applications + recorded Turn Pro) that
                    # the ranking roster is built from.
                    gate_lifecycle = (
                        current_lifecycle
                        if current_lifecycle is not None
                        else _lifecycle_history(world, cp.week, state)[-1]
                    )
                    for pid in sorted(ids):
                        require_professional_for_entry(gate_lifecycle, pid, cp.week)
                slot = authority.edition.start_slot
                submissions = tuple(
                    sorted(
                        (
                            TournamentApplicationSubmissionAuthority(
                                schema_version="tournament_application_submission_authority.v2",
                                application_id=f"{authority.edition.edition_id}:{pid}",
                                run_id=state.run_id,
                                branch_id=state.branch_id,
                                event_id=authority.edition.edition_id,
                                player_id=pid,
                                entry_window="main",
                                submission_week=authority.edition.week,
                                decision_slot_ordinal=slot,
                                nr_tie_break_token=canonical_hash(
                                    {
                                        "run": state.run_id,
                                        "branch": state.branch_id,
                                        "player": pid,
                                    }
                                ),
                                validation_authority_id=command.command_id,
                                validation_authority_fingerprint=authority.edition.fingerprint,
                                provenance=f"Manual validated native Tour application: {command.operator_label}; {command.audit_reason}",
                            )
                            for pid in ids
                        ),
                        key=lambda s: s.application_id,
                    )
                )
                if any(
                    (
                        owned[pid].status == "retired"
                        if native_competition
                        else int(age_in_run_years(owned[pid], cp.week))
                        >= world.lifecycle_policy.automatic_retirement_age
                    )
                    for pid in ids
                ):
                    raise ValueError(
                        "Retired-age player cannot submit a Tour application"
                    )
                if persist:
                    # A new reviewed batch may include another application in
                    # an already committed simultaneous entry slot. Include its
                    # actual existing submissions so the ordinary batch writer
                    # can preserve the established first-entry authority. Never
                    # replace that trigger or treat a later slot as simultaneous.
                    simultaneous = tuple(
                        s for a in state.editions for s in a.submissions
                        if authority.edition.schema_version in {"calendar_tournament_edition.v2", "calendar_tournament_edition.v3", "calendar_tournament_edition.v4", "calendar_tournament_edition.v5"}
                        and s.decision_position == submissions[0].decision_position
                    )
                    record_valid_application_submission_batch(
                        session,
                        TournamentApplicationSubmissionBatchAuthority.from_submissions(
                            (*simultaneous, *submissions)
                        ),
                    )
                authority = authority.model_copy(
                    update={
                        "submissions": tuple(
                            sorted(
                                authority.submissions + submissions,
                                key=lambda s: s.application_id,
                            )
                        )
                    }
                )
            elif command.action == "approve":
                capacity = authority.entry_capacity
                required = (
                    capacity.direct_main_slots + capacity.qualification_draw_size
                    if authority.scheduled_binding is not None
                    else authority.edition.main_entrant_count
                )
                if (
                    authority.field
                    or len(authority.submissions) < required
                ):
                    raise ValueError(
                        "Approval requires enough valid applications and an unapproved Edition"
                    )
                binding = TournamentRankingSnapshotAuthority(
                    schema_version="tournament_ranking_snapshot_authority.v2",
                    run_id=state.run_id,
                    branch_id=state.branch_id,
                    event_id=authority.edition.edition_id,
                    ranking_week=cp.week,
                    ranking_snapshot=state.rankings[-1],
                    adopted_by_command_id=command.command_id,
                )
                field = TournamentEntryFieldResolver.build_initial(
                    authority=binding,
                    applications=tuple(
                        s.to_entry_field_application() for s in authority.submissions
                    ),
                    capacity=capacity,
                )
                accepted = set(field.direct_main_player_ids)
                if any(
                    a.field
                    and not (authority.edition.schema_version in {"calendar_tournament_edition.v2", "calendar_tournament_edition.v3", "calendar_tournament_edition.v4", "calendar_tournament_edition.v5"} and a.edition.schema_version in {"calendar_tournament_edition.v2", "calendar_tournament_edition.v3", "calendar_tournament_edition.v4", "calendar_tournament_edition.v5"})
                    and a.edition.edition_id != authority.edition.edition_id
                    and a.edition.week.ordinal == cp.week.ordinal
                    and accepted.intersection(a.field.direct_main_player_ids)
                    for a in state.editions
                ):
                    raise ValueError(
                        "Week Tournament Lock conflict: a player is already approved in another official Edition; native conflict resolution is required"
                    )
                authority = authority.model_copy(
                    update={"field": field, "ranking_authority": binding}
                )
                result["approved_field"] = field.model_dump(mode="json")
            elif command.action == "draw":
                if authority.field is None or authority.draw:
                    raise ValueError(
                        "Draw requires an approved field and no existing draw"
                    )
                if authority.scheduled_binding is not None:
                    authority = self._scheduled_wild_cards(
                        session, ctx, state, authority, command, _native_inputs
                    )
                    result["wild_card_player_ids"] = list(
                        authority.wild_card_authority.active_wild_card_player_ids
                    ) if authority.wild_card_authority else []
                draw = build_draw(authority, command.command_id, command.seed)
                authority = authority.model_copy(
                    update={
                        "draw": draw,
                        "draw_seed": command.seed,
                        "draw_command_id": command.command_id,
                    }
                )
                if authority.scheduled_binding is not None:
                    # Validates the complete source-sized field, seeds and capacity.
                    from beta_engine.domain.tournaments.native_scheduled_knockout import (
                        scheduled_edition_plan,
                    )

                    result["scheduled_plan_fingerprint"] = scheduled_edition_plan(authority).fingerprint
                result["draw"] = draw.model_dump(mode="json")
            elif command.action == "play":
                if authority.draw is None or authority.tournament_fingerprint:
                    raise ValueError(
                        "Play requires a pre-existing Saved draw and unplayed Edition"
                    )
                earlier = [
                    a
                    for a in state.editions
                    if a.edition.week.ordinal == cp.week.ordinal
                    and a.edition.start_slot < authority.edition.start_slot
                    and not a.result_confirmed
                ]
                if earlier:
                    raise ValueError(
                        "Complete the nearest earlier mandatory Edition first"
                    )
                size = authority.edition.main_entrant_count
                policy_cls = (
                    CalendarFollowupEightPointPolicy
                    if size == 8
                    else CalendarFollowupPointPolicy
                )
                cmd_cls = (
                    CalendarFollowupEightScoredCommand
                    if size == 8
                    else CalendarFollowupScoredCommand
                )
                point_policy = policy_cls(
                    category_label=authority.edition.edition_id,
                    validity_weeks=authority.edition.validity_weeks,
                    **authority.edition.point_table,
                )
                played = (
                    self._play_native(
                        session,
                        ctx,
                        state,
                        authority,
                        command,
                        persist=persist,
                        native_inputs=_native_inputs,
                    )
                    if state.schema_version in {"calendar_tour_authority.v4", "calendar_tour_authority.v5", "native_fork_tour.v1"}
                    else CalendarFollowupKnockoutService(self.repository).simulate(
                        run_id=state.run_id,
                        branch_id=state.branch_id,
                        _tour_session=session,
                        _tour_context=ctx,
                        _edition_authority_fingerprint=authority.execution_fingerprint,
                        command=cmd_cls(
                            command_id=command.command_id,
                            tournament_id=authority.edition.edition_id,
                            expected_saved_head=command.expected_saved_head,
                            expected_checkpoint_fingerprint=cp.fingerprint,
                            entrant_ids=[
                                s.player_id for s in authority.draw.main.slots
                            ],
                            seed=command.seed,
                            operator_label=command.operator_label,
                            audit_reason=command.audit_reason,
                            point_policy=point_policy,
                            explicit_point_confirmation=True,
                        ),
                    )
                )
                authority = authority.model_copy(
                    update={
                        "played_saved_head": command.expected_saved_head,
                        "tournament_fingerprint": played["fingerprint"],
                    }
                )
                state = state.model_copy(
                    update={"checkpoint_fingerprint": played["checkpoint_fingerprint"]}
                )
                result["played"] = {
                    k: played[k]
                    for k in (
                        "fingerprint",
                        "checkpoint_fingerprint",
                        "winner_player_id",
                        "prepared_awards",
                    )
                }
                if "participant_identities" in played:
                    result["played"]["participant_identities"] = played[
                        "participant_identities"
                    ]
                result["played"]["match_ids"] = [
                    m["match_id"] for m in played["tournament"]["matches"]
                ]
            elif command.action == "confirm-result":
                if not authority.tournament_fingerprint or authority.result_confirmed:
                    raise ValueError(
                        "Results require a Saved played Edition and independent confirmation"
                    )
                event = next(
                    t
                    for t in cp.tournaments
                    if t.tournament_id == authority.edition.edition_id
                )
                result["results"] = [
                    r.model_dump(mode="json") for r in edition_results(authority, event)
                ]
                authority = authority.model_copy(update={"result_confirmed": True})
            offsets = {
                "submit": 0,
                "approve": 1,
                "draw": 2,
                "play": authority.edition.main_entrant_count + 1,
                "confirm-result": authority.edition.main_entrant_count + 2,
            }
            state = state.model_copy(
                update={
                    "slot_cursor": state.slot_cursor if authority.edition.schema_version in {"calendar_tournament_edition.v2", "calendar_tournament_edition.v3", "calendar_tournament_edition.v4", "calendar_tournament_edition.v5"} else authority.edition.start_slot
                    + offsets[command.action],
                    "editions": tuple(
                        authority
                        if a.edition.edition_id == authority.edition.edition_id
                        else a
                        for a in state.editions
                    ),
                }
            )
        return state, result
