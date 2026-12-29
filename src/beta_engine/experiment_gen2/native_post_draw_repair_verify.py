"""Cryptographic provenance and chain verification for native L5 post-draw repairs."""
from __future__ import annotations

import itertools
import json
import re
from contextlib import closing
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from beta_engine.application.calendar_tour_contracts import CalendarTourCommand, CalendarTourCommit
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthority,
)
from beta_engine.domain.tournaments.draw_revision_authority import (
    TournamentDrawRevision,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryField
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalDrawBinding,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text


@dataclass(frozen=True, slots=True)
class RepairVerificationRequest:
    rt: Any
    pilot: Any
    spec: Any
    binding: NativeCanonicalDrawBinding
    draw_receipt: Any
    verified_rankings: Any = None
    portfolio_fingerprint: str | None = None


@dataclass(frozen=True, slots=True)
class _ChainContext:
    schema: str
    run_id: str
    edition_id: str
    portfolio_fp: str
    field: TournamentEntryField


def _is_edition_repair_receipt(rec, edition_id: str, stage: str) -> bool:
    entry = rec.result.get("entry")
    if not isinstance(entry, dict):
        return False
    return entry.get("stage") == stage and entry.get("edition_id") == edition_id


def _is_week_transition(rec) -> bool:
    command = rec.request.get("command")
    return isinstance(command, dict) and command.get("action") in ("transition", "season-transition")


def _require_ordered_repair_week(rec, week: int | None) -> None:
    saved = rec.result["entry"].get("week")
    if type(saved) is not int or saved != week:
        raise G2IntegrityError("Post-draw repair week differs from signed receipt order")


def _ordered_repairs(receipts, ctx: RepairVerificationRequest, stage: str) -> list:
    """Anchor once at the signed Draw and count transitions through the Saved week."""
    repairs = []
    week = None
    for rec in receipts:
        if rec.command_id == ctx.draw_receipt.command_id:
            if week is not None:
                raise G2IntegrityError("Duplicate initial Draw in repair history")
            week = ctx.spec.draw_week.ordinal
        elif _is_edition_repair_receipt(rec, ctx.spec.edition_id, stage):
            _require_ordered_repair_week(rec, week)
            repairs.append(rec)
        elif week is not None and _is_week_transition(rec):
            week += 1
    if week != ctx.rt.signed.week.ordinal:
        raise G2IntegrityError("Post-draw transition history does not reach the Saved week")
    return repairs


def _collect_repair_receipts(ctx: RepairVerificationRequest, stage: str) -> list:
    from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt
    from beta_engine.experiment_gen2.history_lookup import read_all

    rt = ctx.rt
    digests = rt.closed["tour.receipts"].element_digests(rt.sink)
    with closing(read_all(rt.sink, digests)) as texts:
        archived = (CalendarTourReceipt.model_validate_json(text) for text in texts)
        return _ordered_repairs(itertools.chain(archived, rt.signed.receipts), ctx, stage)


def _matches_initial_draw(ctx: RepairVerificationRequest, command_id: str) -> bool:
    from beta_engine.experiment_gen2.native_entry_portfolio import (
        PortfolioCommand, _entry_from_receipt, _snapshot, confirmed_slot_command, matches_slot_position,
    )

    intent = PortfolioCommand(stage="draw", ordinal=1, edition_id=ctx.spec.edition_id)
    command = confirmed_slot_command(ctx.draw_receipt, command_id, intent)
    if command is None or command.get("expected_saved_head") != ctx.binding.saved_revision_id:
        return False
    row = _entry_from_receipt(
        ctx.draw_receipt, ctx.pilot, portfolio_fingerprint=ctx.portfolio_fingerprint
    )
    if (not matches_slot_position(row, ctx.spec.draw_week.ordinal, intent)
            or row.get("edition_id") != ctx.spec.edition_id):
        return False
    expected_ranking = _snapshot(
        ctx.rt, ctx.spec, verified_rankings=ctx.verified_rankings
    ).fingerprint
    actual = (row.get("outcome"), row.get("ranking"), ctx.binding.draw_input.ranking_snapshot_fingerprint)
    return actual == ("drawn", expected_ranking, expected_ranking)


def _verify_main_wc_authority(ctx: RepairVerificationRequest, field, command_id: str):
    from beta_engine.experiment_gen2.native_initial_wild_cards import (
        initial_wild_cards,
        remaining_reviewed_reserves,
    )

    if ctx.spec.initial_main_wild_cards is None:
        return None
    wild_cards = initial_wild_cards(ctx.spec, field, command_id)
    actual = (
        wild_cards.fingerprint,
        ctx.draw_receipt.result.get("initial_wild_card_authority"),
        ctx.draw_receipt.result.get("initial_rwc_available_player_ids"),
    )
    expected = (
        ctx.binding.draw_input.wild_card_authority_fingerprint,
        wild_cards.model_dump(mode="json"),
        remaining_reviewed_reserves(field, wild_cards),
    )
    if actual != expected:
        raise ValueError("Initial WC authority differs")
    return wild_cards


def _verify_q_wc_authority(ctx: RepairVerificationRequest, field, wild_cards, command_id: str):
    from beta_engine.experiment_gen2.native_initial_wild_cards import (
        initial_qualification_wild_cards,
    )

    if ctx.spec.initial_qualification_wild_cards is None:
        return None
    q_wc = initial_qualification_wild_cards(ctx.spec, field, command_id, wild_cards)
    actual = (
        q_wc.fingerprint,
        ctx.draw_receipt.result.get("initial_qualification_wild_card_authority"),
    )
    expected = (
        ctx.binding.draw_input.qualification_wild_card_authority_fingerprint,
        q_wc.model_dump(mode="json"),
    )
    if actual != expected:
        raise ValueError("Initial Q-WC authority differs")
    return q_wc


def _verify_initial_draw_provenance(ctx: RepairVerificationRequest):
    from beta_engine.experiment_gen2.native_entry_portfolio import key
    from beta_engine.experiment_gen2.native_initial_wild_cards import (
        verify_wc_reserve_evidence,
    )

    command_id = key(ctx.spec.draw_week.ordinal, "draw", edition_id=ctx.spec.edition_id)
    if not _matches_initial_draw(ctx, command_id):
        raise G2IntegrityError("Repaired Portfolio Draw differs from its initial signed Draw")
    try:
        field = TournamentEntryField.model_validate_json(
            u_text(ctx.draw_receipt.result["approved_field"])
        )
        initial_draw = TournamentDrawAuthority.model_validate_json(
            u_text(ctx.draw_receipt.result["draw"])
        )
        wild_cards = _verify_main_wc_authority(ctx, field, command_id)
        q_wc = _verify_q_wc_authority(ctx, field, wild_cards, command_id)
        verify_wc_reserve_evidence(ctx.draw_receipt.result, ctx.spec, field, wild_cards, q_wc)
    except (ValueError, KeyError) as exc:
        raise G2IntegrityError(
            "Repaired Portfolio Draw lacks valid initial Draw provenance"
        ) from exc
    return field, initial_draw


def _confirmed_repair_command(request: dict) -> CalendarTourCommand:
    if request.get("explicit_confirmation") is not True:
        raise ValueError("Post-draw repair requires explicit confirmation")
    try:
        confirmation = CalendarTourCommit.model_validate(request)
    except ValidationError as exc:
        raise ValueError("Post-draw repair requires a complete confirmation") from exc
    command = confirmation.command
    # A repair requires a Saved Tour. Replay binds these hashes to its pre-command state.
    if (re.fullmatch(r"[0-9a-f]{64}", command.expected_tour_fingerprint or "") is None
            or not confirmation.matches_request(request)):
        raise ValueError("Post-draw repair requires a complete confirmation")
    return command


def _verify_repair_step_header(
    rec, chain: _ChainContext, current_draw: TournamentDrawAuthority, sequence: int
):
    from beta_engine.experiment_gen2.native_post_draw_repair import (
        PortfolioPostDrawRepairCommand,
    )

    command = _confirmed_repair_command(rec.request)
    intent = PortfolioPostDrawRepairCommand.model_validate_json(u_text(command.data))
    payload = rec.result["post_draw_repair"]
    entry = rec.result["entry"]
    if not isinstance(payload, dict) or not isinstance(entry, dict):
        raise ValueError("Post-draw repair requires signed result data")
    _verify_repair_summary(rec, command, intent, entry, payload, sequence)
    actual = (
        command.action,
        command.edition_id,
        intent.edition_id,
        entry.get("portfolio"),
        entry.get("outcome"),
        payload.get("schema_version"),
        payload.get("edition_id"),
        payload.get("predecessor_draw_fingerprint"),
    )
    expected = (
        "resolve-live-entry",
        None,
        chain.edition_id,
        chain.portfolio_fp,
        "repaired",
        chain.schema,
        chain.edition_id,
        current_draw.fingerprint,
    )
    if actual != expected:
        raise ValueError("Post-draw repair receipt fails owner or chain verification")
    return intent, payload


def _verify_repair_summary(rec, command, intent, entry, payload, sequence):
    if (command.command_id != rec.command_id or rec.result.get("command_id") != rec.command_id
            or rec.result.get("action") != command.action or rec.result.get("manual_save_required") is not True):
        raise ValueError("Post-draw repair command identity mismatch")
    if (type(entry.get("ordinal")) is not int or entry["ordinal"] != sequence
            or entry.get("stage") != intent.stage or entry.get("edition_id") != intent.edition_id
            or entry.get("withdrawn_player_id") != intent.withdrawn_player_id
            or entry.get("reason_category") != intent.reason_category):
        raise ValueError("Post-draw repair slot or withdrawal mismatch")
    plan = payload.get("adopted_source_plan_fingerprint")
    if (not plan or rec.result.get("adopted_source_plan_fingerprint") != plan
            or entry.get("revision_fingerprints") != payload.get("revision_fingerprints")):
        raise ValueError("Post-draw repair result differs from the signed summary")


def _verify_single_revision(
    raw_rev: dict, chain: _ChainContext, current_draw: TournamentDrawAuthority
) -> TournamentDrawRevision:
    rev = TournamentDrawRevision.model_validate_json(json.dumps(raw_rev))
    owner_match = (
        current_draw.run_id == chain.run_id
        and (rev.run_id, rev.branch_id, rev.event_id)
        == (chain.run_id, current_draw.branch_id, chain.edition_id)
    )
    lineage_match = (
        rev.predecessor_draw_fingerprint == current_draw.fingerprint
        and rev.successor_field == chain.field
    )
    if not owner_match or not lineage_match:
        raise ValueError("Stored post-draw revision breaks predecessor/field lineage")
    return rev


def _check_revision_command(revision, command_id, intent, sequence, offset):
    expected_id = command_id if offset == 0 else f"{command_id}:ll-fill"
    withdrawn = (intent.withdrawn_player_id,) if offset == 0 else ()
    if (revision.sequence != sequence + offset or revision.command_id != expected_id
            or revision.withdrawn_player_ids != withdrawn
            or revision.main_process_window_ordinal != intent.main_process_window_ordinal):
        raise ValueError("Post-draw revision differs from the withdrawal command")
    # The producer records Q and redraw parameters only if it used them.
    q_window = revision.qualification_process_window_ordinal
    if q_window is not None and q_window != intent.qualification_process_window_ordinal:
        raise ValueError("Post-draw qualification window differs from the withdrawal command")
    if revision.repair_draw_seed is not None and revision.repair_draw_seed != intent.repair_draw_seed:
        raise ValueError("Post-draw seed differs from the withdrawal command")


def _complete_repair(kinds):
    if len(kinds) == 1:
        return kinds[0] not in ("lucky_loser_vacancy", "lucky_loser_fill")
    return kinds == ["lucky_loser_vacancy", "lucky_loser_fill"]


def _verify_repair_step(rec, chain: _ChainContext, current_draw: TournamentDrawAuthority, sequence: int):
    intent, payload = _verify_repair_step_header(rec, chain, current_draw, sequence)
    raw = payload["revisions"]
    if not isinstance(raw, list) or len(raw) not in (1, 2):
        raise ValueError("Invalid number of post-draw revisions")
    step_fps: list[str] = []
    kinds = []
    last_input: TournamentDrawInputAuthority | None = None
    for offset, raw_rev in enumerate(raw):
        rev = _verify_single_revision(raw_rev, chain, current_draw)
        _check_revision_command(rev, rec.command_id, intent, sequence, offset)
        kinds.append(rev.repair_kind)
        current_draw = rev.successor_draw
        last_input = rev.successor_draw_input
        step_fps.append(rev.fingerprint)
    summary_ok = (
        rec.result["entry"].get("repair_kinds") == kinds
        and _complete_repair(kinds)
        and payload.get("revision_fingerprints") == step_fps
        and payload.get("successor_draw_fingerprint") == current_draw.fingerprint
        and u_text(rec.result.get("draw")) == u_text(current_draw.model_dump(mode="json"))
    )
    if not summary_ok:
        raise ValueError("Post-draw repair receipt fingerprint summary mismatch")
    return current_draw, last_input, step_fps, payload.get("adopted_source_plan_fingerprint")


def _replay_repair_receipts(receipts, chain: _ChainContext, initial_draw: TournamentDrawAuthority):
    collected_fps: list[str] = []
    current_draw = initial_draw
    last_plan_fp: str | None = None
    last_input: TournamentDrawInputAuthority | None = None
    try:
        for rec in receipts:
            current_draw, last_input, step_fps, last_plan_fp = _verify_repair_step(
                rec, chain, current_draw, len(collected_fps) + 1
            )
            collected_fps.extend(step_fps)
    except (ValueError, KeyError) as exc:
        raise G2IntegrityError("Repaired Portfolio Draw revision chain failed verification") from exc
    return tuple(collected_fps), last_input, last_plan_fp


def verify_repaired_draw(request: RepairVerificationRequest) -> None:
    """Authenticate an L5 Edition's post-draw revision chain from its initial Draw receipt."""
    from beta_engine.experiment_gen2.native_post_draw_repair import SCHEMA, STAGE

    field, initial_draw = _verify_initial_draw_provenance(request)
    repair_receipts = _collect_repair_receipts(request, STAGE)
    if not repair_receipts:
        raise G2IntegrityError("Repaired Portfolio Draw lacks signed post-draw repair receipts")

    chain = _ChainContext(
        schema=SCHEMA,
        run_id=request.rt.run_id,
        edition_id=request.spec.edition_id,
        portfolio_fp=request.portfolio_fingerprint or request.pilot.fingerprint,
        field=field,
    )
    collected_fps, last_input, last_plan_fp = _replay_repair_receipts(
        repair_receipts, chain, initial_draw
    )
    expected = (
        request.binding.post_draw_revision_fingerprints,
        request.binding.draw_input,
        request.binding.source_plan_fingerprint,
    )
    if (collected_fps, last_input, last_plan_fp) != expected:
        raise G2IntegrityError("Repaired Portfolio Draw differs from authenticated revision chain")
