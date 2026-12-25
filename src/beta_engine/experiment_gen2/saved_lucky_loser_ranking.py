"""Verify the frozen Draw and the publication selected for ordering eligible losers."""

from beta_engine.experiment_gen2 import native_phase_rankings, native_qmain
from beta_engine.experiment_gen2.native_entry_portfolio import PhasePortfolioEdition
from beta_engine.experiment_gen2.ordinary_template_publication import verify_saved_template_draw


def verify_saved_lucky_loser_ranking(runtime, request, observed, *, ranking_policy_sha256):
    """The policy digest authenticates Main admission. The signed package fixes the LL role.

    Return both proofs so a consumer need not revalidate the entire Draw twice.
    No eligibility, offer or vacancy follows from the ranking alone.
    """
    verified = verify_saved_template_draw(
        runtime, request, observed, ranking_policy_sha256=ranking_policy_sha256,
    )
    inputs = observed.draw_input
    pilot = runtime.native_qmain
    spec = native_qmain.owned_edition(pilot, inputs.event_id)
    if isinstance(spec, PhasePortfolioEdition):
        pubs = native_phase_rankings.for_draw(runtime, pilot, spec, inputs.committed_by_command_id, pilot.fingerprint)
        return verified, pubs.lucky_loser_publication(inputs)
    if inputs.tournament_ranking_authority_fingerprint != verified.publication.fingerprint:
        raise ValueError("LL_EXPLICIT_RANKING_ROLE_REQUIRED")
    return verified, verified.publication
