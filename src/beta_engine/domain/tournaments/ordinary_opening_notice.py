"""An explicitly reviewed synthetic notice for an otherwise live Entry process."""
from enum import IntEnum
from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.canonical_records import canonical_bytes
from beta_engine.domain.prestart_history import Digest
from beta_engine.domain.tournaments.edition_entry_timing import PrestartEntryTiming, resolve_entry_timing
from beta_engine.domain.rankings.official import FrozenInput, OfficialRankingPolicy
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.opening_main import (
    AnnouncedOpeningMain, OpeningMainTiming, VariableOpeningMainTiming,
)
from beta_engine.domain.tournaments.prestart_entry import (
    ANNOUNCEMENT, PUBLICATION, OfficialPublication, PrestartBinding, PublicAnnouncement, Standing,
)


class PriorPublicationSource(FrozenInput):
    """Reviewed synthetic Entry evidence. Ownership is supplied by the new Run."""
    schema_version: Literal["synthetic_prior_publication.v1"]
    record_id: str = Field(min_length=1)
    provenance: str = Field(pattern=r"\S")
    source_fingerprint: Digest
    effective: PrestartWeek
    completed_through: PrestartWeek
    policy: OfficialRankingPolicy
    rows: tuple[Standing, ...] = Field(min_length=1)

    def bind(self, run_id, branch_id):
        return OfficialPublication(
            schema_version=PUBLICATION, run_id=run_id, branch_id=branch_id,
            record_id=self.record_id, provenance=self.provenance, source_fingerprint=self.source_fingerprint,
            effective=self.effective, completed_through=self.completed_through, policy=self.policy, rows=self.rows,
        )


class SyntheticEntrySlot(FrozenInput):
    """Synthetic applications. Only opening v8 names the players in each slot."""

    week_ordinal: int = Field(strict=True, lt=0)
    slot: int = Field(strict=True, ge=1)
    count: int = Field(strict=True, ge=1)
    player_ids: tuple[str, ...] | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def check_reviewed_players(self):
        ids = self.player_ids
        if ids is not None:
            if len(ids) != self.count or any(not pid.strip() for pid in ids):
                raise ValueError("OPENING_SLOT_ROSTER_COUNT")
            if tuple(sorted(set(ids))) != ids:
                raise ValueError("OPENING_SLOT_ROSTER_ORDER")
        return self


# Retain the original Main-only fixture constructor.
SyntheticMainSlot = SyntheticEntrySlot


class SyntheticCommitmentSlot(FrozenInput):
    """Explicit decisions in slot order, then by player ID within a slot."""

    effective: PrestartWeek
    slot: int = Field(strict=True, ge=1)
    source_fingerprint: Digest
    decisions: tuple[Literal["retain", "withdraw"], ...] = Field(min_length=1)


class _ArchiveDepth(IntEnum):
    """Each step requires all earlier records. Live timing variants share one depth."""

    LIVE = 0
    MAIN = 1
    PUBLICATION = 2
    QUALIFICATION = 3
    COMMITMENT = 4
    DRAW = 5
    NAMED_ROSTERS = 6


_ARCHIVE_DEPTH = {
    "synthetic_opening_notice.v1": _ArchiveDepth.LIVE,
    "synthetic_opening_notice.v2": _ArchiveDepth.LIVE,
    "synthetic_opening_notice.v3": _ArchiveDepth.MAIN,
    "synthetic_opening_notice.v4": _ArchiveDepth.PUBLICATION,
    "synthetic_opening_notice.v5": _ArchiveDepth.QUALIFICATION,
    "synthetic_opening_notice.v6": _ArchiveDepth.COMMITMENT,
    "synthetic_opening_notice.v7": _ArchiveDepth.DRAW,
    "synthetic_opening_notice.v8": _ArchiveDepth.NAMED_ROSTERS,
}


class OpeningNoticeSource(FrozenInput):
    """The owner is only known at creation. v8 adds explicit rosters to the v7 prior Draw."""

    schema_version: Literal["synthetic_opening_notice.v1", "synthetic_opening_notice.v2", "synthetic_opening_notice.v3",
                            "synthetic_opening_notice.v4", "synthetic_opening_notice.v5", "synthetic_opening_notice.v6",
                            "synthetic_opening_notice.v7", "synthetic_opening_notice.v8"]
    record_id: str = Field(min_length=1)
    provenance: str = Field(pattern=r"\S")
    source_fingerprint: Digest
    event_id: str = Field(pattern=r"^synthetic-.+")
    selection_fingerprint: Digest
    timing: OpeningMainTiming | VariableOpeningMainTiming | PrestartEntryTiming
    prior: PriorPublicationSource | None = Field(default=None, exclude_if=lambda v: v is None)
    archived_main: tuple[SyntheticEntrySlot, ...] = Field(default=(), exclude_if=lambda value: not value)
    archived_qualification: tuple[SyntheticEntrySlot, ...] = Field(default=(), exclude_if=lambda value: not value)

    commitment: SyntheticCommitmentSlot | None = Field(default=None, exclude_if=lambda v: v is None)

    @property
    def archived_slots(self):
        return self.archived_main + self.archived_qualification

    @model_validator(mode="after")
    def check_timing_version(self):
        depth = _ARCHIVE_DEPTH[self.schema_version]
        if (depth >= _ArchiveDepth.COMMITMENT) != (self.commitment is not None):
            raise ValueError("OPENING_COMMITMENT_REQUIRED")
        if (depth >= _ArchiveDepth.QUALIFICATION) != bool(self.archived_qualification):
            raise ValueError("OPENING_HISTORICAL_Q_SLOTS_REQUIRED")
        self._check_publication_type(depth >= _ArchiveDepth.PUBLICATION)
        if (depth >= _ArchiveDepth.MAIN) != bool(self.archived_main):
            raise ValueError("OPENING_HISTORICAL_SLOTS_REQUIRED")
        self._check_archived_positions()
        self._check_applicants()
        return self

    def _check_publication_type(self, required):
        if required != isinstance(self.timing, PrestartEntryTiming) or required != (self.prior is not None):
            raise ValueError("OPENING_HISTORICAL_PUBLICATION_REQUIRED")

    def _check_applicants(self):
        explicit = _ARCHIVE_DEPTH[self.schema_version] >= _ArchiveDepth.NAMED_ROSTERS
        seen = set()
        for group in self.archived_slots:
            if explicit != (group.player_ids is not None):
                raise ValueError("OPENING_SLOT_ROSTER_VERSION")
            ids = group.player_ids or ()
            if seen.intersection(ids):
                raise ValueError("OPENING_SLOT_ROSTER_DUPLICATE")
            seen.update(ids)

    def _check_archived_positions(self):
        if not self.archived_main:
            if self.schema_version.endswith(".v2") != isinstance(self.timing, VariableOpeningMainTiming):
                raise ValueError("OPENING_NOTICE_TIMING_VERSION_MISMATCH")
            return
        positions = [(s.week_ordinal, s.slot) for s in self.archived_slots]
        if positions != sorted(set(positions)) or positions[0][0] < self.timing.main_open.ordinal:
            raise ValueError("OPENING_HISTORICAL_SLOT_ORDER")

    def resolved_dates(self, play):
        if self.prior is None:
            return self.timing.resolve(play)
        dates = resolve_entry_timing(self.timing, play)
        self._check_qualification_window(dates["qualification_open"].ordinal)
        close = dates["qualification_close"]
        if self.commitment:
            self._check_commitment(close, dates["final_commitment"], play)
        elif close.ordinal < 0:
            raise ValueError("OPENING_COMMITMENT_REQUIRED")
        self._check_publication_scope(close, play, dates["ranking_publication_week"])
        return dates

    def _check_publication_scope(self, close, play, publication_week):
        if not close.ordinal < self.timing.draw.ordinal < play.ordinal:
            raise ValueError("OPENING_HISTORICAL_PUBLICATION_SCOPE")
        if self.prior.effective != publication_week or self.prior.record_id == self.record_id:
            raise ValueError("OPENING_HISTORICAL_PUBLICATION_SCOPE")

    def _check_qualification_window(self, q_open):
        if not self.archived_qualification:
            if q_open != 0:
                raise ValueError("OPENING_HISTORICAL_PUBLICATION_SCOPE")
            return
        last_main = self.archived_main[-1].week_ordinal
        first_q = self.archived_qualification[0].week_ordinal
        if not last_main < q_open <= first_q:
            raise ValueError("OPENING_HISTORICAL_ENTRY_WINDOW")

    def _check_draw_position(self, close, play):
        prior_draw = _ARCHIVE_DEPTH[self.schema_version] >= _ArchiveDepth.DRAW
        if prior_draw and play.ordinal != 0:
            raise ValueError("OPENING_COMMITMENT_POSITION")
        expected_draw = -1 if prior_draw else 0
        if (close.ordinal, self.timing.draw.ordinal) != (expected_draw - 1, expected_draw):
            raise ValueError("OPENING_COMMITMENT_POSITION")

    def _check_commitment_position(self, close, deadline, play):
        self._check_draw_position(close, play)
        if close != deadline or self.commitment.effective != close:
            raise ValueError("OPENING_COMMITMENT_POSITION")
        last = self.archived_qualification[-1]
        if (last.week_ordinal, last.slot) >= (close.ordinal, self.commitment.slot):
            raise ValueError("OPENING_COMMITMENT_POSITION")

    def _check_commitment(self, close, deadline, play):
        self._check_commitment_position(close, deadline, play)
        decision = self.commitment
        if len(decision.decisions) != sum(s.count for s in self.archived_slots):
            raise ValueError("OPENING_COMMITMENT_INCOMPLETE")
        # A vacated direct place needs a separately reviewed promotion.
        if "withdraw" in decision.decisions[:sum(s.count for s in self.archived_main)]:
            raise ValueError("OPENING_MAIN_WITHDRAWAL_REQUIRES_PROMOTION")

    def bind(self, *, run_id, branch_id, event_id, version, play):
        notice = PublicAnnouncement(
            schema_version=ANNOUNCEMENT, run_id=run_id, branch_id=branch_id,
            event_id=self.event_id, edition_version=version, record_id=self.record_id,
            effective=self.timing.announcement, provenance=self.provenance,
            source_fingerprint=self.source_fingerprint,
            timing_fingerprint=canonical_hash(self.timing.model_dump(mode="json")),
        )
        if self.prior is not None:
            self.resolved_dates(play)
            return PrestartBinding(
                timing=self.timing, announcement=notice, publication=self.prior.bind(run_id, branch_id),
            ).verify(run_id=run_id, branch_id=branch_id, event_id=event_id, version=version, play=play)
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
    if source.event_id != event.event_id or overrides.get(GENERAL_GEOMETRY_KEY) != GENERAL_GEOMETRY_VERSION:
        raise ValueError("Opening notice differs from the native schedule")
    # Python equality conflates integer dates with floats and booleans in nested JSON.
    expected = source.timing.announcement.model_dump(mode="json")
    if canonical_bytes(overrides.get("native_announcement_week")) != canonical_bytes(expected):
        raise ValueError("Opening notice differs from the native schedule")
    if (source.timing.main_open.ordinal < 0) != bool(source.archived_main):
        raise ValueError("Opening notice differs from the native schedule")
    source.resolved_dates(schedule.qualification[0].week)
    return source


def _draw_source(binding):
    from beta_engine.domain.tournaments.configured_qmain import CROSS_BINDING_SCHEMA

    event = binding.source_event
    if binding.schema_version != CROSS_BINDING_SCHEMA or not binding.schedule.qualification:
        raise ValueError("Opening notice differs from the native Draw source")
    if (event.calendar_fingerprint != binding.calendar_projection_fingerprint
            or event.event_id != binding.draw_input.event_id):
        raise ValueError("Opening notice differs from the native Draw source")
    return event


def opening_week_from_draw(binding):
    event = _draw_source(binding)
    source = checked_opening_source(event, binding.schedule)
    bound = source.bind(
        run_id=binding.draw_input.run_id, branch_id=binding.draw_input.branch_id,
        event_id=event.event_id, version=binding.calendar_projection_fingerprint,
        play=binding.schedule.qualification[0].week,
    )
    if isinstance(bound, PrestartBinding):
        inputs = binding.draw_input
        references = inputs.ranking_snapshot_fingerprint, inputs.tournament_ranking_authority_fingerprint
        if references != (bound.publication.fingerprint, bound.fingerprint):
            raise ValueError("Opening Draw differs from its reviewed historical publication")
    return bound.announcement.effective
