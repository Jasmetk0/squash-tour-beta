"""Audit only. Synthetic malformed receipts never execute a sporting operation."""
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from beta_engine.experiment_gen2.ordinary_template_publication import _require_entry_publication
from tests.api.test_gen2_ordinary_template_package import CLOCK, SMALL, _request, _selection, _source

pytestmark = pytest.mark.pr_critical


def _case():
    doc = compile_native_template_package(_request(_selection(_source(CLOCK, SMALL))))
    pilot = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope)
    spec, = pilot.editions
    rows = []
    for week in (3, 4, 5):
        for slot in (1, 2):
            key = portfolio.key(week, "decide", slot)
            decision = portfolio.PortfolioCommand(stage="decide", ordinal=slot)
            command = {
                "command_id": key, "action": "resolve-live-entry", "data": decision.model_dump(mode="json"),
            }
            rankings = {"other": "unrelated"}
            if week >= 4:
                rankings[spec.edition_id] = "actual"
            entry = {
                "portfolio": pilot.fingerprint, "stage": "decide", "week": week,
                "ordinal": slot, "rankings": rankings,
            }
            rows.append(SimpleNamespace(
                command_id=key, request={"explicit_confirmation": True, "command": command}, result={"entry": entry},
            ))
    runtime = SimpleNamespace(iter_history_receipts=lambda ids: reversed(rows))
    return runtime, pilot, spec, rows


def test_overlapping_decisions_do_not_claim_another_editions_ranking():
    runtime, pilot, spec, rows = _case()
    _require_entry_publication(runtime, pilot, spec, "actual")
    rows[0].result["entry"]["rankings"][spec.edition_id] = "actual"
    with pytest.raises(ValueError, match="PREMATURE_REFERENCE"):
        _require_entry_publication(runtime, pilot, spec, "actual")


@pytest.mark.parametrize("position", range(6))
def test_no_missing_main_or_qualification_decision(position):
    runtime, pilot, spec, rows = _case()
    rows.pop(position)
    with pytest.raises(ValueError, match="SLOT_MISSING"):
        _require_entry_publication(runtime, pilot, spec, "actual")


@pytest.mark.parametrize("kind", ["unconfirmed", "action", "request", "week", "slot", "duplicate", "ranking"])
def test_a_matching_cut_alone_does_not_prove_the_entry_history(kind):
    runtime, pilot, spec, rows = _case()
    record = rows[-1]
    command = record.request["command"]
    entry = record.result["entry"]
    if kind == "unconfirmed":
        record.request["explicit_confirmation"] = False
    elif kind == "action":
        command["action"] = "transition"
    elif kind == "request":
        command["data"]["ordinal"] = 1
    elif kind == "week":
        entry["week"] = 4
    elif kind == "slot":
        entry["ordinal"] = 1
    elif kind == "duplicate":
        rows.append(record)
    else:
        entry["rankings"][spec.edition_id] = "later"
    error = "PUBLICATION_MISMATCH" if kind == "ranking" else "SLOT_MISMATCH"
    with pytest.raises(ValueError, match=error):
        _require_entry_publication(runtime, pilot, spec, "actual")


@pytest.mark.parametrize("where,field,value", [
    ("data", "ordinal", True),
    ("data", "ordinal", 1.0),
    ("entry", "ordinal", True),
    ("entry", "ordinal", 1.0),
    ("entry", "week", 3.0),
    ("request", "command", None),
])
def test_saved_cut_rejects_mistyped_slot_values(where, field, value):
    runtime, pilot, spec, rows = _case()
    first = rows[0]
    target = {
        "entry": first.result["entry"], "request": first.request, "data": first.request["command"]["data"],
    }[where]
    original = target[field]
    target[field] = value
    with pytest.raises(ValueError, match="SLOT_MISMATCH"):
        _require_entry_publication(runtime, pilot, spec, "actual")
    target[field] = original
    _require_entry_publication(runtime, pilot, spec, "actual")


def _signed_slot(pilot, week, intent):
    command_id = portfolio.key(week, intent.stage, intent.ordinal, intent.edition_id)
    command = {
        "action": "resolve-live-entry", "command_id": command_id, "expected_saved_head": "before",
        "data": intent.model_dump(mode="json"),
    }
    entry = {"stage": intent.stage, "week": week, "ordinal": intent.ordinal, "portfolio": pilot.fingerprint}
    return SimpleNamespace(
        command_id=command_id, request={"command": command, "explicit_confirmation": True}, result={"entry": entry},
    )


def test_saved_schedule_requires_exact_boolean_confirmation_and_integer_position():
    runtime, pilot, spec, _ = _case()
    intent = portfolio.PortfolioCommand(stage="schedule", ordinal=1)
    signed = _signed_slot(pilot, pilot.schedule_week, intent)
    authority = portfolio.CalendarEditionAuthority(
        edition=portfolio._planned_edition(spec), created_command_id=signed.command_id, created_saved_head="before",
    )
    portfolio.verify_planned(runtime, pilot, authority, signed)
    for target, key, wrong in (
        (signed.request, "explicit_confirmation", 1),
        (signed.request["command"]["data"], "ordinal", True),
        (signed.result["entry"], "week", float(pilot.schedule_week)),
        (signed.result["entry"], "ordinal", True),
    ):
        original = target[key]
        target[key] = wrong
        with pytest.raises(portfolio.G2IntegrityError, match="owned signed Schedule"):
            portfolio.verify_planned(runtime, pilot, authority, signed)
        target[key] = original
    portfolio.verify_planned(runtime, pilot, authority, signed)


def test_wrong_draw_slot_is_rejected_before_publication_lookup(monkeypatch):
    from beta_engine.experiment_gen2.native_post_draw_repair_verify import (
        RepairVerificationRequest, _verify_initial_draw_provenance,
    )

    runtime, pilot, spec, _ = _case()
    intent = portfolio.PortfolioCommand(stage="draw", ordinal=1, edition_id=spec.edition_id)
    signed = _signed_slot(pilot, spec.draw_week.ordinal, intent)
    entry = signed.result["entry"]
    entry.update(edition_id=spec.edition_id, outcome="drawn", ranking="published")
    binding = SimpleNamespace(
        post_draw_revision_fingerprints=(), main_repair=None, saved_revision_id="before",
        draw_input=SimpleNamespace(ranking_snapshot_fingerprint="published"),
    )
    monkeypatch.setattr(portfolio, "_snapshot", lambda *a, **k: pytest.fail("unexpected ranking lookup"))
    for target, key, wrong in (
        (signed.request, "explicit_confirmation", "true"),
        (signed.request["command"]["data"], "ordinal", 1.0),
        (entry, "stage", "adopt-draw"),
        (entry, "week", spec.draw_week.ordinal - 1),
        (entry, "ordinal", True),
        (entry, "edition_id", "another"),
    ):
        original = target[key]
        target[key] = wrong
        with pytest.raises(portfolio.G2IntegrityError, match="signed owned plan"):
            portfolio.verify_draw(runtime, pilot, spec, binding, signed)
        with pytest.raises(portfolio.G2IntegrityError, match="initial signed Draw"):
            _verify_initial_draw_provenance(RepairVerificationRequest(runtime, pilot, spec, binding, signed))
        target[key] = original
