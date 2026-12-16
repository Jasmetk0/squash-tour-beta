"""Read-only native fork projections from an already authenticated Saved/draft context.

The stock service and scoped Gen II chain have independent physical readers.
This module owns only the common wire projection, not trust or persistence.
"""
from beta_engine.application.native_fork_runtime_reducer import tour_fingerprint, transition_blockers
from beta_engine.domain.rankings.calendar_terminal_result import CalendarTerminalRankingResult, result_activation_ordinal
from beta_engine.domain.tournaments.calendar_tour import edition_results


def native_fork_inspection(revision, draft, signed, current, sources):
    from beta_engine.application.calendar_tour_season_summary import (
        completed_season_indices,
        saved_final_closure,
    )
    from beta_engine.domain.native_fork_runtime import ForkCompetitionView
    from beta_engine.domain.players.calendar_native_competition import (
        native_match_slot,
    )

    names = {p.player_id: p.name for p in sources.world.players}
    if sources.prospects:
        names.update(
            {
                r["prospect_id"]: r.get("display_name") or r["prospect_id"]
                for r in sources.prospects.records
            }
        )
    life = {p.player_id: p for p in current.lifecycle.players}
    evidence, contributions = {}, {}
    tournaments = {
        t.tournament_id: t
        for t in ForkCompetitionView(current, sources.checkpoint).tournaments
    }
    counted = {
        r.source_fingerprint
        for row in current.tour.rankings[-1].rows
        for r in row.counted_results
    }
    for authority in current.tour.editions:
        event = tournaments.get(authority.edition.edition_id)
        if event is None or not authority.tournament_fingerprint:
            continue
        results = edition_results(authority, event)
        evidence[authority.edition.edition_id] = {
            "results": [
                {**r.model_dump(mode="json"), "stage": a.reached_stage}
                for r, a in zip(results, event.prepared_awards, strict=True)
            ],
            "matches": [
                {
                    "match_id": m.match_id,
                    "slot": next((s.number for s in ForkCompetitionView(current, sources.checkpoint).history_global_slots if hasattr(s, "accepted") and any(x.match_id == m.match_id for x in s.accepted)), None) if authority.edition.schema_version == "calendar_tournament_edition.v3" else native_match_slot(authority, i),
                    "player_a_id": m.result.player_a_id,
                    "player_b_id": m.result.player_b_id,
                    "winner_player_id": m.result.winner_player_id,
                    "rally_count": len(m.result.rally_log.events),
                }
                for i, m in enumerate(event.matches)
            ],
        }
        for result in results:
            age = current.week.ordinal - result_activation_ordinal(result, current.week.calendar)
            status = (
                "awaiting_confirmation"
                if not authority.result_confirmed
                else "closing_only"
                if isinstance(result, CalendarTerminalRankingResult) and age < 0
                else "awaiting_activation"
                if age < 0
                else "expired"
                if age >= result.validity_weeks
                else "counted"
                if result.source_fingerprint in counted
                else "excluded_best_n"
            )
            contributions.setdefault(result.player_id, []).append(
                {**result.model_dump(mode="json"), "status": status}
            )
    from beta_engine.application.calendar_global_slot_service import slot_inspection
    from beta_engine.application.calendar_native_groups import inspect_groups
    return {
        "groups": inspect_groups(current.tour, ForkCompetitionView(current, sources.checkpoint)),
        "schema_version": "calendar_tour_inspection.v1",
        "run_id": current.run_id,
        "branch_id": current.branch_id,
        "saved_head_revision_id": revision.revision_id,
        "draft_version": draft.draft_version,
        "run_calendar": sources.execution_calendar.to_metadata(),
        "saved_completed_seasons": completed_season_indices(signed.tour, saved_final_closure(revision.payload, current.branch_id, getattr(sources, "final_closure", None))),
        "checkpoint_fingerprint": current.checkpoint_fingerprint,
        "tour_fingerprint": tour_fingerprint(current, draft.draft_version),
        "saved": current == signed and draft.status == "clean",
        "sporting_saved": current.checkpoint_fingerprint
        == signed.checkpoint_fingerprint,
        "post_birth_competition_supported": True,
        "can_initialize": False,
        "players": [
            {
                "player_id": p.player_id,
                "name": names.get(p.player_id, p.player_id),
                "age": life[p.player_id].age,
                "status": life[p.player_id].status,
                "form": p.current_form,
                "sharpness": p.match_sharpness,
                "fatigue": p.long_term_fatigue,
            }
            for p in current.players
        ],
        "state": current.tour.model_dump(mode="json"),
        "edition_evidence": evidence,
        "next_slot": slot_inspection(current.tour, ForkCompetitionView(current, sources.checkpoint)),
        "contributions": contributions,
        "transition_blockers": transition_blockers(
            current, calendar=sources.execution_calendar
        ),
        "season_transition_blockers": transition_blockers(
            current, season=True, calendar=sources.execution_calendar
        ),
    }


def native_fork_player(revision, current, *, run_id, branch_id, player_id):
    record = next(
        (p for p in current.players if p.player_id == player_id), None
    )
    if record is None:
        raise ValueError(
            "Player does not belong to the current native fork population"
        )
    identity = next(
        p for p in current.lifecycle.players if p.player_id == player_id
    )
    from beta_engine.domain.tournaments.calendar_tour import (
        player_turn_pro_history,
        tour_turn_pro_decisions,
    )

    history = player_turn_pro_history(
        identity, current.lifecycle.policy, tour_turn_pro_decisions(current.tour)
    )
    return {
        "run_id": run_id,
        "branch_id": branch_id,
        "saved_head_revision_id": revision.revision_id,
        "checkpoint_fingerprint": current.checkpoint_fingerprint,
        "record": record.model_dump(mode="json"),
        "lifecycle": identity.model_dump(mode="json"),
        **({"turn_pro": history} if history is not None else {}),
    }


def native_fork_replay(signed, current, sources, *, match_id):
    from beta_engine.core import DeterministicRng
    from beta_engine.domain.matches.match_engine import MatchEngine
    from beta_engine.domain.native_fork_runtime import ForkCompetitionView
    from beta_engine.domain.run_packages import canonical_hash

    if current != signed:
        raise ValueError("Save native fork before historical replay")
    matches = (
        tuple(sources.opening.matches)
        + ForkCompetitionView(signed, sources.checkpoint).played_continuations
    )
    entry = next(
        (m for m in matches if m.input_context.match_id == match_id), None
    )
    if entry is None:
        raise KeyError("Native fork historical match was not found")
    result = MatchEngine(DeterministicRng(entry.seed)).simulate(
        entry.input_context,
        log_anchor_hash=entry.log_anchor_hash,
        effective_match_health=entry.effective_health,
    )
    if result.model_dump(mode="json") != entry.result.model_dump(mode="json"):
        raise ValueError(
            "Native fork historical replay differs from actual MatchEngine"
        )
    return {
        "match_id": match_id,
        "fingerprint": getattr(
            entry, "fingerprint", canonical_hash(entry.model_dump(mode="json"))
        ),
        "winner_player_id": result.winner_player_id,
        "rally_count": len(result.rally_log.events),
        "exact_replay": True,
        "historical_owner_scope": "native_fork_original_or_target",
        "source_branch_id": getattr(
            entry, "branch_id", sources.opening.branch_id
        ),
    }


def native_fork_readiness(revision, draft, current, sources, *, run_id, branch_id):
    from beta_engine.domain.calendar.run_week_position import RunWeekPosition
    from beta_engine.domain.players.calendar_prospect_birth import build_calendar_prospect_birth_event
    from beta_engine.domain.run_packages import canonical_hash

    clock = sources.execution_calendar
    season = current.week.week == clock.weeks_per_year
    blockers = transition_blockers(current, season=season, calendar=clock)
    if draft.status != "clean":
        blockers.append("manual_save_required")
    target, due = None, []
    if current.week.ordinal + 1 < clock.weeks_per_year * clock.season_count:
        p = clock.position_at_ordinal(current.week.ordinal + 1)
        target = RunWeekPosition(
            calendar=clock, season_index=p.season_index, week=p.season_week
        )
        if sources.prospects:
            source = sources.prospects.for_week(target.ordinal)
            event = build_calendar_prospect_birth_event(
                predecessor=current.lifecycle,
                target=target,
                source=source,
                world_package_id=sources.world.world_package_id,
            )
            names = {
                r["prospect_id"]: r.get("display_name") or r["prospect_id"]
                for r in source.records
            }
            due = [
                {
                    "player_id": b.player_id,
                    "display_name": names[b.player_id],
                    "country_code": b.country_code,
                }
                for b in event.births
            ]
    body = {
        "schema_version": "native_tour_transition_readiness.v2",
        "run_id": run_id,
        "branch_id": branch_id,
        "saved_head_revision_id": revision.revision_id,
        "checkpoint_fingerprint": current.checkpoint_fingerprint,
        "tour_fingerprint": tour_fingerprint(current, draft.draft_version),
        "source_fingerprint": sources.prospects.for_week(
            target.ordinal
        ).fingerprint
        if sources.prospects and target
        else None,
        "health_fingerprint": current.health.fingerprint,
        "run_calendar": clock.to_metadata(),
        "completed_week": current.week.model_dump(mode="json"),
        "target_week": target.model_dump(mode="json") if target else None,
        "action": "season-transition" if season else "transition",
        "can_preview_transition": not blockers,
        "blockers": sorted(set(blockers)),
        "source_problems": [],
        "due": due,
        "due_count": len(due),
        "admitted_population_count": len(current.players)
        - len(sources.world.players),
        "current_scope": "native_competition",
        "target_scope": "native_competition",
        "post_birth_competition_supported": True,
        "source_epoch_changes_supported": False,
        "command_preview_required": True,
        "explicit_confirmation_required": True,
        "manual_save_required": True,
        "simulation_started": False,
    }
    body["readiness_fingerprint"] = canonical_hash(body)
    return body

