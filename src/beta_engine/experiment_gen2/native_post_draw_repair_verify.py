"""Cryptographic provenance and chain verification for native L5 post-draw repairs."""
from __future__ import annotations

import json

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


def _is_edition_repair_receipt(rec, edition_id: str, stage: str) -> bool:
    entry = rec.result.get("entry")
    return (
        isinstance(entry, dict)
        and entry.get("stage") == stage
        and entry.get("edition_id") == edition_id
    )


def _collect_repair_receipts(rt, edition_id: str, stage: str):
    from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt
    from beta_engine.experiment_gen2.history_lookup import read_all

    rows = []
    digests = rt.closed["tour.receipts"].element_digests(rt.sink)
    for text in read_all(rt.sink, digests):
        rec = CalendarTourReceipt.model_validate_json(text)
        if _is_edition_repair_receipt(rec, edition_id, stage):
            rows.append(rec)
    rows.extend(
        rec for rec in rt.signed.receipts if _is_edition_repair_receipt(rec, edition_id, stage)
    )
    return rows


def _verify_draw_receipt_header(
    rt,
    pilot,
    spec,
    binding: NativeCanonicalDrawBinding,
    draw_receipt,
    *,
    command_id: str,
    verified_rankings,
    portfolio_fingerprint,
) -> None:
    from beta_engine.experiment_gen2.native_entry_portfolio import (
        PortfolioCommand,
        _entry_from_receipt,
        _snapshot,
    )

    row = _entry_from_receipt(draw_receipt, pilot, portfolio_fingerprint=portfolio_fingerprint)
    expected_data = PortfolioCommand(
        stage="draw", ordinal=1, edition_id=spec.edition_id
    ).model_dump(mode="json")
    command = draw_receipt.request.get("command", {})
    valid_command = (
        draw_receipt.command_id == command_id
        and bool(draw_receipt.request.get("explicit_confirmation"))
        and command.get("command_id") == command_id
        and command.get("action") == "resolve-live-entry"
        and command.get("data") == expected_data
        and command.get("edition_id") is None
        and command.get("expected_saved_head") == binding.saved_revision_id
    )
    expected_ranking = _snapshot(rt, spec, verified_rankings=verified_rankings).fingerprint
    valid_outcome = (
        row.get("outcome") == "drawn"
        and row.get("ranking") == binding.draw_input.ranking_snapshot_fingerprint
        and row.get("ranking") == expected_ranking
    )
    if not (valid_command and valid_outcome):
        raise G2IntegrityError("Repaired Portfolio Draw differs from its initial signed Draw")


def _verify_draw_wc_authorities(spec, binding, draw_receipt, field, command_id: str) -> None:
    from beta_engine.experiment_gen2.native_initial_wild_cards import (
        initial_qualification_wild_cards,
        initial_wild_cards,
        remaining_reviewed_reserves,
        verify_wc_reserve_evidence,
    )

    wild_cards = (
        initial_wild_cards(spec, field, command_id)
        if spec.initial_main_wild_cards is not None
        else None
    )
    q_wc = (
        initial_qualification_wild_cards(spec, field, command_id, wild_cards)
        if spec.initial_qualification_wild_cards is not None
        else None
    )
    if wild_cards is not None and (
        wild_cards.fingerprint != binding.draw_input.wild_card_authority_fingerprint
        or draw_receipt.result.get("initial_wild_card_authority")
        != wild_cards.model_dump(mode="json")
        or draw_receipt.result.get("initial_rwc_available_player_ids")
        != remaining_reviewed_reserves(field, wild_cards)
    ):
        raise ValueError("Initial WC authority differs")
    if q_wc is not None and (
        q_wc.fingerprint != binding.draw_input.qualification_wild_card_authority_fingerprint
        or draw_receipt.result.get("initial_qualification_wild_card_authority")
        != q_wc.model_dump(mode="json")
    ):
        raise ValueError("Initial Q-WC authority differs")
    verify_wc_reserve_evidence(draw_receipt.result, spec, field, wild_cards, q_wc)


def _verify_initial_draw_provenance(
    rt,
    pilot,
    spec,
    binding: NativeCanonicalDrawBinding,
    draw_receipt,
    *,
    verified_rankings,
    portfolio_fingerprint,
):
    from beta_engine.experiment_gen2.native_entry_portfolio import key

    command_id = key(spec.draw_week.ordinal, "draw", edition_id=spec.edition_id)
    _verify_draw_receipt_header(
        rt,
        pilot,
        spec,
        binding,
        draw_receipt,
        command_id=command_id,
        verified_rankings=verified_rankings,
        portfolio_fingerprint=portfolio_fingerprint,
    )
    try:
        field = TournamentEntryField.model_validate_json(
            u_text(draw_receipt.result["approved_field"])
        )
        initial_draw = TournamentDrawAuthority.model_validate_json(
            u_text(draw_receipt.result["draw"])
        )
        _verify_draw_wc_authorities(spec, binding, draw_receipt, field, command_id)
    except (ValueError, KeyError) as exc:
        raise G2IntegrityError(
            "Repaired Portfolio Draw lacks valid initial Draw provenance"
        ) from exc
    return field, initial_draw


def _verify_repair_step_header(
    rec,
    *,
    schema: str,
    edition_id: str,
    portfolio_fp: str,
    current_draw: TournamentDrawAuthority,
) -> dict:
    from beta_engine.experiment_gen2.native_post_draw_repair import (
        PortfolioPostDrawRepairCommand,
    )

    req_cmd = rec.request.get("command", {})
    intent = PortfolioPostDrawRepairCommand.model_validate_json(u_text(req_cmd.get("data")))
    payload = rec.result["post_draw_repair"]
    entry = rec.result["entry"]
    valid_req = (
        bool(rec.request.get("explicit_confirmation"))
        and req_cmd.get("action") == "resolve-live-entry"
        and req_cmd.get("edition_id") is None
        and intent.edition_id == edition_id
    )
    valid_payload = (
        entry.get("portfolio") == portfolio_fp
        and entry.get("outcome") == "repaired"
        and payload.get("schema_version") == schema
        and payload.get("edition_id") == edition_id
        and payload.get("predecessor_draw_fingerprint") == current_draw.fingerprint
    )
    if not (valid_req and valid_payload):
        raise ValueError("Post-draw repair receipt fails owner or chain verification")
    return payload


def _replay_repair_revisions(raw_revisions, *, owner, edition_id, field, current_draw):
    step_fps: list[str] = []
    last_input: TournamentDrawInputAuthority | None = None
    run_id = owner[0]
    for raw_rev in raw_revisions:
        rev = TournamentDrawRevision.model_validate_json(json.dumps(raw_rev))
        if (
            rev.run_id != run_id
            or (rev.run_id, rev.branch_id, rev.event_id)
            != (current_draw.run_id, current_draw.branch_id, edition_id)
            or rev.predecessor_draw_fingerprint != current_draw.fingerprint
            or rev.successor_field != field
        ):
            raise ValueError("Stored post-draw revision breaks predecessor/field lineage")
        current_draw = rev.successor_draw
        last_input = rev.successor_draw_input
        step_fps.append(rev.fingerprint)
    return current_draw, last_input, step_fps


def _verify_repair_step(rec, *, schema, owner, edition_id, portfolio_fp, field, current_draw):
    payload = _verify_repair_step_header(
        rec,
        schema=schema,
        edition_id=edition_id,
        portfolio_fp=portfolio_fp,
        current_draw=current_draw,
    )
    current_draw, last_input, step_fps = _replay_repair_revisions(
        payload["revisions"],
        owner=owner,
        edition_id=edition_id,
        field=field,
        current_draw=current_draw,
    )
    if (
        not step_fps
        or payload.get("revision_fingerprints") != step_fps
        or payload.get("successor_draw_fingerprint") != current_draw.fingerprint
    ):
        raise ValueError("Post-draw repair receipt fingerprint summary mismatch")
    return current_draw, last_input, step_fps, payload.get("adopted_source_plan_fingerprint")


def verify_repaired_draw(
    rt,
    pilot,
    spec,
    binding: NativeCanonicalDrawBinding,
    draw_receipt,
    *,
    verified_rankings=None,
    portfolio_fingerprint=None,
) -> None:
    """Authenticate an L5 Edition's post-draw revision chain from its initial Draw receipt."""
    from beta_engine.experiment_gen2.native_post_draw_repair import SCHEMA, STAGE

    field, current_draw = _verify_initial_draw_provenance(
        rt,
        pilot,
        spec,
        binding,
        draw_receipt,
        verified_rankings=verified_rankings,
        portfolio_fingerprint=portfolio_fingerprint,
    )
    repair_receipts = _collect_repair_receipts(rt, spec.edition_id, STAGE)
    if not repair_receipts:
        raise G2IntegrityError("Repaired Portfolio Draw lacks signed post-draw repair receipts")

    collected_fps: list[str] = []
    last_plan_fp: str | None = None
    last_input: TournamentDrawInputAuthority | None = None
    portfolio_fp = portfolio_fingerprint or pilot.fingerprint
    owner = (rt.run_id, rt.branch_id)
    try:
        for rec in repair_receipts:
            current_draw, last_input, step_fps, last_plan_fp = _verify_repair_step(
                rec,
                schema=SCHEMA,
                owner=owner,
                edition_id=spec.edition_id,
                portfolio_fp=portfolio_fp,
                field=field,
                current_draw=current_draw,
            )
            collected_fps.extend(step_fps)
    except (ValueError, KeyError) as exc:
        raise G2IntegrityError("Repaired Portfolio Draw revision chain failed verification") from exc

    if (
        tuple(collected_fps) != binding.post_draw_revision_fingerprints
        or last_input != binding.draw_input
        or last_plan_fp != binding.source_plan_fingerprint
    ):
        raise G2IntegrityError("Repaired Portfolio Draw differs from authenticated revision chain")
