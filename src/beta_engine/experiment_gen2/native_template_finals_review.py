"""Prepare ranked native Finals proposals for the existing sport template planner."""
from beta_engine.domain.run_packages import CanonicalPackageDocument, canonical_hash
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_finals_admission import eligible_sources
from beta_engine.experiment_gen2.ordinary_template_package import NativeTemplatePackage, verify_native_template_package
from beta_engine.experiment_gen2.ordinary_template_review import (
    EditionReview, ReviewScope, _binding, _compiler_fingerprint, _exact_reviews, _review_payload,
)


def _template(reservation, review, compiler_digest):
    payload = reservation.model_dump(mode="json")
    components = {
        "format": canonical_hash({k: payload[k] for k in (
            "schema_version", "group_count", "group_size", "advancing_per_group", "crossings",
            "group_best_of", "group_rules_default_best_of", "knockout_best_of",
        )}),
        "award": canonical_hash({k: payload[k] for k in ("group_win_points", "knockout_points", "validity_weeks")}),
        "entry": canonical_hash({
            "best_n": reservation.best_n,
            "eligible_categories": payload["eligible_categories"],
            "direct_places": len(reservation.direct_entry_event_ids),
            "announcement_lead": reservation.week.ordinal - reservation.announcement_week.ordinal,
            "cutoff_lead": reservation.week.ordinal - reservation.cutoff_week.ordinal,
            "portfolio_order_policy": reservation.portfolio_order_policy,
        }),
        "calendar": canonical_hash(reservation.week.calendar.to_metadata()),
        "compiler": compiler_digest,
        "ranking": canonical_hash(review.ranking.model_dump(mode="json")),
        "seeding": canonical_hash({k: payload[k] for k in ("seed_slots_per_group", "seed_placements")}),
    }
    return {
        "id": review.template_id, "version": review.template_version,
        "template_sha256": canonical_hash(components), "components": components,
    }


def native_finals_review_input(
    request: NativeTemplatePackage, document: CanonicalPackageDocument, *,
    scope: ReviewScope, reviews: tuple[EditionReview, ...], compiler: bytes,
) -> dict:
    """Bind the independently reviewed Finals roster to its native eligible feeders.

    The output is review metadata. It grants no approval and publishes no Race,
    rankings or Draw. Official and Race Best N remain separate fields.
    """
    digest = _compiler_fingerprint(compiler)
    source = NativeTemplatePackage.model_validate_json(request.model_dump_json())
    if not source.finals:
        raise ValueError("FINALS_TEMPLATE_REVIEW_REQUIRES_FINALS")
    trusted = verify_native_template_package(source, document)
    scope = ReviewScope.model_validate(scope.model_dump())
    reviews = tuple(EditionReview.model_validate(r.model_dump()) for r in reviews)
    pilot = _read_edition_document(trusted.entities, source.calendar, trusted.explicit_scope)
    years = {spec.edition_id: spec.week.calendar_position.calendar_year for spec in pilot.all_finals}
    by_id = _exact_reviews(scope, reviews, years)
    return _review_payload(scope, [
        (_template(spec, by_id[spec.edition_id], digest), _binding(by_id[spec.edition_id], evidence))
        for spec, evidence in _finals_evidence(source, trusted, pilot)
    ])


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
                {"selection": authored[e.edition_id].model_dump(mode="json"),
                 "resolved": entities[e.edition_id].model_dump(mode="json")}
                for e in feeders
            ],
        }
