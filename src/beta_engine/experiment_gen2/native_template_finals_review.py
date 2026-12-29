"""Prepare ranked native Finals proposals for the existing sport template planner."""
from beta_engine.domain.run_packages import CanonicalPackageDocument, canonical_hash
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_finals_admission import eligible_sources
from beta_engine.experiment_gen2.ordinary_template_package import NativeTemplatePackage, verify_native_template_package
from beta_engine.experiment_gen2.ordinary_template_review import (
    EditionReview, ReviewScope, _binding, _entry_evidence, _exact_reviews,
    _main_year, _ordinary_proposals, _review_payload,
)
from beta_engine.experiment_gen2.template_review_artifacts import ReviewDigests


def _template(reservation, review, digests):
    payload = reservation.model_dump(mode="json")
    components = {
        "format": digests.record({k: payload[k] for k in (
            "schema_version", "group_count", "group_size", "advancing_per_group", "crossings",
            "group_best_of", "group_rules_default_best_of", "knockout_best_of",
        )}),
        "award": digests.record({k: payload[k] for k in ("group_win_points", "knockout_points", "validity_weeks")}),
        "entry": digests.record({
            "best_n": reservation.best_n,
            "eligible_categories": payload["eligible_categories"],
            "direct_places": len(reservation.direct_entry_event_ids),
            "announcement_lead": reservation.week.ordinal - reservation.announcement_week.ordinal,
            "cutoff_lead": reservation.week.ordinal - reservation.cutoff_week.ordinal,
            "portfolio_order_policy": reservation.portfolio_order_policy,
        }),
        "calendar": digests.record(reservation.week.calendar.to_metadata()),
        "compiler": digests.compiler,
        "ranking": digests.record(review.ranking.model_dump(mode="json")),
        "seeding": digests.record({k: payload[k] for k in ("seed_slots_per_group", "seed_placements")}),
    }
    return {
        "id": review.template_id, "version": review.template_version,
        "template_sha256": digests.record(components), "components": components,
    }


def native_finals_review_input(
    request: NativeTemplatePackage, document: CanonicalPackageDocument, *,
    scope: ReviewScope, reviews: tuple[EditionReview, ...], compiler: bytes,
) -> dict:
    """Bind the independently reviewed Finals roster to its native eligible feeders.

    The output is review metadata. It grants no approval and publishes no Race,
    rankings or Draw. Official and Race Best N remain separate fields.
    """
    return _review(request, document, scope, reviews, ReviewDigests(compiler), include_ordinary=False)


def native_mixed_template_review_input(
    request: NativeTemplatePackage, document: CanonicalPackageDocument, *,
    scope: ReviewScope, reviews: tuple[EditionReview, ...], compiler: bytes,
) -> dict:
    """Require one independent roster and one proposal per ordinary and Finals edition."""
    return _review(request, document, scope, reviews, ReviewDigests(compiler), include_ordinary=True)


def _review(request, document, scope, reviews, digests, *, include_ordinary):
    source = NativeTemplatePackage.model_validate_json(request.model_dump_json())
    if not source.finals:
        raise ValueError("FINALS_TEMPLATE_REVIEW_REQUIRES_FINALS")
    trusted = verify_native_template_package(source, document)
    scope = ReviewScope.model_validate(scope.model_dump())
    reviews = tuple(EditionReview.model_validate(r.model_dump()) for r in reviews)
    pilot = _read_edition_document(trusted.entities, source.calendar, trusted.explicit_scope)
    years = {spec.edition_id: spec.week.calendar_position.calendar_year for spec in pilot.all_finals}
    if include_ordinary:
        years.update({item.source.edition_id: _main_year(item) for item in source.editions})
    by_id = _exact_reviews(scope, reviews, years)
    proposals = list(_ordinary_proposals(source, trusted, by_id, digests)) if include_ordinary else []
    for spec, evidence in _finals_evidence(source, trusted, pilot):
        review = by_id[spec.edition_id]
        if source.ranking_timeline is not None:
            if source.ranking_timeline.at(spec.cutoff_week) != review.ranking:
                raise ValueError("FINALS_RANKING_CUTOFF_MISMATCH")
            evidence["ranking_timeline"] = canonical_hash(source.ranking_timeline.model_dump(mode="json"))
        proposals.append((_template(spec, review, digests), _binding(review, evidence, digests)))
    return _review_payload(scope, proposals)


def _feeder_evidence(source, item, resolved):
    evidence = {"selection": item.model_dump(mode="json"), "resolved": resolved.model_dump(mode="json")}
    if source.award_periods:
        evidence["award_period"] = source.period_for(item).model_dump(mode="json")
    if source.entry_ranking is not None:
        # Compilation checked this edition's own publication. The later
        # Official cutoff and the season Race may use different policies.
        publication = source.publication_for(item)
        period = source.entry_ranking.at_publication(publication)
        evidence["entry_ranking"] = _entry_evidence(source.entry_ranking, publication, period)
    return evidence


def _finals_evidence(source, trusted, pilot):
    entities = {e.source_entity_id: e for e in trusted.entities}
    authored = {item.source.edition_id: item for item in source.editions}
    for spec in pilot.all_finals:
        feeders = eligible_sources(pilot, spec=spec)
        yield spec, {
            "schema": source.schema_version,
            "package_id": source.package_id, "revision": source.revision,
            "reservation": entities[spec.edition_id].model_dump(mode="json"),
            "eligible_feeders": [
                _feeder_evidence(source, authored[e.edition_id], entities[e.edition_id])
                for e in feeders
            ],
        }
