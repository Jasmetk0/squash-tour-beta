"""Reconstruct forecasts exclusively from immutable prior Saved publications."""

from beta_engine.application.native_entry_validation import NativeEntryResolution
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryApplication,
    TournamentEntryFieldCapacity,
)
from beta_engine.domain.tournaments.entry_portfolio import EntryPortfolioResult
from beta_engine.domain.tournaments.public_entry_forecast import (
    compare_entry_options,
    estimate_entries,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text


def forecast_choices(rt, life, openings, ordinal, choices, policy):
    from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio

    position = (life.week.ordinal, ordinal)
    by_edition = {edition.edition_id: (edition, window) for edition, window in openings}
    history = {edition_id: [] for edition_id in by_edition}
    previous_position = position
    # Owner-configured bounded global lookback. Missing observed lists stay unknown.
    for _ in range(policy.observation_count):
        past = portfolio._previous(rt, rt.native_qmain, previous_position)
        if past is None:
            break
        previous_position = (past["week"], past["ordinal"])
        if previous_position >= position:
            raise G2IntegrityError("Forecast can only consume prior Saved Entry publications")
        context = past.get("forecast")
        if not context:
            raise G2IntegrityError("Forecast decision is missing its owned prior forecast publication")
        old = EntryPortfolioResult.model_validate_json(u_text(past["portfolio_result"]))
        for event_id in sorted(history.keys() & set(context["opening_ids"])):
            applications = tuple(app for app in old.applications
                                 if app.edition_id == event_id and app.status != "withdrawn")
            history[event_id].append((previous_position,
                                      canonical_hash(old.model_dump(mode="json")), applications))

    origin_positions = sorted({position} | {app.origin_position for observations in history.values()
                                             for _, _, rows in observations for app in rows})
    order = {origin: index for index, origin in enumerate(origin_positions, 1)}
    tokens = {person.player_id: person.tie_break_token for person in life.players}
    origins = {}

    def evidence(application):
        origin = application.origin_position
        if origin not in origins:
            key = portfolio.key(origin[0], "decide", origin[1])
            entry = portfolio._entry(rt, rt.native_qmain, key)
            signed = NativeEntryResolution.model_validate_json(u_text(entry["resolution"]))
            batch = signed.to_validated_entry_slot().to_submission_batch()
            origins[origin] = {(row.event_id, row.player_id, row.entry_window): row
                               for row in batch.submissions} if batch else {}
        row = origins[origin].get((application.edition_id, application.player_id, application.origin))
        if row is None:
            raise G2IntegrityError("Forecast application lacks the prior published entry's signed origin")
        return row.to_entry_field_application().model_copy(update={"decision_slot_ordinal": order[origin]})

    estimates, scope = {}, {}
    candidates = {}
    for preference in choices:
        candidates.setdefault(preference.edition_id, []).append(preference)
    for edition_id, (spec, window) in sorted(by_edition.items()):
        known = spec.dates()["ranking_publication_week"]
        week = known if known.ordinal <= life.week.ordinal else life.week
        published = rt.ranking_at(week.ordinal)
        if published is None or (published.week.season_index, published.week.week) != (week.season_index, week.week):
            raise G2IntegrityError("Forecast cannot substitute a missing Official ranking")
        ranking = TournamentRankingSnapshotAuthority(
            schema_version="tournament_ranking_snapshot_authority.v2",
            run_id=life.run_id, branch_id=life.branch_id, event_id=edition_id,
            ranking_week=week, ranking_snapshot=published, adopted_by_command_id="forecast-only",
        )
        scope[edition_id] = {"ranking_fingerprint": published.fingerprint, "ranking_week": week.ordinal,
                             "prior_lists": [[list(prior), snapshot] for prior, snapshot, _ in history[edition_id]]}
        scenarios = tuple(tuple(evidence(app) for app in rows) for _, _, rows in history[edition_id])
        shape = spec.shape
        capacity = TournamentEntryFieldCapacity.for_main_entrant_count(
            main_entrant_count=shape.main_entrants, qualification_draw_size=shape.qualification_entrants,
            qualifier_spots=shape.qualifier_spots,
        )
        choices_for_edition = candidates.get(edition_id, ())
        applicants = tuple(TournamentEntryApplication(
            application_id="forecast:" + canonical_hash([edition_id, choice.player_id, position]),
            run_id=life.run_id, branch_id=life.branch_id, event_id=edition_id, player_id=choice.player_id,
            entry_window=window, decision_slot_ordinal=order[position], nr_tie_break_token=tokens[choice.player_id],
        ) for choice in choices_for_edition)
        projected = estimate_entries(
            ranking=ranking, scenarios=scenarios, applicants=applicants, capacity=capacity,
            main_points_floor=spec.point_table[shape.main_points_stages[-1]],
            qualification_points_floor=spec.point_table[shape.qualification_points_stages[-1]],
        )
        estimates.update((choice.key, value) for choice, value in zip(choices_for_edition, projected, strict=True))
    proof = {"policy": policy.schema_version, "opening_ids": sorted(by_edition), "source": scope}
    return compare_entry_options(policy, choices, estimates), proof
