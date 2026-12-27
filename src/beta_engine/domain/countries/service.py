"""Pure country-domain helpers for deterministic participation and development weighting."""

from __future__ import annotations

from beta_engine.core import sport_arithmetic as math

from beta_engine.domain.countries.models import Country


class CountryTalentModel:
    """Derive V1 country-level squash-pipeline factors.

    The six authored country ratings describe different stages of the sporting
    environment. These helpers intentionally use simple baseline mathematics;
    exact calibration remains a separate tuning decision.
    """

    # Calibration only. Country V1 requires diminishing population returns but
    # deliberately leaves the exact curve open for later simulation tuning.
    POPULATION_DIMINISHING_EXPONENT = 0.38

    def population_factor(self, country: Country) -> float:
        """Legacy-safe nonlinear population context used by old generators."""

        return min(1.0, max(0.0, (math.log10(country.population) - 5.0) / 4.0))

    def participation_factor(self, country: Country) -> float:
        """Per-capita squash-pool factor from popularity and practical access.

        Ratings use value/scale_maximum rather than the normalized 1->0 helper so even a
        country rated 1 retains a small non-zero squash population.
        """

        popularity = country.squash_popularity / country.rating_maximum
        access = country.squash_access / country.rating_maximum
        return popularity * access

    def effective_squash_pool_weight(self, country: Country, population: int | float | None = None) -> float:
        """Relative V1 intake weight from population, popularity and access only.

        A fixed global cohort must not be allocated in direct proportion to raw
        population: very large populations have diminishing sampling returns.
        Development, competition, elite support, tradition and factual court
        count intentionally do not enter this prospect-volume calculation.
        """

        base_population = max(0.0, float(country.population if population is None else population))
        if base_population <= 0.0:
            return 0.0
        population_weight = math.weight_power(base_population / 1_000_000.0, self.POPULATION_DIMINISHING_EXPONENT)
        return population_weight * self.participation_factor(country)

    def development_environment(self, country: Country) -> float:
        """Simple V1 development/conversion environment, independent of innate talent.

        Development quality is the largest authored driver; competition and
        elite support are substantial distinct stages, while tradition is a
        smaller continuity modifier. Exact weights remain calibration baseline.
        """

        return (
            country.development_quality_norm * 0.40
            + country.competition_quality_norm * 0.25
            + country.elite_support_norm * 0.25
            + country.squash_tradition_norm * 0.10
        )

    def ecosystem_strength(self, country: Country) -> float:
        """Compatibility summary for diagnostics; not an authored country attribute."""

        return (self.participation_factor(country) + self.development_environment(country)) / 2.0

    def talent_index(self, country: Country) -> float:
        """Compatibility score for legacy generator call sites.

        This is deliberately *not* an innate-talent probability. Country V1 has
        no authored Talent Quality rating; innate potential is sampled separately.
        """

        return self.development_environment(country)
