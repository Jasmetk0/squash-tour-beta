"""FIFA Earth coverage and citation chronology, separate from realism approval."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from beta_engine.application.earth_package_builder import (
    audit_earth_research,
    load_earth_research_bundle,
)
from beta_engine.application.earth_realism_audit import audit_earth_world
from beta_engine.infrastructure.world_package_storage import WorldPackageCountryStore


def build_audit() -> dict:
    root = Path("config/earth_research/fifa_earth.json")
    inline = json.loads(root.read_text(encoding="utf-8"))
    bundle = load_earth_research_bundle(root)
    research = bundle.research
    base = WorldPackageCountryStore(Path("config/world_packages/real_world"))
    coverage = audit_earth_research(research, base.load_config().countries)
    world = audit_earth_world(world_id=research.world_id, countries=research.countries)
    packaged = WorldPackageCountryStore(Path("config/world_packages/fifa_earth"))
    histories = {c.code: c.rating_history for c in packaged.load_config().countries}
    if histories != research.countries:
        raise ValueError("FIFA Earth packaged histories differ from verified research")

    cited = set()
    timing = Counter()
    later = Counter()
    undated = Counter()
    country_mismatch = Counter()
    rating_flags = Counter()
    for code, history in sorted(histories.items()):
        for year, entry in sorted(history.years.items()):
            for rating in entry.ratings.values():
                flags = set()
                for key in rating.observation_ids:
                    cited.add(key)
                    observation = bundle.observations[key]
                    end = observation.observation_year or observation.period_end_year
                    if end is None:
                        undated[observation.measurement_type] += 1
                        category = "undated"
                    elif end > year:
                        later[observation.measurement_type, code] += 1
                        category = "later"
                    else:
                        category = "by_year"
                    timing[category] += 1
                    flags.add(category)
                    if observation.earth_country_code not in (None, code):
                        country_mismatch[code, observation.earth_country_code] += 1
                rating_flags.update(flags)
                if "later" in flags and "backcast" in rating.rationale.lower():
                    rating_flags["later_with_backcast_label"] += 1
                if max(rating.anchor_years) > year:
                    rating_flags["later_numeric_anchor"] += 1

    return {
        "coverage": coverage,
        "inline": {k: len(inline[k]) for k in ("countries", "sources", "observation_datasets")},
        "sources": len(research.sources),
        "sources_by_access_date": dict(Counter(str(s.accessed_on) for s in research.sources.values())),
        "verified_datasets": len(bundle.datasets),
        "observations": len(bundle.observations),
        "observation_types": dict(Counter(o.measurement_type for o in bundle.observations.values())),
        "distinct_citations": len(cited),
        "models": len(bundle.calibration_models),
        "citation_timing": dict(timing),
        "rating_flags": dict(rating_flags),
        "later_by_type_and_country": {f"{t}/{c}": n for (t, c), n in sorted(later.items())},
        "undated_types": dict(undated),
        "country_pairs_for_review": {f"{c}/{other}": n for (c, other), n in sorted(country_mismatch.items())},
        "review_signals": {k: v for k, v in world.items() if k.endswith("_count")},
        "largest_jumps": world["large_annual_jumps"][:15],
    }


if __name__ == "__main__":
    print(json.dumps(build_audit(), indent=2, sort_keys=True))
