"""Private Saved-only adapter for initial Entry opportunity diagnostics.

Not a public Viewer endpoint and not a mandatory simulation step. The caller
must open the already authenticated independent Runtime for the desired Saved
head. No Draft operation, sporting choice or Save is performed here.
"""

from beta_engine.domain.tournaments.entry_field import TournamentEntryField
from beta_engine.domain.tournaments.entry_opportunity_diagnostics import (
    InitialEntryOpportunityReport,
    initial_entry_opportunity_report,
)
from beta_engine.experiment_gen2 import native_entry_portfolio, native_qmain
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text


def inspect_saved_initial_entry_opportunity(rt, edition_id: str) -> InitialEntryOpportunityReport:
    """Inspect one committed ordinary Portfolio Draw at a clean Saved head.

    Use the original signed receipt and canonical binding; don't reconstruct
    applications, WC candidates or eligibility from the current world state.
    Insufficient/uncommitted editions have no persisted initial field here.
    """
    if rt.pending or rt.state != rt.signed:
        raise ValueError("Entry opportunity inspection requires a clean Saved head")
    pilot = rt.native_qmain
    if not isinstance(pilot, native_entry_portfolio.EntryPortfolio):
        raise ValueError("Entry opportunity inspection requires an owned Entry Portfolio")
    spec = native_qmain.owned_edition(pilot, edition_id)
    if spec is None:
        raise ValueError("Unknown owned Portfolio Edition")
    command_id = native_entry_portfolio.key(spec.draw_week.ordinal, "draw", edition_id=edition_id)
    receipt = native_entry_portfolio.receipt(rt, command_id)
    if receipt is None:
        raise ValueError("No committed Draw receipt for this Edition at the Saved head")
    row = native_entry_portfolio._entry_from_receipt(receipt, pilot)
    if row.get("outcome") != "drawn":
        if row.get("outcome") == "insufficient_applications":
            raise ValueError("Insufficient applications: no frozen initial field in the Saved receipt")
        raise G2IntegrityError("Invalid Saved Portfolio Draw outcome")

    authority = rt.history_edition(edition_id)
    if authority is None or authority.canonical_binding is None:
        raise G2IntegrityError("Saved Portfolio Draw lacks its canonical binding")
    binding = authority.canonical_binding
    ranking = native_entry_portfolio._snapshot(rt, spec)
    publication = spec.dates()["ranking_publication_week"]
    native_entry_portfolio.verify_draw(
        rt, pilot, spec, binding, receipt,
        verified_rankings={publication.ordinal: ranking},
    )
    try:
        field = TournamentEntryField.model_validate_json(u_text(receipt.result["approved_field"]))
        return initial_entry_opportunity_report(
            ranking=ranking, field=field, draw_input=binding.draw_input,
        )
    except (ValueError, KeyError) as exc:
        raise G2IntegrityError("Saved initial Entry opportunity sources differ") from exc
