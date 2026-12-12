"""EXPERIMENT — DO NOT MERGE. Gen II-L4 bounded semantic fold (contract K-18, unapproved).

``stream_fold`` re-derives HEAD's complete sporting/Tour history from its
competition root exactly like production ``_verify_competition_payload`` (the
receipt loop below is a line-by-line copy; every deviation is marked ``K-18``),
but the REPLAYED history is bounded like the runtime's own:

* each receipt runs inside a private replay scope of a separate replay owner
  (``_Replayer``), pruned to the objects it still holds after every receipt;
* when the replayed checkpoint enters a new week, every replayed event before
  it is compared with HEAD's authenticated ledger entry and then loses its
  match detail (the completed tournaments and their result fingerprints were
  derived from the complete matches first), so RAM holds one week of complete
  replayed matches, not the whole history.

K-18 deviations from the production fold:

1. A replayed event is compared with HEAD's event by its canonical encoding:
   SHA-256 of ``u_text(event.model_dump(mode="json"))`` must equal the
   ``entry_digest`` the ledger binds for that position. Production compares
   the decoded models with ``!=``. (Equal canonical encodings of models of the
   same production type are the basis of every production fingerprint.)
2. ``cp != checkpoint`` at the end becomes: equal event count, the identical
   competition root object, every position compared as in (1), and every
   compared replayed event still the very object (or its evicted copy) that
   the final replayed checkpoint holds (no later rewrite of a closed week).
3. ``verified_states`` (source proofs for later Saved readers) is not built:
   production builds it only when ``source_proofs`` is given.
4. ``ctx`` carries HEAD's payload WITHOUT the checkpoint component (the L2/L3
   runtime's own step context does the same).
"""

from __future__ import annotations

import json
import time
from types import SimpleNamespace

from beta_engine.experiment_gen2.ledger import G2IntegrityError, sha, u_text
from beta_engine.experiment_gen2.runtime_l2 import L2Runtime, Seq


class _Replayer(L2Runtime):
    """Holder of the replayed state: borrows the runtime's scope/eviction mechanics."""

    def __init__(self, cp, state):  # noqa: D401 - deliberately no store
        self._scope = self._persist = None
        self._result_fps = {}
        self.evicted_texts = self.evicted_matches = 0
        self.head_comp = self.mirror = None
        self.cp, self.saved, self.cp_fp = cp, cp, None
        self.state, self.tour_fingerprint = state, None
        self.timers = {}
        self.comp = {"calendar_player_sporting_checkpoint": {"seqs": {0: Seq([], [])}, "seqhash": ("", [], None)}}

    def advance(self, cp, state):
        self.cp = self.saved = cp
        self.state = state


def _event_digest(event):
    return sha(u_text(event.model_dump(mode="json")).encode())


class _ClosedWeeks:
    """K-18 (1)/(2): replayed events of closed weeks, compared with the ledger, then evicted."""

    def __init__(self, replayer, digests):
        self.replayer, self.digests = replayer, digests
        self.compared = {}  # position -> replayed event object compared with the ledger
        self.stats = {"settles": 0, "compared": 0, "evicted_matches": 0}

    def expect(self, index, event):
        if _event_digest(event) != self.digests[index]:
            raise ValueError("Native sporting history differs from its authenticated ledger entry")

    def unchanged(self, cp):
        if any(index >= len(cp.events) or cp.events[index] is not event for index, event in self.compared.items()):
            raise ValueError("A closed replayed week was rewritten after its comparison")

    def settle(self, cp, previous):
        """Compare the replayed events of closed weeks, then evict their detail."""
        from beta_engine.domain.tournaments.calendar_global_slots import (
            GlobalCompetitionCheckpoint,
            completed_tournaments,
        )

        replayer = self.replayer
        replayer.advance(cp, previous)
        if not isinstance(cp, GlobalCompetitionCheckpoint):
            return cp
        self.unchanged(cp)
        for index, event in enumerate(cp.events):
            if index in self.compared or index >= len(cp.events) - 1:
                continue
            if index >= len(self.digests):
                raise ValueError("Native competition has more events than its history")
            self.expect(index, event)
            self.compared[index] = event
            self.stats["compared"] += 1
        with replayer._step_scope():
            completed_tournaments(cp.events)
        before = replayer.evicted_matches
        replayer.evict_detail(partial=True)
        self.stats["evicted_matches"] += replayer.evicted_matches - before
        self.stats["settles"] += 1
        new = replayer.cp
        for index in self.compared:  # only this eviction may replace a compared event
            self.compared[index] = new.events[index]
        return new

    def finish(self, cp):
        """Every position not compared at a settle is compared now (the open week)."""
        self.unchanged(cp)
        for index, event in enumerate(cp.events):
            if index not in self.compared:
                self.expect(index, event)
                self.stats["compared"] += 1


def _fold_root(runtime, payload, evidence):
    """HEAD's authenticated Tour owner and the production historical root inputs of the fold."""
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalCompetitionCheckpoint, GlobalTourState
    from beta_engine.domain.tournaments.calendar_native_tour import CalendarNativeCompetitionTourState
    from beta_engine.domain.tournaments.calendar_tour import parse_tour_json
    from beta_engine.infrastructure.db.calendar_native_competition import root_payload
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import saved_checkpoint
    from beta_engine.infrastructure.db.calendar_tour import saved_tour
    from beta_engine.infrastructure.db.initial_world_state import load_saved_initial_world
    from beta_engine.infrastructure.db.player_health_state import load_saved_health
    from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
    from beta_engine.infrastructure.db.run_prospect_source_state import load_saved_run_prospect_source

    checkpoint = runtime.cp  # HEAD, streamed: closed weeks hold no match detail
    if len(runtime.lineage.cp_digests) != len(checkpoint.events):
        raise G2IntegrityError("Checkpoint events and their ledger positions differ")
    run_id, branch_id = checkpoint.run_id, checkpoint.branch_id
    component = payload["content"].get("calendar_tour_authority", {})
    state = parse_tour_json(json.dumps(component.get("state")))
    if not isinstance(state, (CalendarNativeCompetitionTourState, GlobalTourState)) or (
        state.run_id, state.branch_id, state.fingerprint, state.checkpoint_fingerprint,
    ) != (run_id, branch_id, component.get("fingerprint"), runtime.cp_fp):  # K-18: authenticated decode fingerprint
        raise ValueError("Native competition identity or coupled Tour owner differs")
    root_cp, root_tour = checkpoint.competition_root, state.competition_root_tour
    old = root_payload(payload, root_cp, root_tour)
    world = load_saved_initial_world(payload, run_id=run_id, branch_id=branch_id)
    life = load_saved_lifecycle(payload, run_id=run_id, branch_id=branch_id)
    health = load_saved_health(payload, run_id=run_id, branch_id=branch_id)
    source = load_saved_run_prospect_source(payload, run_id=run_id)
    if source is None and isinstance(checkpoint, GlobalCompetitionCheckpoint):
        from beta_engine.infrastructure.db.run_prospect_source_state import RunProspectSourceSnapshot
        source = RunProspectSourceSnapshot("run_prospect_source.v1", run_id, (), canonical_hash([]))
    if (
        saved_checkpoint(old, evidence, run_id=run_id, branch_id=branch_id) != root_cp
        or saved_tour(old, run_id=run_id, branch_id=branch_id, checkpoint=root_cp) != root_tour
    ):
        raise ValueError("Native competition historical root differs")
    return SimpleNamespace(checkpoint=checkpoint, state=state, root_cp=root_cp, root_tour=root_tour,
                           world=world, life=life, health=health, source=source)


def stream_fold(runtime, payload, evidence):
    """Bounded-memory sporting fold of ``runtime``'s HEAD (raises on any difference).

    The receipt loop is a line-by-line copy of production
    ``_verify_competition_payload`` (kept that way so it can be diffed against
    it); setup and the closed-week ledger live in ``_fold_root``/``_ClosedWeeks``.
    """
    from beta_engine.application.calendar_tour_service import CalendarTourCommit, CalendarTourService
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.players.calendar_native_competition import competition_checkpoint
    from beta_engine.domain.players.calendar_native_sporting_checkpoint import CalendarNativeSportingWeek
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalCompetitionCheckpoint, upgrade
    from beta_engine.domain.tournaments.calendar_native_tour_week import prepare_native_tour_week

    started = time.perf_counter()
    root = _fold_root(runtime, payload, evidence)
    checkpoint, state, root_cp, root_tour = root.checkpoint, root.state, root.root_cp, root.root_tour
    world, life, health, source = root.world, root.life, root.health, root.source
    run_id, branch_id = checkpoint.run_id, checkpoint.branch_id
    previous, cp = root_tour, root_cp
    event_index = 0
    receipts = state.receipts[len(previous.receipts):]
    if not receipts:
        raise ValueError("Native competition lacks confirmed commands")
    service = CalendarTourService(None)
    replayer = _Replayer(cp, previous)
    closed = _ClosedWeeks(replayer, runtime.lineage.cp_digests)
    expect_event = closed.expect

    for receipt in receipts:
        week_before = cp.week.ordinal
        with replayer._step_scope():
            request = CalendarTourCommit.model_validate_json(json.dumps(receipt.request))
            command = request.command
            if (
                command.command_id != receipt.command_id
                or command.expected_tour_fingerprint != previous.fingerprint
                or command.expected_checkpoint_fingerprint != cp.fingerprint
                or command.action in {"initialize", "policy"}
            ):
                raise ValueError("Native competition command differs from its preceding owners")
            authority = next((a for a in previous.editions if a.edition.edition_id == command.edition_id), None)
            next_cp = cp
            impact = None
            clock = cp.week.calendar
            if command.action == "create-edition":
                clock = RunCalendar.from_metadata(command.data["week"]["calendar"])
            replay_adoption_plan = None
            if command.action == "adopt-saved-draw":
                adopted = next((a for a in state.editions if a.edition.edition_id == command.data["event_id"]), None)
                if adopted is None or adopted.canonical_binding is None:
                    raise ValueError("Native adoption lacks its immutable canonical source")
                replay_adoption_plan = adopted.canonical_binding.plan(adopted.draw)
                clock = replay_adoption_plan.calendar
            if command.action in {"transition", "season-transition", "play"}:
                if event_index >= len(checkpoint.events):
                    raise ValueError("Native competition lacks actual sporting event")
                event = checkpoint.events[event_index]  # K-18: may be evicted; only its week is read
                clock = (
                    event.advance.target_week.calendar
                    if isinstance(event, CalendarNativeSportingWeek)
                    else event.week.calendar
                )
            if command.action in {"transition", "season-transition"}:
                if command.data or command.edition_id is not None:
                    raise ValueError("Natural transition cannot contain Edition inputs")
                ctx = (clock, None, world, next(h for h in reversed(health) if h.week.ordinal <= cp.week.ordinal),
                       cp, cp, evidence)
                blockers = service._transition_blockers(previous, ctx, season=command.action == "season-transition")
                if blockers:
                    raise ValueError("Historical transition was blocked: " + ", ".join(blockers))
                from beta_engine.infrastructure.db.calendar_native_tour import recorded_turn_pro_model

                impact, next_cp = prepare_native_tour_week(
                    state=previous,
                    checkpoint=cp,
                    world=world,
                    source=source,
                    lifecycle=life[: cp.week.ordinal + 1],
                    health=health[: receipt.result.get("impact", {}).get("source_health_state_count",
                                                                         cp.week.ordinal + 1)],
                    clock=clock,
                    knockout=getattr(evidence, "knockout", evidence),
                    command=command.model_dump(mode="json"),
                    turn_pro_model=recorded_turn_pro_model(receipt.result),
                )
                expect_event(event_index, next_cp.events[-1])  # K-18 (1)
                event_index += 1
            elif command.action == "play":
                if authority is None or authority.draw is None or authority.tournament_fingerprint:
                    raise ValueError("Native play requires its actual unplayed draw")
                impact = {
                    "action": "play",
                    "manual_save_required": True,
                    "edition_authority_fingerprint": authority.execution_fingerprint,
                    "entrant_ids": [s.player_id for s in authority.draw.main.slots],
                    "point_table": authority.edition.point_table,
                }
            ctx = (
                clock,
                SimpleNamespace(saved_revision=SimpleNamespace(payload=payload)),  # K-18 (4)
                world,
                next(h for h in reversed(health) if h.week.ordinal <= cp.week.ordinal),
                cp,
                cp,
                evidence,
            )
            if command.action not in {"create-edition", "adopt-saved-draw", "transition", "season-transition",
                                      "next-slot", "next-match"}:
                if authority is None:
                    raise ValueError("Native command lacks Edition")
                offsets = {"submit": 0, "approve": 1, "draw": 2, "play": 3,
                           "confirm-result": authority.edition.main_entrant_count + 2}
                if authority.edition.schema_version.endswith(".v1") and (authority.edition.start_slot + offsets[
                    command.action
                ] < previous.slot_cursor or any(
                    a.edition.week.ordinal == cp.week.ordinal
                    and a.edition.start_slot < authority.edition.start_slot
                    and not a.result_confirmed
                    for a in previous.editions
                )):
                    raise ValueError("Native command precedes unresolved Simulation Slot")
            native_inputs = (life[cp.week.ordinal], source)
            if command.action == "adopt-saved-draw":
                native_inputs = (*native_inputs, replay_adoption_plan)
            if command.action == "play":
                from beta_engine.domain.players.calendar_native_competition import play_native_tournament

                replayed_event, next_cp = play_native_tournament(
                    checkpoint=cp,
                    world=world,
                    lifecycle=life[cp.week.ordinal],
                    health=next(h for h in reversed(health) if h.week.ordinal <= cp.week.ordinal),
                    source=source.for_week(cp.week.ordinal),
                    clock=clock,
                    authority=authority,
                    command=command,
                    knockout=getattr(evidence, "knockout", evidence),
                )
                expect_event(event_index, next_cp.events[-1])  # K-18 (1)
                event_index += 1
                native_inputs = (*native_inputs, (replayed_event, next_cp))
            if command.action in {"next-slot", "next-match"}:
                from beta_engine.application.calendar_global_slot_service import prepare_global_slot
                from beta_engine.domain.tournaments.calendar_global_slots import accept_slot

                slot, impact = prepare_global_slot(None, ctx, previous, command, native_inputs=native_inputs)
                selected = impact["selected_match_ids"][0] if command.action == "next-match" else None
                next_cp, _ = accept_slot(cp, slot, match_id=selected)
                native_inputs = (*native_inputs, (slot, next_cp))
                event_index = len(next_cp.events)
            planned, result = service._apply(
                None, ctx, previous, authority, command, persist=False,
                transition_candidate=(impact, next_cp), _native_inputs=native_inputs,
            )
            if planned.schema_version == "calendar_tour_authority.v5" and not isinstance(cp, GlobalCompetitionCheckpoint):
                next_cp = upgrade(previous, cp, command.expected_saved_head)[1]
            elif cp is root_cp and planned.schema_version == "calendar_tour_authority.v4":
                next_cp = competition_checkpoint(cp)
            if impact is None:
                impact = result
            preview = {
                "schema_version": "calendar_tour_command_preview.v1",
                "run_id": run_id,
                "branch_id": branch_id,
                "command": command.model_dump(mode="json"),
                "week": cp.week.model_dump(mode="json"),
                "edition": authority.model_dump(mode="json") if authority else None,
                "impact": impact,
            }
            if canonical_hash(preview) != request.expected_preview_fingerprint or canonical_hash(
                result
            ) != canonical_hash(receipt.result):
                raise ValueError("Native competition confirmation/result does not rebuild")
            previous_before_tie = previous
            previous = planned.model_copy(update={"receipts": planned.receipts + (receipt,)})
            if command.action in {"resolve-group-tie", "withdraw-group"}:
                from beta_engine.application.calendar_native_groups import apply_group_tie, apply_group_withdrawal
                apply = apply_group_tie if command.action == "resolve-group-tie" else apply_group_withdrawal
                captured = {}
                apply(None, ctx, previous_before_tie, authority, command, persist=False, _successor_out=captured)
                next_cp = captured["checkpoint"]
            cp = next_cp
            replayer.advance(cp, previous)
        if cp.week.ordinal != week_before:
            cp = closed.settle(cp, previous)
    # K-18 (2): the final replayed history equals HEAD position by position.
    if event_index != len(checkpoint.events) or len(cp.events) != len(checkpoint.events):
        raise ValueError("Native competition differs from complete confirmed history")
    if cp.competition_root is not checkpoint.competition_root or previous != state:
        raise ValueError("Native competition differs from complete confirmed history")
    closed.finish(cp)
    stats = {"receipts": len(receipts), **closed.stats, "seconds": round(time.perf_counter() - started, 3)}
    replayer._persist = None  # never ``close()``: that would unfreeze the runtime's heap
    return stats
