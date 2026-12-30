"""Versioned input interchange and a seeded, lazy synthetic history producer."""
from __future__ import annotations

from hashlib import sha256
from random import Random
from typing import Literal

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import (
    CalendarDisciplinaryZero as Zero, CalendarOfficialRankingSnapshot as Snapshot,
    CalendarRankingPlayer as Player, CalendarRankingResult as Result,
    CalendarRankingWeek as Week, FrozenInput, OfficialRankingPolicy as Policy,
    calculate_calendar_official_ranking as stock,
)


class Input(FrozenInput):
    schema_version: Literal["z.input.v1"]
    run_id: str
    branch_id: str
    run_calendar: RunCalendar
    week: Week
    policy: Policy
    players: tuple[Player, ...]
    results: tuple[Result, ...]
    previous: Snapshot | None = None
    disciplinary_zeros: tuple[Zero, ...] = ()

    def kwargs(self):
        return {k: getattr(self, k) for k in type(self).model_fields if k != "schema_version"}


def pack(kwargs):
    return Input(schema_version="z.input.v1", **kwargs).model_dump_json().encode()


def unpack(data):
    return Input.model_validate_json(data).kwargs()


def date(t, width):
    s, w = divmod(t, width)
    return Week(season_index=s, week=w + 1)


def history(players, seasons, per_season, width, seed):
    """Fixed awards per Tour, independent of how many other players exist."""
    rng = Random(seed)
    for season in range(seasons):
        for i in range(per_season):
            ordinal = season * width + (i // 8) % (width - 3)
            player = players[(i + season * 19) % len(players)]
            yield Result(
                edition_id=f"s{season:03}-cup{i // 8:05}", player_id=player.player_id,
                completed_week=date(ordinal, width), first_publication_week=date(ordinal + 1, width),
                source_fingerprint=sha256(f"{seed}/{season}/{i}".encode()).hexdigest(),
                qualification_points=rng.randrange(4), main_points=rng.randrange(200),
                validity_weeks=3 if i % 23 == 0 else None, ranked=i % 47 != 0,
                terminal_status="abandoned" if i % 59 == 0 else "completed",
            )


def synthetic(n=1000, seasons=1, per_season=1024, width=61, seed=2494, best=15):
    if min(n, seasons, width, best) < 1 or width < 4 or n < 8 or per_season < 0:
        raise ValueError("invalid synthetic dimensions")
    start = date(0, width)
    players = tuple(Player(player_id=f"p{i:05}", tie_break_token=f"t{n-i:05}",
                           tour_entry_week=start, retired=i % 89 == 88) for i in range(n))
    t = width * seasons - 1
    zero = Zero(zero_id="z", run_id="run", branch_id="branch", player_id="p00001",
                source_fingerprint="z1", effective_week=date(t - 1, width), duration_weeks=2)
    return dict(run_id="run", branch_id="branch", policy=Policy(policy_id="z", best_n=best),
                run_calendar=RunCalendar(width, 37 if width == 61 else 1, 2000, seasons + 1),
                players=players, results=tuple(history(players, seasons, per_season, width, seed)),
                week=date(t, width), disciplinary_zeros=(zero,), previous=None)


def consecutive(raw):
    """Stock precedent outside timing. Last source is published by W-2."""
    week = raw["week"]
    earlier = dict(raw, week=Week(season_index=week.season_index, week=week.week - 1))
    return earlier, dict(raw, previous=stock(**earlier))
