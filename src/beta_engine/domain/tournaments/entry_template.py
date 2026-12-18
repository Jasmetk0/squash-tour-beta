"""Pure Entry template projection from a frozen Edition source."""
from typing import Any

from beta_engine.domain.tournaments.models import (
    LuckyLoserRules,
    SeasonCalendarEvent,
    TournamentTemplate,
)


def entry_template_from_event_snapshot(event: SeasonCalendarEvent) -> TournamentTemplate:
    snapshot = dict(event.template_snapshot or {})
    payload: dict[str, Any] = {
        **snapshot,
        "template_id": event.template_id,
        "tour_level": event.tour_level or snapshot.get("tour_level") or "WORLD_TOUR",
        "category": event.category or snapshot.get("category") or "UNKNOWN",
        "event_name": event.event_name or snapshot.get("event_name") or event.event_id,
        "region": event.region,
        "host_country": event.host_country,
        "main_draw_size": event.main_draw_size,
        "qualification_draw_size": event.qualification_draw_size,
        "seeds_count": event.seeds_count,
        "qualifier_spots": event.qualifier_spots,
        "wild_cards": event.wild_cards,
        "byes": event.byes,
        "lucky_loser_rules": snapshot.get("lucky_loser_rules") or LuckyLoserRules(enabled=True, max_spots=0).model_dump(mode="json"),
        "point_distribution_ref": event.point_distribution_ref or snapshot.get("point_distribution_ref"),
        "point_distribution": event.point_distribution or snapshot.get("point_distribution"),
        "event_duration_days": snapshot.get("event_duration_days") or 1,
        "qualification_duration_days": snapshot.get("qualification_duration_days") or 0,
        "prize_money": event.prize_money,
        "prestige": event.prestige,
        "duration_in_season_weeks": event.duration_in_season_weeks,
        "active": snapshot.get("active", True),
    }
    if payload.get("point_distribution_ref") is None and payload.get("point_distribution") is None:
        payload["point_distribution_ref"] = "event_snapshot"
    return TournamentTemplate.model_validate(payload)
