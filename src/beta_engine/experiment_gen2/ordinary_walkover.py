"""Read-only W/O proposal for an ordinary Main match in the nearest open slot."""
from dataclasses import dataclass
from typing import Literal

from pydantic import Field, model_validator

from beta_engine.application.calendar_tour_contracts import CalendarTourCommand
from beta_engine.application.native_canonical_ranked_awards import (
    ConfiguredNativeKnockoutResult, _configured_outcome, _native_result_rows,
)
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.configured_qmain import CROSS_SOURCE_SCHEMA
from beta_engine.domain.tournaments.native_canonical_knockout import native_progress, saved_ranked_point_table
from beta_engine.domain.tournaments.native_cross_week import expected_positions
from beta_engine.domain.tournaments.point_award_authority import TournamentPlayerPointAwardAuthority
from beta_engine.domain.tournaments.walkover_authority import TournamentWalkoverAuthority
from beta_engine.experiment_gen2.ordinary_replacement_window import played_cutoff
from beta_engine.experiment_gen2.ordinary_template_publication import verify_saved_template_draw


class RunWalkover(TournamentWalkoverAuthority):
    """Preserve v1 untouched. A calendar position carries the actual Run year length."""

    schema_version: Literal["tournament_walkover_authority.v2"]
    week: RunWeekPosition
    slot_number: int = Field(ge=1)
    saved_revision_id: str = Field(min_length=1)

    @model_validator(mode="after")
    def check_position(self):
        cutoff = self.replacement_cutoff_authority
        last = cutoff.played_matches[-1]
        if cutoff.draw_type != "main" or (last.week_ordinal, last.slot_ordinal) >= (self.week.ordinal, self.slot_number):
            raise ValueError("WO_MAIN_HISTORY_REQUIRED")
        if self.slot_id != f"w{self.week.ordinal+1}:slot{self.slot_number}":
            raise ValueError("WO_SLOT_MISMATCH")
        return self


@dataclass(frozen=True)
class WalkoverPreview:
    authority: RunWalkover
    outcome: ConfiguredNativeKnockoutResult | None = None
    awards: tuple[TournamentPlayerPointAwardAuthority, ...] = ()


def _unplayed_slot(rt, binding, match_id, revision):
    if not match_id or revision != rt.head_id:
        raise ValueError("WO_STALE_OR_UNSPECIFIED")
    command = CalendarTourCommand(
        action="next-match", data={"match_id": match_id}, command_id="wo-inspect-" + binding.fingerprint,
        expected_saved_head=revision, expected_checkpoint_fingerprint=rt.cp_fp,
        expected_tour_fingerprint=rt.tour_fingerprint, operator_label="Withdrawal review",
        audit_reason="Resolve the nearest frozen opponents without playing the match",
    )
    _, slot = rt._preview_slot(command)
    selected, = (m for m in slot.remaining if m.match_id == match_id)
    if selected.edition_id != binding.draw_input.event_id:
        raise ValueError("WO_EDITION_MISMATCH")
    return slot, tuple(p.player_id for p in selected.projections)


def _prior(rt, positions, week, number):
    ids = tuple(mid for mid, pos in positions.items() if (pos.week.ordinal, pos.slot) < (week.ordinal, number))
    try:
        records = tuple(m for i in range(0, len(ids), 64) for m in rt.match_details(ids[i:i+64]))
    except KeyError as exc:
        raise ValueError("WO_PRIOR_POSITION_MISMATCH") from exc
    if (len(records) != len(ids) or set(ids) != {m.match_id for m in records}
            or any(m.week != positions[m.match_id].week for m in records)):
        raise ValueError("WO_PRIOR_POSITION_MISMATCH")
    return records


def _check_frozen_position(schedule, position, slot):
    if position is None or type(slot.number) is not int:
        raise ValueError("WO_FROZEN_POSITION_MISMATCH")
    schedule.validate_runtime_calendar(slot.week.calendar)
    if (position.week.ordinal, position.slot) != (slot.week.ordinal, slot.number):
        raise ValueError("WO_FROZEN_POSITION_MISMATCH")


def _require_main_feeders(progress, match_id, players):
    ready = [m for m in progress.ready_matches if m.match_id == match_id]
    if len(ready) != 1 or ready[0].draw_type != "main" or ready[0].player_ids != players:
        raise ValueError("WO_REQUIRES_MAIN_FEEDERS")


def _main_cutoff(draw, withdrawn, positions, prior):
    main_ids = {n.node_id for n in draw.main.nodes}
    played = (m for m in prior if m.match_id in main_ids)
    cutoff = played_cutoff(draw, withdrawn, positions, played, "main")
    if cutoff.status != "walkover_required":
        raise ValueError("WO_CHECK_REPLACEMENTS_FIRST")
    return cutoff


def _resolve(rt, binding, draw, match_id, withdrawn, revision):
    plan = binding.plan(draw)
    if plan.source.schema_version != CROSS_SOURCE_SCHEMA:
        raise ValueError("WO_REQUIRES_ROUND_SCHEDULE")
    slot, players = _unplayed_slot(rt, binding, match_id, revision)
    if withdrawn not in players:
        raise ValueError("WO_NOT_A_PARTICIPANT")
    positions = expected_positions(binding, draw)
    _check_frozen_position(binding.schedule, positions.get(match_id), slot)
    prior = _prior(rt, positions, slot.week, slot.number)
    progress = native_progress(plan, prior)
    _require_main_feeders(progress, match_id, players)
    cutoff = _main_cutoff(draw, withdrawn, positions, prior)
    node, = (p for p in plan.topology.plans if p.match_id == match_id)
    opponent, = (pid for pid in players if pid != withdrawn)
    wo = RunWalkover(
        schema_version="tournament_walkover_authority.v2", run_id=draw.run_id, branch_id=draw.branch_id,
        week=slot.week, slot_number=slot.number, slot_id=f"w{slot.week.ordinal+1}:slot{slot.number}",
        slot_start_fingerprint=slot.snapshot_fingerprint, saved_revision_id=revision,
        group_id=node.group_id, event_id=draw.event_id, match_id=match_id,
        command_id="wo-" + slot.snapshot_fingerprint, draw_authority_fingerprint=draw.fingerprint,
        withdrawn_player_id=withdrawn, winner_player_id=opponent, resolved_player_ids=players,
        source_real_match_id=cutoff.played_matches[-1].match_id, participant_sources=node.participant_sources,
        replacement_cutoff_authority=cutoff,
    )
    return _outcome(plan, progress, prior, wo)


def _outcome(plan, progress, prior, wo):
    if wo.match_id != plan.topology.terminal_group_id:
        return WalkoverPreview(wo)
    event = plan.source.source_event
    actual = wo.week.calendar_position
    if (event.calendar_year, event.year_week) != (actual.calendar_year, actual.year_week):
        raise ValueError("WO_TERMINAL_WEEK_MISMATCH")
    accepted = {m.match_id: m for m in prior}
    if set(accepted) != {p.match_id for p in plan.topology.plans} - {wo.match_id}:
        raise ValueError("WO_INCOMPLETE_FINAL")
    table = saved_ranked_point_table(event, configured=True)
    draw = plan.source.draw
    rows = _native_result_rows(draw, accepted, progress, terminal_walkover=wo)
    result, awards = _configured_outcome(plan, draw, rows, plan.fingerprint, wo.week, table)
    return WalkoverPreview(wo, result, awards)


def preview_saved_walkover(runtime, request, observed, *, ranking_policy_sha256, revision, match_id, withdrawn):
    if runtime.pending or runtime.sink.pending or runtime.store.db.in_transaction:
        raise ValueError("WO_REQUIRES_CLEAN_HEAD")
    runtime._check_head()
    before = runtime.head_id, runtime.head_root
    verified = verify_saved_template_draw(runtime, request, observed, ranking_policy_sha256=ranking_policy_sha256)
    current = runtime.history_edition(verified.draw.event_id)
    if current is None or current.canonical_binding != observed or current.draw != verified.draw:
        raise ValueError("WO_SAVED_DRAW_MISMATCH")
    result = _resolve(runtime, observed, verified.draw, match_id, withdrawn, revision)
    runtime._check_head()
    if before != (runtime.head_id, runtime.head_root):
        raise ValueError("WO_SAVED_HEAD_CHANGED")
    return result
