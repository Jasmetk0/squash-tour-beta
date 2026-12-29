"""Produce metadata for the existing sport-template-review.v1 planner.

Internal synthetic proposals only. The caller supplies a separate roster,
the exact compiler artifact, the proposed ranking policy and evidence bytes.
This module neither decides approvals nor applies ranking policy to a Run.
Packet planning, reference comparison and exception grouping remain in #2397.
"""
import re
from collections import Counter
from hashlib import sha256

from pydantic import Field

from beta_engine.domain.rankings.official import FrozenInput, OfficialRankingPolicy
from beta_engine.domain.run_packages import CanonicalPackageDocument, canonical_hash
from beta_engine.experiment_gen2.ordinary_template_package import (
    OPENING_SCHEDULE_REQUIRED, NativeTemplateInput, NativeTemplatePackage, inspect_native_ordinary_editions,
    verify_native_template_package,
)
from beta_engine.experiment_gen2.template_review_artifacts import ReviewDigests


class ReviewEdition(FrozenInput):
    id: str
    year: int


class ReviewScope(FrozenInput):
    id: str
    first_year: int
    last_year: int
    expected_editions: tuple[ReviewEdition, ...] = Field(min_length=1)


class ReviewException(FrozenInput):
    id: str
    change: bytes = Field(min_length=1)
    evidence: bytes = Field(min_length=1)

    def metadata(self, *, digests=None):
        def identify(data):
            return digests.raw(data) if digests is not None else sha256(data).hexdigest()

        return {"id": self.id, "change_sha256": identify(self.change), "evidence_sha256": identify(self.evidence)}


class EditionReview(FrozenInput):
    edition_id: str
    template_id: str
    template_version: str
    ranking: OfficialRankingPolicy
    evidence: bytes = Field(min_length=1)
    exceptions: tuple[ReviewException, ...]


def _reservation_rule(item):
    # The policy revision and the conditional rule are shared. Each nomination
    # and its evidence remain in the exact edition binding only.
    if item.main_offer is not None:
        plan = item.main_offer
        return {"reservation": {
            "method": plan.schema_version, "condition": plan.condition,
            "return": plan.otherwise.schema_version, "policy": plan.otherwise.policy.fingerprint,
        }}
    if item.main_release is not None:
        return {"reservation": {
            "method": item.main_release.schema_version, "policy": item.main_release.policy.fingerprint,
        }}
    return {}


def _nomination_rule(config):
    if not config:
        return None
    if "max_reserve_count" in config:
        return {key: config[key] for key in ("schema_version", "max_reserve_count")}
    return config["schema_version"]


def _entry_options(profile):
    rules = {}
    if profile.qualification_fill_policy:
        rules["qualification_fill_policy"] = profile.qualification_fill_policy
    if profile.joint_entry:
        rules["joint_entry"] = profile.joint_entry.schema_version
    if profile.main_close_declines:
        rules["main_close_declines"] = profile.main_close_declines.schema_version
    return rules


def _entry_policy(item: NativeTemplateInput, entity):
    # Event IDs, venues, actual nominees, seeds and absolute dates belong
    # to the individual binding. Rules governing admission belong to the group.
    payload = entity.payload
    return {
        "portfolio_schema": entity.entity_kind,
        **_reservation_rule(item),
        **_entry_options(item.profile),
        **({"portfolio_order_policy": payload["portfolio_order_policy"]} if "portfolio_order_policy" in payload else {}),
        "timing": item.components.timing_template.fingerprint,
        **({"phase_policy": item.phase_policy.fingerprint} if item.phase_policy else {}),
        "slots": payload["decision_slots_per_week"],
        "tuning": payload["tuning"],
        "perception": payload["perception"],
        "availability": payload.get("availability_policy"),
        "main_review": _nomination_rule(payload.get("reviewed_initial_main_wild_cards")),
        "q_review": _nomination_rule(payload.get("reviewed_initial_qualification_wild_cards")),
    }


def _award_rule(item, period):
    table = period if period else item.components.award_template.model_dump(mode="json")
    validity = item.profile.result_validity_weeks
    if validity is None:
        return table
    # Saved Draw and LL verification require the unmodified Official
    # policy digest. Award lifetime is independent of that policy.
    return {"award": canonical_hash(table), "result_validity_weeks": validity}


def _template(item: NativeTemplateInput, entity, review: EditionReview, digests: ReviewDigests, period):
    parts = item.components
    fmt = parts.format_template
    return {
        "id": review.template_id,
        "version": review.template_version,
        "template_sha256": digests.record({
            **parts.model_dump(mode="json"),
            **({"phase_policy": item.phase_policy.model_dump(mode="json")} if item.phase_policy else {}),
        }),
        "components": {
            "format": digests.record(fmt.model_dump(mode="json")),
            "award": digests.record(_award_rule(item, period)),
            "entry": digests.record(_entry_policy(item, entity)),
            "calendar": digests.record(item.source.schedule.calendar.to_metadata()),
            "compiler": digests.compiler,
            "ranking": digests.record(review.ranking.model_dump(mode="json")),
            "seeding": digests.record({
                "schema": fmt.schema_version, "main_seeds": fmt.main_seeds,
                "qualification_seed_policy": fmt.qualification_seed_policy,
                "qualification_seeds": fmt.qualification_seeds,
                **({"phase_policy": item.phase_policy.fingerprint} if item.phase_policy else {}),
            }),
        },
    }


def _binding(review, selected, digests):
    return {
        "edition_id": review.edition_id,
        "state": "review_candidate",
        "template_id": review.template_id,
        "template_version": review.template_version,
        "evidence_sha256": digests.raw(review.evidence),
        "binding_sha256": digests.record(selected),
        "exceptions": [e.metadata(digests=digests) for e in review.exceptions],
    }


def _main_year(item: NativeTemplateInput) -> int:
    return item.source.schedule.main[0].week.calendar_position.calendar_year


def _opening_requirement(result):
    """Report one priority per timing refusal. Raw positions remain available."""
    if OPENING_SCHEDULE_REQUIRED in result.blockers:
        return "prior_schedule"
    earlier = set(result.prestart_positions)
    if {"main_ranking_publication", "qualification_ranking_publication"} & earlier:
        return "historical_publication"
    if "main_open" in earlier:
        return "historical_main"
    if earlier == {"announcement"}:
        return "historical_notice"
    return "other_prestart" if earlier else None


def _covers_interval(scope, by_year):
    return (
        (min(by_year), max(by_year)) == (scope.first_year, scope.last_year)
        and len(by_year) == scope.last_year - scope.first_year + 1
    )


def _coverage_scope(scope):
    scope = ReviewScope.model_validate(scope.model_dump())
    expected = {item.id: item.year for item in scope.expected_editions}
    by_year = Counter(expected.values())
    if len(expected) != len(scope.expected_editions) or not _covers_interval(scope, by_year):
        raise ValueError("TEMPLATE_COVERAGE_SCOPE_MISMATCH")
    return expected, by_year


def _coverage_results(request, expected):
    if request is None:
        return ()
    for item in request.editions:
        if expected.get(item.source.edition_id) != _main_year(item):
            raise ValueError("TEMPLATE_COVERAGE_EDITION_MISMATCH")
    return inspect_native_ordinary_editions(request)


def native_ordinary_review_coverage(
    scope: ReviewScope, request: NativeTemplatePackage | None = None, *, include_opening: bool = False,
) -> tuple[dict, ...]:
    """Count ordinary compiler outcomes on a separately supplied exact roster.

    Supply only expected editions that still require a playable binding.
    Not-held classifications stay in the source inventory. The report
    includes no edition identifiers, historical values or review decisions.
    """
    expected, by_year = _coverage_scope(scope)
    selected, resolved = Counter(), Counter()
    blockers = {year: Counter() for year in by_year}
    prestart = {year: Counter() for year in by_year}
    opening = {year: Counter() for year in by_year}
    for result in _coverage_results(request, expected):
        year = expected[result.edition_id]
        selected[year] += 1
        if result.resolved_kind is not None:
            resolved[year] += 1
        blockers[year].update(result.blockers)
        prestart[year].update(result.prestart_positions)
        if include_opening and (need := _opening_requirement(result)):
            opening[year][need] += 1

    return tuple({
        "year": year,
        "expected": by_year[year],
        "unassigned": by_year[year] - selected[year],
        "compiled_individually": resolved[year],
        "compiler_blocked": selected[year] - resolved[year],
        "blocker_counts": dict(sorted(blockers[year].items())),
        "prestart_position_counts": dict(sorted(prestart[year].items())),
        **({"opening_requirement_counts": dict(sorted(opening[year].items()))} if include_opening else {}),
    } for year in sorted(by_year))


def _require_packet_id(value: str) -> None:
    # Match the sport-template-review.v1 planner without normalizing signed identifiers.
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,159}", value):
        raise ValueError("TEMPLATE_REVIEW_INVALID_ID")


def _require_packet_identity(scope, reviews, years):
    if not 1 <= scope.first_year <= scope.last_year <= 9999 or not _covers_interval(scope, set(years.values())):
        raise ValueError("TEMPLATE_REVIEW_SCOPE_MISMATCH")
    _require_packet_id(scope.id)
    for review in reviews:
        _require_packet_id(review.edition_id)
        _require_packet_id(review.template_id)
        _require_packet_id(review.template_version)
        # Exception IDs are local to a single edition, not to the shared template.
        ids = {exception.id for exception in review.exceptions}
        if len(ids) != len(review.exceptions):
            raise ValueError("TEMPLATE_REVIEW_DUPLICATE_EXCEPTION")
        for identifier in ids:
            _require_packet_id(identifier)


def _exact_reviews(scope, reviews, years):
    expected = {e.id: e.year for e in scope.expected_editions}
    index = {r.edition_id: r for r in reviews}
    if len(index) != len(reviews) or len(expected) != len(scope.expected_editions):
        raise ValueError("TEMPLATE_REVIEW_ROSTER_MISMATCH")
    if not index.keys() == expected.keys() == years.keys():
        raise ValueError("TEMPLATE_REVIEW_ROSTER_MISMATCH")
    if years != expected:
        raise ValueError("TEMPLATE_REVIEW_YEAR_MISMATCH")
    _require_packet_identity(scope, reviews, years)
    return index


def _review_payload(scope, proposals):
    templates, bindings = {}, []
    for template, binding in proposals:
        key = template["id"], template["version"]
        if templates.setdefault(key, template) != template:
            raise ValueError("TEMPLATE_REVIEW_VERSION_CONFLICT")
        bindings.append(binding)
    return {
        "scope": scope.model_dump(exclude={"expected_editions"}),
        "expected_editions": [row.model_dump() for row in scope.expected_editions],
        "templates": list(templates.values()), "bindings": bindings,
    }


def _entry_evidence(template, publication, period):
    return {
        "template": canonical_hash(template.model_dump(mode="json")),
        "publication": publication.model_dump(mode="json"), "period": period.model_dump(mode="json"),
    }


def _ranking_evidence(source, item, review):
    if source.ranking_timeline is None and source.entry_ranking is None:
        return {}
    publication = source.publication_for(item)
    evidence = {}
    if source.ranking_timeline is not None:
        if publication.ordinal >= 0 and source.ranking_timeline.at(publication) != review.ranking:
            raise ValueError("ENTRY_RANKING_PUBLICATION_MISMATCH")
        evidence["ranking_timeline"] = canonical_hash(source.ranking_timeline.model_dump(mode="json"))
    if source.entry_ranking is not None:
        period = source.entry_ranking.require_publication(publication, review.ranking)
        evidence["entry_ranking"] = _entry_evidence(source.entry_ranking, publication, period)
    return evidence


def native_template_review_input(
    request: NativeTemplatePackage, document: CanonicalPackageDocument, *,
    scope: ReviewScope, reviews: tuple[EditionReview, ...], compiler: bytes,
) -> dict:
    """Bind the entire resolved selection before passing metadata to the planner.

    Do not infer the independent reference roster or its years from the package.
    This entry point requires a complete synthetic scope. Incomplete historical
    slots stay in the planner's existing blocked and not-held inventory.
    """
    return _ordinary_review(request, document, scope, reviews, ReviewDigests(compiler))


def _ordinary_review(request, document, scope, reviews, digests):
    source = NativeTemplatePackage.model_validate_json(request.model_dump_json())
    if source.finals:
        raise ValueError("ORDINARY_TEMPLATE_REVIEW_REQUIRES_ORDINARY_ONLY")
    trusted = verify_native_template_package(source, document)
    scope = ReviewScope.model_validate(scope.model_dump())
    reviews = tuple(EditionReview.model_validate(r.model_dump()) for r in reviews)
    # This synthetic roster uses the first Main calendar year even when Q
    # or Entry occurs in the previous one.
    years = {item.source.edition_id: _main_year(item) for item in source.editions}
    by_id = _exact_reviews(scope, reviews, years)
    return _review_payload(scope, _ordinary_proposals(source, trusted, by_id, digests))


def _ordinary_proposals(source, trusted, by_id, digests):
    entities = {e.source_entity_id: e for e in trusted.entities}
    for item in source.editions:
        entity = entities[item.source.edition_id]
        review = by_id[item.source.edition_id]
        selected = {
            "schema": source.schema_version,
            "package_id": source.package_id, "revision": source.revision,
            "selection": item.model_dump(mode="json"),
            "resolved": entity.model_dump(mode="json"),
        }
        selected.update(_ranking_evidence(source, item, review))
        if source.award_periods:
            selected["award_period"] = source.period_for(item).model_dump(mode="json")
        template = _template(item, entity, review, digests, selected.get("award_period"))
        yield template, _binding(review, selected, digests)
