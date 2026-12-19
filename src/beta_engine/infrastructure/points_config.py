"""Point-distribution config loader for ranking/race engines."""

from __future__ import annotations

from pathlib import Path

from beta_engine.domain.rankings.points import (
    CANONICAL_RANKING_POINT_STAGES,
    LEGACY_POINT_STAGE_KEYS,
    normalize_ranking_points_table,
)
from beta_engine.infrastructure.safe_config_paths import load_trusted_json_object

__all__ = [
    "CANONICAL_RANKING_POINT_STAGES", "LEGACY_POINT_STAGE_KEYS",
    "load_points_config", "normalize_ranking_points_table",
]


def load_points_config(
    path: str | Path = "config/points/mvp_points.json",
    *,
    trusted_root: Path | None = None,
) -> dict[str, dict[str, int]]:
    source = Path(path)
    root = source.parent if trusted_root is None else Path(trusted_root)
    payload = load_trusted_json_object(source, root)

    distributions = payload.get("point_distributions", {})
    if not isinstance(distributions, dict) or not distributions:
        raise ValueError("points config must contain non-empty point_distributions mapping")

    normalized: dict[str, dict[str, int]] = {}
    for distribution_ref, values in distributions.items():
        if not isinstance(values, dict):
            raise ValueError(f"point distribution {distribution_ref} must be an object")  # noqa: TRY004 - preserve loader error contract
        normalized[distribution_ref] = normalize_ranking_points_table(values)

    return normalized
