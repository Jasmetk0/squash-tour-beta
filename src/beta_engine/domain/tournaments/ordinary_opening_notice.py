"""An explicitly reviewed synthetic notice for an otherwise live Entry process."""
from typing import Literal

from pydantic import Field

from beta_engine.domain.prestart_history import Digest
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.opening_main import AnnouncedOpeningMain, OpeningMainTiming
from beta_engine.domain.tournaments.prestart_entry import ANNOUNCEMENT, PublicAnnouncement


class OpeningNoticeSource(FrozenInput):
    """The owner is only known at creation. Never import players or standings here."""

    schema_version: Literal["synthetic_opening_notice.v1"]
    record_id: str = Field(min_length=1)
    provenance: str = Field(pattern=r"\S")
    source_fingerprint: Digest
    event_id: str = Field(pattern=r"^synthetic-.+")
    selection_fingerprint: Digest
    timing: OpeningMainTiming

    def bind(self, *, run_id, branch_id, event_id, version, play):
        notice = PublicAnnouncement(
            schema_version=ANNOUNCEMENT, run_id=run_id, branch_id=branch_id,
            event_id=self.event_id, edition_version=version, record_id=self.record_id,
            effective=self.timing.announcement, provenance=self.provenance,
            source_fingerprint=self.source_fingerprint,
            timing_fingerprint=canonical_hash(self.timing.model_dump(mode="json")),
        )
        return AnnouncedOpeningMain(timing=self.timing, announcement=notice).verify(
            run_id=run_id, branch_id=branch_id, event_id=event_id, version=version, play=play,
        )


def checked_opening_source(event, schedule):
    from beta_engine.domain.tournaments.configured_qmain import (
        GENERAL_GEOMETRY_KEY, GENERAL_GEOMETRY_VERSION, REVIEWED_MAIN_WC_OVERRIDE,
        REVIEWED_QUALIFICATION_WC_OVERRIDE, SEED_RULE_KEY,
    )

    overrides = event.event_level_overrides
    source = OpeningNoticeSource.model_validate_json(overrides["synthetic_opening_notice"])
    forbidden = {REVIEWED_MAIN_WC_OVERRIDE, REVIEWED_QUALIFICATION_WC_OVERRIDE, SEED_RULE_KEY}
    if (source.event_id != event.event_id or forbidden.intersection(overrides)
            or overrides.get(GENERAL_GEOMETRY_KEY) != GENERAL_GEOMETRY_VERSION
            or overrides.get("native_announcement_week") != source.timing.announcement.model_dump(mode="json")
            or source.timing.main_open.ordinal < 0):
        raise ValueError("Opening notice differs from the native schedule")
    source.timing.resolve(schedule.qualification[0].week)
    return source


def opening_week_from_draw(binding):
    from beta_engine.domain.tournaments.configured_qmain import CROSS_BINDING_SCHEMA

    event = binding.source_event
    if (binding.schema_version != CROSS_BINDING_SCHEMA or not binding.schedule.qualification
            or event.calendar_fingerprint != binding.calendar_projection_fingerprint
            or event.event_id != binding.draw_input.event_id):
        raise ValueError("Opening notice differs from the native Draw source")
    source = checked_opening_source(event, binding.schedule)
    return source.bind(
        run_id=binding.draw_input.run_id, branch_id=binding.draw_input.branch_id,
        event_id=event.event_id, version=binding.calendar_projection_fingerprint,
        play=binding.schedule.qualification[0].week,
    ).announcement.effective
