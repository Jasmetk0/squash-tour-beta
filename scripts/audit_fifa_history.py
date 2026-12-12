"""Audit FIFA Earth source chronology without converting review flags into ratings."""
from __future__ import annotations

import json
from collections import Counter
from itertools import groupby
from pathlib import Path

from beta_engine.application.earth_package_builder import (
    EarthResearchBundle,
    audit_earth_research,
    load_earth_research_bundle,
)
from beta_engine.application.earth_realism_audit import DEFAULT_LONG_FLAT_RUN_YEARS, audit_earth_world
from beta_engine.application.earth_research_observations import EarthObservation
from beta_engine.infrastructure.world_package_storage import WorldPackageCountryStore

RESEARCH = Path("config/earth_research/fifa_earth.json")
# Known year-level availability bounds. A retrospective narrative can date
# an event without establishing first publication of every original fact.
REPORT_YEARS = {
    # Hong Kong, Macau and Chinese Taipei. The AFC published its 2024
    # grassroots review in April 2025. The Macau retrospective is from 2020.
    "fifa-audit-hkg-review-2010": 2010,
    "fifa-audit-hkg-reform-2011": 2011,
    "fifa-audit-hkg-league-2021": 2021,
    "fifa-audit-afc-grassroots-2024": 2025,
    "hkg-mac-fifa-macau-history": 2020,
    # Annual floors for the four African association reviews.
    "fifa-audit-cod-statutes-2022": 2022,
    "fifa-audit-cod-committee-2023": 2023,
    "fifa-audit-cog-suspension-2025": 2025,
    "fifa-audit-caf-centre-2024": 2024,
    "fifa-audit-som-banadir-2017": 2017,
    "fifa-audit-som-mogadishu-2020": 2020,
    # Use the approval year for the FIFA report and the final year of
    # the programme edition. The Congress bulletin appeared in 1974.
    "fifa-audit-conmebol-congress-1974": 1974,
    "fifa-audit-fifa-affiliations-2018": 2019,
    "fifa-audit-fifa-foundations-2021": 2021,
    "fifa-audit-uaefa-programme-2024-25": 2025,
    "fifa-audit-qat-rolim-2019": 2019,
    "fifa-audit-qat-development-2024": 2024,
    "fifa-audit-uaefa-statutes-2018": 2018,
    "fifa-audit-wam-uaefa-2020": 2020,
    "fifa-pacific-ofc-asm-2005": 2005,
    "fifa-pacific-ofc-asm-2009": 2009,
    "fifa-pacific-ofc-asm-2010": 2010,
    "fifa-pacific-ofc-asm-2011": 2011,
    # Report dates for the seven-territory jump review. Use the end of the
    # directory edition and the revision date for the revised UEFA articles.
    "and-mne-uefa-andorra-history": 2022,
    "cog-fsm-ofc-fsm-2015": 2015,
    "fifa-gap5-sgp-2026": 2026,
    "ofc-fsm-congress-2006": 2006,
    "ofc-fsm-games-2003": 2003,
    "ofc-fsm-preparation-2015": 2015,
    "rus-kir-uefa-russia-history": 2021,
    "sgp-academy-2000": 2000,
    "sgp-national-league-1975": 1975,
    "sgp-pro-league-1996": 1996,
    "sgp-relaunch-2018": 2018,
    "sgp-training-1980": 1980,
    "uefa-and-development-2017": 2017,
    "uefa-directory-2005-06": 2006,
    "uefa-rus-suspension-2022": 2022,
    "ofc-tls-admission-2005": 2005,
    "fifa-tls-profile-2020": 2020,
    "tls-som-fifa-timor-leste-history": 2026,
    # Four retrospective models. The NMIFA vote predates the web date used here.
    "rus-kir-ofc-kiribati-2026": 2026,
    "mnp-afc-current-2026": 2026,
    "nru-tuv-ofc-tuvalu-2026": 2026,
    "ofc-kir-clinic-2010": 2010,
    "ofc-kir-referees-2020": 2020,
    "afc-mnp-congress-2020": 2021,
    "nmifa-mnp-pitches-2022": 2022,
    "fifa-prk-school-2019": 2019,
    "dprkfa-statutes-2020": 2020,
    "twn-prk-fifa-dprk-history": 2020,
    "ofc-tuv-congress-2006": 2006,
    "ofc-tuv-fiji-2007": 2007,
    "ofc-tuv-agreement-2009": 2009,
    "ofc-tuv-course-2024": 2024,
    "fifa-big-count-2006": 2007,
    "fifa-professional-2023": 2024,
    # Agreement 0255 of 23 September 2022 recounts two much older milestones.
    "fef-ecuador-statutes-2022": 2022,
    "ofc-new-zealand-grassroots-2011": 2011,
    "ofc-american-samoa-normalisation-2007": 2007,
    "fifa-tahiti-development-2026": 2026,
    "ofc-honiara-history": 2013,
    "ofc-fiji-referees-history": 2014,
    "fifa-pacific-ofc-png-2006": 2006,
    "fifa-pacific-fifa-balance": 2021,
    # The same report's AFC table and the separate Iranian bid book.
    "fifa-competitive-balance-2020-irq-jor": 2021,
    "afc-iran-bid-2027": 2021,
    "fifa-uaf-upl-end-2022": 2022,
    "fifa-uaf-upl-restart-2022": 2022,
    "ofc-samoa-savaii-2013": 2013,
    "fifa-tonga-vavau-2020": 2020,
    "fifa-vanuatu-forward-2023": 2023,
    "fifa-pacific-ofc-wsm-2005": 2005,
    "fifa-pacific-ofc-wsm-2008": 2008,
    "fifa-pacific-cas-wsm-2009": 2009,
    "fifa-pacific-ofc-wsm-2011": 2011,
    "fifa-pacific-ofc-ton-2004": 2004,
    "fifa-pacific-ofc-ton-2009": 2009,
    "fifa-pacific-ofc-ton-2018": 2018,
    "fifa-pacific-ofc-vut-2005": 2005,
    "fifa-pacific-ofc-vut-2009": 2009,
    "fifa-pacific-ofc-vut-2016": 2016,
    "fifa-pacific-mariners-vut-2022": 2022,
    "fifa-pacific-fifa-vut-2024": 2024,
}
# The FTF dates publication of the league's founding act to December 1970.
OBSERVATION_REPORT_YEARS = {"fifa-pacific-ftf-history-v1#pyf-league-1969": 1970}


def citation_timing(observation: EarthObservation, year: int) -> str:
    if observation.measurement_type == "project_authored_assumption":
        return "project_prior"
    end = observation.observation_year or observation.period_end_year
    if end is None:
        return "unknown_date"
    if end > year:
        return "later_observation"
    report_year = max(
        REPORT_YEARS.get(observation.source_id, 0),
        OBSERVATION_REPORT_YEARS.get(observation.observation_id, 0),
    )
    if report_year:
        return "later_report" if report_year > year else "report_by_year"
    return "dated_context"


def _later_reason(observation: EarthObservation, year: int, code: str, confidence: str) -> str:
    """Explain a raw later_observation flag without changing generation eligibility."""
    if observation.observation_year is not None:
        return "later_observation_year"
    if observation.period_start_year is None or year < observation.period_start_year:
        return "period_not_started"
    # The rating year lies inside the interval. Its end may simply delimit
    # a project backcast. Require explicit provenance before separating it.
    if (
        observation.earth_country_code == code
        and confidence == "low"
        and observation.collection_method == "modelled_source_estimate"
        and observation.is_direct_observation is False
        and observation.numeric_value is None
        and observation.measurement_type in {"football_structural_event", "sport_structural_event"}
    ):
        flags = set(observation.quality_flags)
        if "project_authored_baseline" in flags:
            return "local_project_baseline"
        if flags.intersection({"derived_pre_foundation_context", "derived_pre_evidence_context"}):
            return "derived_territorial_context"
    return "other_overlapping_period"


def chronology(bundle: EarthResearchBundle) -> dict:
    cited = set()
    timing = Counter()
    rating_flags = Counter()
    later_types = Counter()
    review = {}
    link_reasons = Counter()
    rating_reasons = Counter()
    dated_by_country = Counter()
    reports_by_source = Counter()
    dated_ratings = 0
    baseline_only = 0
    for code, history in sorted(bundle.research.countries.items()):
        issues = Counter()
        for year, entry in sorted(history.years.items()):
            for rating in entry.ratings.values():
                categories = set()
                reasons = Counter()
                for key in rating.observation_ids:
                    cited.add(key)
                    observation = bundle.observations[key]
                    category = citation_timing(observation, year)
                    timing[category] += 1
                    categories.add(category)
                    if category == "later_observation":
                        later_types[observation.measurement_type] += 1
                        reason = _later_reason(observation, year, code, rating.confidence)
                        reasons[reason] += 1
                        if reason == "later_observation_year":
                            dated_by_country[code] += 1
                    elif category == "later_report":
                        reasons[category] += 1
                        reports_by_source[observation.source_id] += 1
                    if category in {"later_observation", "later_report", "unknown_date"}:
                        issues[category] += 1
                    if observation.earth_country_code not in (None, code):
                        issues["different_territory"] += 1
                if categories == {"project_prior"}:
                    rating_flags["prior_only"] += 1
                if reasons:
                    rating_flags["later_evidence"] += 1
                    link_reasons.update(reasons)
                    rating_reasons.update(reasons.keys())
                    if reasons.keys() & {"later_observation_year", "period_not_started", "later_report"}:
                        dated_ratings += 1
                    if reasons["local_project_baseline"] == len(rating.observation_ids):
                        baseline_only += 1
                if max(rating.anchor_years) > year:
                    rating_flags["later_numeric_anchor"] += 1
        if issues:
            review[code] = dict(issues)
    return {
        "distinct_citations": len(cited),
        "citation_counts": dict(timing),
        "rating_counts": dict(rating_flags),
        "later_observations_by_type": dict(later_types),
        "citations_for_review": review,
        "review_detail": {
            "flagged_citations": dict(link_reasons),
            "flagged_ratings": dict(rating_reasons),
            "local_baseline_only_ratings": baseline_only,
            "later_date_or_report_ratings": dated_ratings,
            "overlapping_period_only_ratings": rating_flags["later_evidence"] - dated_ratings,
            "later_report_by_source": dict(reports_by_source),
            "later_observation_year_by_country": dict(dated_by_country),
        },
    }


def jump_review(bundle: EarthResearchBundle, findings: list[dict]) -> dict:
    """Expose both sides of every large change, including absent publication bounds."""
    by_basis = Counter()
    rows = []
    for finding in findings:
        code = finding["country"]
        years = bundle.research.countries[code].years
        name = finding["attribute"]
        before = years[finding["from_year"]].ratings[name]
        after = years[finding["to_year"]].ratings[name]
        context = {}
        for ref in after.observation_ids:
            obs = bundle.observations[ref]
            timing = citation_timing(obs, finding["to_year"])
            if timing != "project_prior":
                context[ref] = timing
        if not context:
            basis = "prior_only"
        elif any(t not in {"report_by_year", "dated_context"} for t in context.values()):
            basis = "timing_issue"
        elif "dated_context" in context.values():
            # The event date alone cannot establish publication by that date.
            basis = "no_report_bound"
        else:
            basis = "report_bounded"
        by_basis[basis] += 1
        rows.append({
            **finding,
            "model": after.calibration_model_id,
            "confidence": after.confidence,
            "before_anchors": before.anchor_years,
            "after_anchors": after.anchor_years,
            "before_observations": before.observation_ids,
            "after_observations": after.observation_ids,
            "after_context_timing": context,
            "new_context": [ref for ref in context if ref not in before.observation_ids],
            "after_basis": basis,
        })
    return {"by_after_basis": dict(by_basis), "changes": rows}


def _flat_spans(years, name: str, minimum: int):
    """Yield every maximal constant run. A missing year breaks the run."""
    def key(item):
        index, year = item
        # The offset stays constant only across consecutive years.
        return year - index, years[year].ratings[name].value

    for (_, level), group in groupby(enumerate(sorted(years)), key):
        span = [year for _, year in group]
        if len(span) >= minimum:
            yield {
                "start_year": span[0], "end_year": span[-1],
                "length": len(span), "value": level,
            }


def _flat_evidence(bundle, years, name, finding):
    anchors = set()
    prior_only = 0
    with_report = 0
    event_only = 0
    missing_bounds = Counter()
    for year in range(finding["start_year"], finding["end_year"] + 1):
        rating = years[year].ratings[name]
        anchors.update(rating.anchor_years)
        # Multiple observations from a single publication contribute one
        # source hit per annual rating. A known report can coexist with an
        # event whose publication date is unknown.
        timing = set()
        undated = set()
        for ref in rating.observation_ids:
            obs = bundle.observations[ref]
            category = citation_timing(obs, year)
            timing.add(category)
            if category == "dated_context":
                undated.add(obs.source_id)
        missing_bounds.update(undated)
        prior_only += timing == {"project_prior"}
        with_report += "report_by_year" in timing
        event_only += bool(undated) and "report_by_year" not in timing
    levels = {years[y].ratings[name].value for y in anchors if y in years}
    if not anchors or not anchors.issubset(years):
        basis = "unresolved_anchors"
    elif len(anchors) == 1:
        basis = "single_anchor"
    elif len(levels) == 1:
        basis = "equal_anchor_levels"
    else:
        basis = "different_anchor_levels"
    return {
        "basis": basis, "anchor_years": sorted(anchors),
        "prior_only_years": prior_only, "years_with_report": with_report,
        "years_with_event_but_no_report": event_only,
        "ratings_by_source_without_report_year": dict(sorted(missing_bounds.items())),
    }


def flat_review(
    bundle: EarthResearchBundle, findings: list[dict],
    minimum: int = DEFAULT_LONG_FLAT_RUN_YEARS,
) -> dict:
    """Expand each flagged pair into all intervals without changing the engine screen.

    A single reused anchor, equal endpoints and different endpoints can
    produce the same screen result. These are review groups, not quality
    judgements. Count report years independently of the numeric anchors.
    """
    counts = Counter()
    selected = Counter()
    ratings = Counter()
    sources = Counter()
    rows = []
    for finding in findings:
        code, name = finding["country"], finding["attribute"]
        years = bundle.research.countries[code].years
        spans = list(_flat_spans(years, name, minimum))
        # Like the engine, keep the earliest tied maximum.
        longest = max(spans, key=lambda span: span["length"], default=None)
        if longest is None or any(finding[k] != v for k, v in longest.items()):
            raise ValueError(f"{code}: inconsistent longest flat interval for {name}")
        for span in spans:
            evidence = _flat_evidence(bundle, years, name, span)
            basis = evidence["basis"]
            for source, count in evidence["ratings_by_source_without_report_year"].items():
                sources[code, source] += count
            counts[basis] += 1
            ratings[basis] += span["length"]
            if span is longest:
                selected[basis] += 1
            rows.append({
                "country": code, "attribute": name, "selected_by_screen": span is longest,
                **span, **evidence,
            })
    return {
        "minimum_years": minimum, "pair_count": len(findings), "interval_count": len(rows),
        "ratings_in_intervals": sum(row["length"] for row in rows),
        "pairs_by_anchor_basis": dict(selected),
        "intervals_by_anchor_basis": dict(counts),
        "ratings_by_anchor_basis": dict(ratings),
        "ratings_with_report": sum(row["years_with_report"] for row in rows),
        "ratings_with_event_but_no_report": sum(row["years_with_event_but_no_report"] for row in rows),
        "ratings_with_prior_only": sum(row["prior_only_years"] for row in rows),
        "country_source_pairs_without_report_year": len(sources),
        "publication_review": [
            {"country": code, "source_id": source, "ratings": number}
            for (code, source), number in sorted(sources.items(), key=lambda item: (-item[1], item[0]))
        ],
        "intervals": rows,
    }


def build_audit() -> dict:
    inline = json.loads(RESEARCH.read_text(encoding="utf-8"))
    bundle = load_earth_research_bundle(RESEARCH)
    research = bundle.research
    base = WorldPackageCountryStore(Path("config/world_packages/real_world"))
    coverage = audit_earth_research(research, base.load_config().countries)
    world = audit_earth_world(world_id=research.world_id, countries=research.countries)
    packaged = WorldPackageCountryStore(Path("config/world_packages/fifa_earth"))
    histories = {c.code: c.rating_history for c in packaged.load_config().countries}
    if histories != research.countries:
        raise ValueError("FIFA Earth packaged histories differ from verified research")
    return {
        "coverage": coverage,
        "inline": {k: len(inline[k]) for k in ("countries", "sources", "observation_datasets")},
        "sources": len(research.sources),
        "sources_by_access_date": dict(Counter(str(s.accessed_on) for s in research.sources.values())),
        "verified_datasets": len(bundle.datasets),
        "observations": len(bundle.observations),
        "observation_types": dict(Counter(o.measurement_type for o in bundle.observations.values())),
        "models": len(bundle.calibration_models),
        "chronology": chronology(bundle),
        "review_signals": {k: v for k, v in world.items() if k.endswith("_count")},
        "largest_jumps": world["large_annual_jumps"][:5],
        "jump_review": jump_review(bundle, world["large_annual_jumps"]),
        "flat_review": flat_review(bundle, world["long_flat_runs"]),
    }


if __name__ == "__main__":
    print(json.dumps(build_audit(), indent=2, sort_keys=True))
