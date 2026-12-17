"""Experimental native forecast over facts available from Saved public records only."""

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldCapacity
from beta_engine.domain.tournaments.entry_portfolio import EntryPortfolioResult
from beta_engine.domain.tournaments.public_entry_bounds import PublicEntryCut
from beta_engine.domain.tournaments.public_entry_forecast import (
    PUBLIC_BOUNDS_POLICY,
    EntryScenarioEstimate,
    compare_entry_options,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text


def _published_membership(result, edition_ids):
    """Keep only the same three per-application facts as public Entry lists.

    Passing the underlying signed application, its historic priority, or even
    its hidden evidence fingerprint to this policy would change its contract.
    """
    rows = {edition_id: [] for edition_id in edition_ids}
    for row in result.applications:
        if row.edition_id in rows and row.status in ("confirmed", "provisional"):
            rows[row.edition_id].append((row.player_id, row.origin, row.status))
    return {edition_id: tuple(sorted(membership)) for edition_id, membership in rows.items()}


def forecast_public_choices(rt, life, openings, ordinal, choices, policy):
    from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio

    if policy.schema_version != PUBLIC_BOUNDS_POLICY:
        raise G2IntegrityError("Public Entry bounded estimates require their exact owned policy")
    owner = (life.run_id, life.branch_id)
    position = (life.week.ordinal, ordinal)
    by_edition = {edition.edition_id: (edition, window) for edition, window in openings}
    history = {edition_id: [] for edition_id in by_edition}
    previous_position = position
    for _ in range(policy.observation_count):
        past = portfolio._previous(rt, rt.native_qmain, previous_position)
        if past is None:
            break
        prior = (past["week"], past["ordinal"])
        context = past.get("forecast")
        if (prior >= previous_position or not isinstance(context, dict) or context.get("policy") != PUBLIC_BOUNDS_POLICY
                or not isinstance(context.get("opening_ids"), list)):
            raise G2IntegrityError("Public Entry forecast requires an exact earlier public Saved slot")
        previous_position = prior
        result = EntryPortfolioResult.model_validate_json(u_text(past["portfolio_result"]))
        for event_id, membership in _published_membership(
                result, sorted(history.keys() & set(context["opening_ids"]))).items():
            source = canonical_hash([event_id, prior, membership])
            history[event_id].append((prior, source, membership))

    estimates, scope = {}, {}
    candidates = {}
    for preference in choices:
        candidates.setdefault(preference.edition_id, []).append(preference)
    for edition_id, (spec, window) in sorted(by_edition.items()):
        known = spec.dates()["ranking_publication_week"]
        week = known if known.ordinal <= life.week.ordinal else life.week
        published = rt.ranking_at(week.ordinal)
        if (published is None or (published.run_id, published.branch_id) != owner
                or (published.week.season_index, published.week.week) != (week.season_index, week.week)):
            raise G2IntegrityError("Public Entry forecast cannot substitute a missing Official ranking")
        ranks = {row.player_id: row.rank for row in published.rows}
        shape = spec.shape
        capacity = TournamentEntryFieldCapacity.for_main_entrant_count(
            main_entrant_count=shape.main_entrants, qualification_draw_size=shape.qualification_entrants,
            qualifier_spots=shape.qualifier_spots,
        )
        cuts = tuple(PublicEntryCut.build(
            direct_main_slots=capacity.direct_main_slots, qualification_slots=capacity.qualification_draw_size,
            official_ranks=ranks, applications=membership,
        ) for _, _, membership in history[edition_id])
        uncertain = 0
        for candidate in candidates.get(edition_id, ()):
            outcomes = tuple(cut.outcome(candidate.player_id, window) for cut in cuts)
            if None in outcomes:
                # Do not silently drop only the uncertain samples, which would
                # bias acceptance rates and expected sport contribution.
                outcomes = ()
                uncertain += 1
            estimates[candidate.key] = EntryScenarioEstimate(
                attempted=len(outcomes), main=outcomes.count("main"), qualification=outcomes.count("qualification"),
                main_points_floor=spec.point_table[shape.main_points_stages[-1]],
                qualification_points_floor=spec.point_table[shape.qualification_points_stages[-1]],
            )
        scope[edition_id] = {"public_ranking_fingerprint": canonical_hash([owner, week.ordinal, sorted(ranks.items())]),
                             "ranking_week": week.ordinal,
                             "prior_lists": [[list(prior), snapshot] for prior, snapshot, _ in history[edition_id]],
                             "unknown_candidate_count": uncertain}
    proof = {"policy": PUBLIC_BOUNDS_POLICY, "opening_ids": sorted(by_edition), "source": scope}
    return compare_entry_options(policy, choices, estimates), proof
