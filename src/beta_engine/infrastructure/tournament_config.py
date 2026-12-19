"""Loaders for tournament templates and season calendars."""

from __future__ import annotations

from pathlib import Path

from beta_engine.domain.tournaments import SeasonCalendar, TournamentTemplatesConfig
from beta_engine.infrastructure.safe_config_paths import open_trusted_json_config

_SHIPPING_CONFIG_PATHS = frozenset({
    "config/tournament_templates/mvp_templates.json",
    "config/calendar/season_2027.json",
})


def _load_json(path: str | Path, *, trusted_root: Path | None = None) -> dict:
    """Load a configuration file chosen by trusted application wiring.

    This is not a file browser for user-supplied HTTP paths. Optional custom
    paths remain supported for offline configuration validation and tests.
    """
    # Strings are accepted only for the shipping, application-owned configs.
    # Explicit Path overrides are reserved for trusted application wiring
    # (such as offline validation and isolated tests), not HTTP path inputs.
    if isinstance(path, str) and path not in _SHIPPING_CONFIG_PATHS:
        raise ValueError("unrecognized configuration path")
    root = Path("config") if trusted_root is None else Path(trusted_root)
    return open_trusted_json_config(path, root)


def load_tournament_templates_config(
    path: str | Path = "config/tournament_templates/mvp_templates.json",
    *,
    trusted_root: Path | None = None,
) -> TournamentTemplatesConfig:
    return TournamentTemplatesConfig.model_validate(_load_json(path, trusted_root=trusted_root))


def load_season_calendar(
    path: str | Path = "config/calendar/season_2027.json",
    season: int | None = None,
    *,
    trusted_root: Path | None = None,
) -> SeasonCalendar:
    requested_season = season
    # A season is an integer selector, never a pathname component from a string.
    if requested_season is not None and (
        type(requested_season) is not int or not 1 <= requested_season <= 9999
    ):
        raise ValueError("season must be an integer between 1 and 9999")
    if requested_season is not None:
        season_path = Path("config/calendar") / f"season_{requested_season:d}.json"
        try:
            return SeasonCalendar.model_validate(_load_json(season_path))
        except FileNotFoundError:
            pass

    calendar = SeasonCalendar.model_validate(_load_json(path, trusted_root=trusted_root))
    if requested_season is None or calendar.season == requested_season:
        return calendar

    events = []
    for event in calendar.events:
        event_payload = event.model_dump()
        event_payload["season"] = requested_season
        event_payload["event_id"] = event.event_id.replace(str(calendar.season), str(requested_season), 1)
        events.append(event_payload)
    return SeasonCalendar.model_validate({"season": requested_season, "events": events})
