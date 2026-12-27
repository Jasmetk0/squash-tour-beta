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
