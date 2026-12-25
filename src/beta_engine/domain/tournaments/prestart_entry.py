"""Public pre-Run facts, separately imported and frozen by reviewed Entry timing."""

import json
from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.prestart_history import (
    Digest,
    HistoricalRecord,
    historical_records,
)
from beta_engine.domain.rankings.official import FrozenInput, OfficialRankingPolicy
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.edition_entry_timing import (
    PrestartEntryTiming,
    entry_window_at,
    resolve_entry_timing,
)

BINDING = "prestart_entry_binding"
ANNOUNCEMENT = "prestart_public_announcement.v1"
PUBLICATION = "prestart_official_publication.v1"


class PublicAnnouncement(HistoricalRecord):
    schema_version: Literal["prestart_public_announcement.v1"]
    event_id: str = Field(min_length=1)
    edition_version: Digest
    timing_fingerprint: Digest


class Standing(FrozenInput):
    player_id: str = Field(min_length=1)
    rank: int = Field(ge=1)
    points: int = Field(ge=0)


class OfficialPublication(HistoricalRecord):
    schema_version: Literal["prestart_official_publication.v1"]
    policy: OfficialRankingPolicy
    completed_through: PrestartWeek
    rows: tuple[Standing, ...]

    def _require_consistent_rows(self):
        error = "Inconsistent historical Official ranking"
        if any(row.rank != i for i, row in enumerate(self.rows, 1)):
            raise ValueError(error)
        if len({r.player_id for r in self.rows}) != len(self.rows):
            raise ValueError(error)
        if any(a.points < b.points for a, b in zip(self.rows, self.rows[1:])):
            raise ValueError(error)

    @model_validator(mode="after")
    def check_snapshot(self):
        if (
            self.completed_through.calendar != self.effective.calendar
            or self.completed_through.ordinal + 1 != self.effective.ordinal
        ):
            raise ValueError(
                "Historical publication must use the preceding completed week"
            )
        self._require_consistent_rows()
        return self


class PrestartBinding(FrozenInput):
    schema_version: Literal["prestart_entry_binding.v1"] = "prestart_entry_binding.v1"
    announcement: PublicAnnouncement
    publication: OfficialPublication
    timing: PrestartEntryTiming

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))

    # Read-only interface used by the shared field and Draw builders. The
    # authority digest is the original binding, including the dated notice.
    @property
    def run_id(self):
        return self.announcement.run_id

    @property
    def branch_id(self):
        return self.announcement.branch_id

    @property
    def event_id(self):
        return self.announcement.event_id

    @property
    def ranking_week(self):
        return self.publication.effective

    @property
    def ranking_snapshot(self):
        return self.publication

    @property
    def ranking_snapshot_fingerprint(self):
        return self.publication.fingerprint

    def _check_sources(self, run_id, branch_id, event_id, version):
        notice, publication = self.announcement, self.publication
        if (
            any(
                (r.run_id, r.branch_id) != (run_id, branch_id)
                for r in (notice, publication)
            )
            or notice.record_id == publication.record_id
            or (notice.event_id, notice.edition_version) != (event_id, version)
        ):
            raise ValueError(
                "Historical Entry records differ from the exact Edition or publication"
            )

    def verify(self, *, run_id, branch_id, event_id, version, play):
        dates = resolve_entry_timing(self.timing, play)
        notice, publication = self.announcement, self.publication
        self._check_sources(run_id, branch_id, event_id, version)
        if (
            notice.timing_fingerprint
            != canonical_hash(self.timing.model_dump(mode="json"))
            or notice.effective != self.timing.announcement
            or publication.effective != dates["ranking_publication_week"]
        ):
            raise ValueError(
                "Historical Entry records differ from the exact Edition or publication"
            )
        return self

    def public_at(self, current, *, play):
        """The only prestart AI projection. Never include a future row or digest."""
        if current.calendar != play.calendar:
            raise ValueError("Foreign public Entry clock")
        if current.ordinal < self.announcement.effective.ordinal:
            return None
        return {
            "event_id": self.announcement.event_id,
            "window": entry_window_at(resolve_entry_timing(self.timing, play), current),
            "ranking": (
                self.publication.model_dump(mode="json")
                if self.publication.effective.ordinal <= current.ordinal
                else None
            ),
        }


def unbound_edition(entity):
    """Only the timing command's output is excluded from the input version."""
    overrides = dict(entity.payload.get("event_level_overrides", {}))
    for key in ("entry_timing", "entry_timing_review", BINDING):
        overrides.pop(key, None)
    return entity.model_copy(
        update={"payload": {**entity.payload, "event_level_overrides": overrides}}
    )


def edition_version(entity):
    return canonical_hash(
        {
            "package": entity.source_package_fingerprint,
            "version": entity.source_package_version,
            "edition": entity.source_entity_id,
            "content": unbound_edition(entity).content_fingerprint,
        }
    )


def _missing_records(notices, rankings):
    if len(notices) > 1 or len(rankings) > 1:
        raise ValueError("Ambiguous historical announcement or Official publication")
    missing = []
    if not notices:
        missing.append(
            {
                "code": "announcement_missing",
                "detail": "Missing public event for this Edition version",
            }
        )
    if not rankings:
        missing.append(
            {
                "code": "ranking_publication_missing",
                "detail": "Missing exact historical Official publication",
            }
        )
    return missing


def resolve_records(state, entity, timing, play):
    dates = resolve_entry_timing(timing, play)
    version = edition_version(entity)
    notices = [
        r
        for r in historical_records(state, ANNOUNCEMENT, PublicAnnouncement)
        if r.event_id == entity.source_entity_id and r.edition_version == version
    ]
    rankings = [
        r
        for r in historical_records(state, PUBLICATION, OfficialPublication)
        if r.effective == dates["ranking_publication_week"]
    ]
    missing = _missing_records(notices, rankings)
    if missing:
        return None, missing
    binding = PrestartBinding(
        announcement=notices[0], publication=rankings[0], timing=timing
    )
    return binding.verify(
        run_id=state.run_id,
        branch_id=state.branch_id,
        event_id=entity.source_entity_id,
        version=version,
        play=play,
    ), []


def confirmed_binding(state, entity, play):
    overrides = entity.payload["event_level_overrides"]
    binding = PrestartBinding.model_validate_json(json.dumps(overrides.get(BINDING)))
    expected, _ = resolve_records(state, entity, binding.timing, play)
    if expected != binding or overrides.get(
        "entry_timing"
    ) != binding.timing.model_dump(mode="json"):
        raise ValueError("Frozen historical Entry binding differs from its sources")
    return binding


def _require_historical_draw(draw, overrides, timing, historical):
    if (
        "native_announcement_week" in overrides
        or timing != historical.timing.model_dump(mode="json")
        or draw.ranking_snapshot_fingerprint != historical.publication.fingerprint
        or draw.tournament_ranking_authority_fingerprint != historical.fingerprint
    ):
        raise ValueError("Draw differs from the frozen historical Entry source")


def _opening_announcement(binding, overrides, live):
    from beta_engine.domain.tournaments.ordinary_opening_notice import opening_week_from_draw

    if live is not None or BINDING in overrides or "entry_timing" in overrides:
        raise ValueError("Conflicting opening notice sources")
    return opening_week_from_draw(binding)


def _historical_announcement(binding, overrides, timing):
    from beta_engine.domain.calendar.run_week_position import RunWeekPosition

    event = binding.source_event
    historical = PrestartBinding.model_validate_json(json.dumps(overrides.get(BINDING)))
    draw = binding.draw_input
    play = RunWeekPosition(
        calendar=binding.calendar,
        season_index=int(str(event.season).split("/")[0]) - binding.calendar.start_year,
        week=event.start_season_week,
    )
    historical.verify(
        run_id=draw.run_id,
        branch_id=draw.branch_id,
        event_id=event.event_id,
        version=historical.announcement.edition_version,
        play=play,
    )
    _require_historical_draw(draw, overrides, timing, historical)
    return historical.announcement.effective


def canonical_announcement_week(binding):
    """The Saved feeder reader authenticates both records before native adoption."""
    from beta_engine.domain.tournaments.native_canonical_knockout import (
        canonical_announcement_week as ordinary_announcement,
    )

    live = getattr(binding, "live_qualification", None)
    overrides = binding.source_event.event_level_overrides
    if "synthetic_opening_notice" in overrides:
        return _opening_announcement(binding, overrides, live)
    if live is not None:
        if live.play.calendar != binding.calendar:
            raise ValueError("Foreign live notice calendar")
        return live.verify(binding)
    timing = overrides.get("entry_timing") or {}
    if (
        BINDING not in overrides
        and timing.get("schema_version") != "prestart_entry_timing.v1"
    ):
        return ordinary_announcement(binding)
    return _historical_announcement(binding, overrides, timing)


def has_prestart_notice(authority):
    """Only an authenticated canonical Draw can carry an earlier announcement."""
    from beta_engine.domain.calendar.prestart_week import PrestartWeek

    notice = authority.edition.announcement_week
    return (
        isinstance(notice, PrestartWeek)
        and authority.canonical_binding is not None
        and canonical_announcement_week(authority.canonical_binding) == notice
    )
