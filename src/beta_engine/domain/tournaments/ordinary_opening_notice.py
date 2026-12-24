"""An explicitly reviewed synthetic notice for an otherwise live Entry process."""
from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.prestart_history import Digest
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.opening_main import (
    AnnouncedOpeningMain, OpeningMainTiming, VariableOpeningMainTiming,
)
from beta_engine.domain.tournaments.prestart_entry import ANNOUNCEMENT, PublicAnnouncement


class SyntheticMainSlot(FrozenInput):
    """Fixture allocation in sorted eligible identity order, never an ATP rule."""

    week_ordinal: int = Field(strict=True, lt=0)
    slot: int = Field(strict=True, ge=1)
    count: int = Field(strict=True, ge=1)


class OpeningNoticeSource(FrozenInput):
    """The owner is only known at creation. Never import players or standings here."""

    schema_version: Literal["synthetic_opening_notice.v1", "synthetic_opening_notice.v2", "synthetic_opening_notice.v3"]
    record_id: str = Field(min_length=1)
    provenance: str = Field(pattern=r"\S")
    source_fingerprint: Digest
    event_id: str = Field(pattern=r"^synthetic-.+")
    selection_fingerprint: Digest
    timing: OpeningMainTiming | VariableOpeningMainTiming
    archived_main: tuple[SyntheticMainSlot, ...] = Field(default=(), exclude_if=lambda value: not value)

    @model_validator(mode="after")
    def check_timing_version(self):
        if self.schema_version.endswith(".v3") != bool(self.archived_main):
            raise ValueError("OPENING_HISTORICAL_SLOTS_REQUIRED")
        if self.archived_main:
            positions = [(s.week_ordinal, s.slot) for s in self.archived_main]
            if positions != sorted(set(positions)) or positions[0][0] < self.timing.main_open.ordinal:
                raise ValueError("OPENING_HISTORICAL_SLOT_ORDER")
        elif self.schema_version.endswith(".v2") != isinstance(self.timing, VariableOpeningMainTiming):
            raise ValueError("OPENING_NOTICE_TIMING_VERSION_MISMATCH")
        return self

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


class SeededOpeningEvent(FrozenInput):
    """Tie the bulletin to the exact seed rule and reserved places on a frozen event."""

    schema_version: Literal["seeded_opening_event.v1"] = "seeded_opening_event.v1"
    notice: OpeningNoticeSource
    seed_rule_fingerprint: Digest
    main_wild_cards: int = Field(ge=0, strict=True)

    @classmethod
    def from_rule(cls, notice, rule, main_wild_cards):
        return cls(
            notice=notice, seed_rule_fingerprint=canonical_hash(rule.model_dump(mode="json")),
            main_wild_cards=main_wild_cards,
        )


def _notice_from_event(event):
    from beta_engine.domain.tournaments.configured_qmain import (
        REVIEWED_MAIN_WC_OVERRIDE, REVIEWED_QUALIFICATION_WC_OVERRIDE, qualification_seed_rule_from_event,
    )

    overrides = event.event_level_overrides
    raw = overrides["synthetic_opening_notice"]
    rule = qualification_seed_rule_from_event(event)
    if rule is None:
        if event.wild_cards or {REVIEWED_MAIN_WC_OVERRIDE, REVIEWED_QUALIFICATION_WC_OVERRIDE}.intersection(overrides):
            raise ValueError("Unseeded opening source cannot carry reviewed Wild Cards")
        return OpeningNoticeSource.model_validate_json(raw)
    sealed = SeededOpeningEvent.model_validate_json(raw)
    if (sealed != SeededOpeningEvent.from_rule(sealed.notice, rule, event.wild_cards)
            or overrides.get(REVIEWED_MAIN_WC_OVERRIDE, 0) != event.wild_cards):
        raise ValueError("Opening event differs from its reviewed seed rule or Wild Cards")
    return sealed.notice


def checked_opening_source(event, schedule):
    from beta_engine.domain.tournaments.configured_qmain import (
        GENERAL_GEOMETRY_KEY, GENERAL_GEOMETRY_VERSION,
    )

    overrides = event.event_level_overrides
    source = _notice_from_event(event)
    if (source.event_id != event.event_id
            or overrides.get(GENERAL_GEOMETRY_KEY) != GENERAL_GEOMETRY_VERSION
            or overrides.get("native_announcement_week") != source.timing.announcement.model_dump(mode="json")
            or (source.timing.main_open.ordinal < 0) != bool(source.archived_main)):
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
