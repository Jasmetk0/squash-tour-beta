"""Cryptographic provenance and chain verification for native L5 post-draw repairs."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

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


def _collect_repair_receipts(rt, edition_id: str, stage: str) -> list:
    from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt
    from beta_engine.experiment_gen2.history_lookup import read_all

    digests = rt.closed["tour.receipts"].element_digests(rt.sink)
    closed = [
        rec
        for text in read_all(rt.sink, digests)
        if _is_edition_repair_receipt(
            rec := CalendarTourReceipt.model_validate_json(text), edition_id, stage
        )
    ]
    active = [
        rec
        for rec in rt.signed.receipts
        if _is_edition_repair_receipt(rec, edition_id, stage)
    ]
    return closed + active


def _matches_draw_command(ctx: RepairVerificationRequest, command_id: str) -> bool:
    from beta_engine.experiment_gen2.native_entry_portfolio import PortfolioCommand

    expected_data = PortfolioCommand(
        stage="draw", ordinal=1, edition_id=ctx.spec.edition_id
    ).model_dump(mode="json")
    command = ctx.draw_receipt.request.get("command", {})
    actual = (
        ctx.draw_receipt.command_id,
        bool(ctx.draw_receipt.request.get("explicit_confirmation")),
        command.get("command_id"),
        command.get("action"),
        command.get("data"),
        command.get("edition_id"),
        command.get("expected_saved_head"),
    )
    expected = (
        command_id,
        True,
        command_id,
        "resolve-live-entry",
        expected_data,
        None,
        ctx.binding.saved_revision_id,
    )
    return actual == expected


def _matches_draw_outcome(ctx: RepairVerificationRequest) -> bool:
    from beta_engine.experiment_gen2.native_entry_portfolio import (
        _entry_from_receipt,
        _snapshot,
    )

    row = _entry_from_receipt(
        ctx.draw_receipt, ctx.pilot, portfolio_fingerprint=ctx.portfolio_fingerprint
    )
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
    if not _matches_draw_command(ctx, command_id) or not _matches_draw_outcome(ctx):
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


def _verify_repair_step_header(
    rec, chain: _ChainContext, current_draw: TournamentDrawAuthority
) -> dict:
    from beta_engine.experiment_gen2.native_post_draw_repair import (
        PortfolioPostDrawRepairCommand,
    )

    req_cmd = rec.request.get("command", {})
    intent = PortfolioPostDrawRepairCommand.model_validate_json(u_text(req_cmd.get("data")))
    payload = rec.result["post_draw_repair"]
    entry = rec.result["entry"]
    actual = (
        bool(rec.request.get("explicit_confirmation")),
        req_cmd.get("action"),
        req_cmd.get("edition_id"),
        intent.edition_id,
        entry.get("portfolio"),
        entry.get("outcome"),
        payload.get("schema_version"),
        payload.get("edition_id"),
        payload.get("predecessor_draw_fingerprint"),
    )
    expected = (
        True,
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
    return payload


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


def _verify_repair_step(rec, chain: _ChainContext, current_draw: TournamentDrawAuthority):
    payload = _verify_repair_step_header(rec, chain, current_draw)
    step_fps: list[str] = []
    last_input: TournamentDrawInputAuthority | None = None
    for raw_rev in payload["revisions"]:
        rev = _verify_single_revision(raw_rev, chain, current_draw)
        current_draw = rev.successor_draw
        last_input = rev.successor_draw_input
        step_fps.append(rev.fingerprint)
    summary_ok = (
        bool(step_fps)
        and payload.get("revision_fingerprints") == step_fps
        and payload.get("successor_draw_fingerprint") == current_draw.fingerprint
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
                rec, chain, current_draw
            )
            collected_fps.extend(step_fps)
    except (ValueError, KeyError) as exc:
        raise G2IntegrityError("Repaired Portfolio Draw revision chain failed verification") from exc
    return tuple(collected_fps), last_input, last_plan_fp


def verify_repaired_draw(request: RepairVerificationRequest) -> None:
    """Authenticate an L5 Edition's post-draw revision chain from its initial Draw receipt."""
    from beta_engine.experiment_gen2.native_post_draw_repair import SCHEMA, STAGE

    field, initial_draw = _verify_initial_draw_provenance(request)
    repair_receipts = _collect_repair_receipts(request.rt, request.spec.edition_id, STAGE)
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
