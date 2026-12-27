"""Versioned relative two-window entry timing, reusing the existing Run clock.

No admission, eligibility, public announcement, ranking publication or persistence
authority is created here. Historical source observations are not approved rules.
"""
from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.edition_entry_timing import (
    EditionEntryTiming, PrestartEntryTiming, resolve_entry_timing,
)
from beta_engine.domain.tournaments.prestart_entry import PrestartBinding
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)


class EntryTimingTemplate(FrozenInput):
    """Integer offsets in the Run's weeks before this Edition's first play.

    The first operation can precede Main Open (e.g. a reviewed WC offer).
    Separate Main/Q references are proposal data only, never executable V1.
    """

    schema_version: Literal["entry_timing_template.v1"] = "entry_timing_template.v1"
    template_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$")
    revision: int = Field(ge=1)
    announcement_before_play_weeks: int = Field(ge=1)
    first_operation_before_play_weeks: int = Field(ge=1)
    main_open_before_play_weeks: int = Field(ge=1)
    main_duration_weeks: int = Field(ge=1)
    qualification_duration_weeks: int = Field(ge=1)
    final_commitment_before_play_weeks: int = Field(ge=1)
    draw_before_play_weeks: int = Field(ge=0)
    ranking_reference_rule: Literal[
        "single-main-close.v1",
        "single-explicit-publication.v1",
        "separate-reference-proposal.v1",
    ]
    main_ranking_publication_before_play_weeks: int | None = Field(ge=1)
    qualification_ranking_publication_before_play_weeks: int | None = Field(ge=1)

    @property
    def main_close_offset(self) -> int:
        return self.main_open_before_play_weeks - self.main_duration_weeks + 1

    @property
    def qualification_close_offset(self) -> int:
        return self.main_close_offset - self.qualification_duration_weeks

    @model_validator(mode="after")
    def validate_relative_timing(self) -> EntryTimingTemplate:
        if self.qualification_close_offset < 1:
            raise ValueError("ENTRY_MUST_FINISH_BEFORE_PLAY")
        if self.first_operation_before_play_weeks < self.main_open_before_play_weeks:
            raise ValueError("FIRST_OPERATION_AFTER_ENTRY_OPEN")
        if self.announcement_before_play_weeks <= self.first_operation_before_play_weeks:
            raise ValueError("PUBLIC_NOTICE_FULL_WEEK_REQUIRED")
        if self.final_commitment_before_play_weeks > self.main_open_before_play_weeks:
            raise ValueError("COMMITMENT_OUTSIDE_ENTRY_PROCESS")
        if self.draw_before_play_weeks > min(
            self.qualification_close_offset, self.final_commitment_before_play_weeks,
        ):
            raise ValueError("DRAW_BEFORE_ENTRY_OR_COMMITMENT")
        self._validate_reference_shape()
        return self

    def _validate_reference_shape(self) -> None:
        supplied = (
            self.main_ranking_publication_before_play_weeks is not None,
            self.qualification_ranking_publication_before_play_weeks is not None,
        )
        expected = {
            "single-main-close.v1": (False, False),
            "single-explicit-publication.v1": (True, False),
            "separate-reference-proposal.v1": (True, True),
        }
        if supplied != expected[self.ranking_reference_rule]:
            raise ValueError("RANKING_REFERENCE_EXPLICIT_SHAPE")

    @property
    def fingerprint(self) -> str:
        return canonical_hash(self.model_dump(mode="json"))


class EntryTimingEditionRef(FrozenInput):
    edition_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$")
    schedule_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    template_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$")
    template_revision: int = Field(ge=1)
    template_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


class EntryTemplateOrdinals(FrozenInput):
    """Relative plan resolved to ordinal labels; negatives require prestart evidence."""

    announcement: int
    first_operation: int
    main_open: int
    main_close: int
    qualification_open: int
    qualification_close: int
    final_commitment: int
    draw: int
    default_ranking_completed_week: int
    main_ranking_publication: int
    qualification_ranking_publication: int


EntryTimingBlocker = Literal[
    "PRESTART_BINDING_REQUIRED",
    "SEPARATE_RANKING_REFERENCES_REQUIRE_POLICY",
    "RANKING_NOT_AVAILABLE_AT_INITIAL_CUT",
]


class EntryTimingTemplateProjection(FrozenInput):
    schema_version: Literal["entry_timing_template_projection.v1"] = "entry_timing_template_projection.v1"
    template: EntryTimingTemplate
    edition: EntryTimingEditionRef
    first_play: RunWeekPosition
    nominal_ordinals: EntryTemplateOrdinals
    blockers: tuple[EntryTimingBlocker, ...]
    initial_timing: EditionEntryTiming | None
    ranking_publication_week: RunWeekPosition | None
    sporting_execution_ready: Literal[False] = False

    @property
    def fingerprint(self) -> str:
        return canonical_hash(self.model_dump(mode="json"))


def _nominal_ordinals(
    template: EntryTimingTemplate, first_play: RunWeekPosition,
) -> EntryTemplateOrdinals:
    anchor = first_play.ordinal
    main_close = anchor - template.main_close_offset
    q_close = anchor - template.qualification_close_offset
    main_reference = template.main_ranking_publication_before_play_weeks
    q_reference = template.qualification_ranking_publication_before_play_weeks
    main_publication = main_close if main_reference is None else anchor - main_reference
    q_publication = main_publication if q_reference is None else anchor - q_reference
    return EntryTemplateOrdinals(
        announcement=anchor-template.announcement_before_play_weeks,
        first_operation=anchor-template.first_operation_before_play_weeks,
        main_open=anchor-template.main_open_before_play_weeks,
        main_close=main_close,
        qualification_open=main_close+1,
        qualification_close=q_close,
        final_commitment=anchor-template.final_commitment_before_play_weeks,
        draw=anchor-template.draw_before_play_weeks,
        default_ranking_completed_week=main_close-1,
        main_ranking_publication=main_publication,
        qualification_ranking_publication=q_publication,
    )


def _timing_blockers(
    template: EntryTimingTemplate, nominal: EntryTemplateOrdinals,
) -> tuple[EntryTimingBlocker, ...]:
    blockers: list[EntryTimingBlocker] = []
    if min(nominal.model_dump().values()) < 0:
        blockers.append("PRESTART_BINDING_REQUIRED")
    if template.ranking_reference_rule == "separate-reference-proposal.v1":
        blockers.append("SEPARATE_RANKING_REFERENCES_REQUIRE_POLICY")
    late_main = nominal.main_ranking_publication > nominal.main_close
    late_q = nominal.qualification_ranking_publication > nominal.qualification_close
    if late_main or late_q:
        blockers.append("RANKING_NOT_AVAILABLE_AT_INITIAL_CUT")
    return tuple(blockers)


def _completed_week_matches(
    completed: RunWeekPosition | None, override: RunWeekPosition | None, nominal: EntryTemplateOrdinals,
) -> bool:
    if completed is not None:
        return completed.ordinal == nominal.default_ranking_completed_week
    if override is None or override.ordinal != 0 or nominal.main_close != 0:
        raise ValueError("ENTRY_LIVE_COMPLETED_WEEK_REQUIRED")
    # The explicit W1 snapshot has no completed Run week. The relative label
    # stays at Main Closing minus one even after clipping archived Main to W1.
    return nominal.default_ranking_completed_week == -1


def _checked_live_publication(
    resolved: dict, nominal: EntryTemplateOrdinals, override: RunWeekPosition | None,
) -> RunWeekPosition:
    checks = (
        "main_open", "main_close", "qualification_open", "qualification_close",
        "final_commitment",
    )
    completed = resolved["default_ranking_completed_week"]
    if not _completed_week_matches(completed, override, nominal) or any(
        resolved[name].ordinal != getattr(nominal, name) for name in checks
    ):
        raise ValueError("ENTRY_SHARED_TIMING_MISMATCH")
    publication = resolved["ranking_publication_week"]
    if publication is None or publication.ordinal != nominal.main_ranking_publication:
        raise ValueError("ENTRY_SHARED_RANKING_WEEK_MISMATCH")
    return publication


def _resolve_in_run(
    template: EntryTimingTemplate, nominal: EntryTemplateOrdinals, first_play: RunWeekPosition,
) -> tuple[EditionEntryTiming, RunWeekPosition]:
    def at(ordinal: int) -> RunWeekPosition:
        position = first_play.calendar.position_at_ordinal(ordinal)
        return RunWeekPosition(
            calendar=first_play.calendar, season_index=position.season_index,
            week=position.season_week,
        )

    override = None
    if template.main_ranking_publication_before_play_weeks is not None:
        override = at(nominal.main_ranking_publication)
    timing = EditionEntryTiming(
        main_open=at(nominal.main_open),
        main_duration_weeks=nominal.main_close - nominal.main_open + 1,
        qualification_duration_weeks=template.qualification_duration_weeks,
        final_commitment=at(nominal.final_commitment),
        ranking_publication_override=override,
    )
    resolved = resolve_entry_timing(timing, first_play)
    return timing, _checked_live_publication(resolved, nominal, override)


def project_entry_timing_template(
    *, template: EntryTimingTemplate, edition: EntryTimingEditionRef,
    schedule_fingerprint: str, first_play: RunWeekPosition,
) -> EntryTimingTemplateProjection:
    """Resolve ordinary in-Run windows without bypassing the prestart owner."""
    template = EntryTimingTemplate.model_validate(template.model_dump(round_trip=True))
    edition = EntryTimingEditionRef.model_validate(edition.model_dump(round_trip=True))
    first_play = RunWeekPosition.model_validate_json(first_play.model_dump_json())
    supplied = (
        edition.schedule_fingerprint, edition.template_id,
        edition.template_revision, edition.template_fingerprint,
    )
    if supplied != (schedule_fingerprint, template.template_id, template.revision, template.fingerprint):
        raise ValueError("ENTRY_TIMING_BINDING_MISMATCH")
    nominal = _nominal_ordinals(template, first_play)
    blockers = _timing_blockers(template, nominal)
    timing = publication = None
    if not blockers:
        timing, publication = _resolve_in_run(template, nominal, first_play)
    return EntryTimingTemplateProjection(
        template=template, edition=edition, first_play=first_play,
        nominal_ordinals=nominal, blockers=blockers,
        initial_timing=timing, ranking_publication_week=publication,
    )


def _boundary_draw(dates, play):
    cut = (dates.qualification_close, dates.final_commitment, dates.draw)
    return cut == (-1, -1, 0) or (cut == (-2, -2, -1) and play.ordinal == 0)


def _historical_publication(projection, opening):
    from beta_engine.domain.tournaments.prestart_template import project_prestart_timing

    expected = project_prestart_timing(
        template=projection.template, edition=projection.edition,
        schedule_fingerprint=projection.edition.schedule_fingerprint, first_play=projection.first_play,
    )
    dates = projection.nominal_ordinals
    if expected != opening or dates.main_close >= 0 or dates.first_operation != dates.main_open:
        raise ValueError("OPENING_HISTORICAL_PUBLICATION_SCOPE")
    if dates.qualification_close < 0 and not _boundary_draw(dates, projection.first_play):
        raise ValueError("OPENING_HISTORICAL_PUBLICATION_SCOPE")
    return expected, resolve_entry_timing(expected, projection.first_play)["ranking_publication_week"]


def resolve_announced_live_entry(projection, opening, *, archived_main=False):
    """Resolve the live suffix. Historical dates stay on the original notice."""
    from beta_engine.domain.tournaments.opening_template_package import project_opening_timing

    dates = projection.nominal_ordinals
    if (dates.main_open < 0) != archived_main:
        raise ValueError("OPENING_LIVE_MAIN_REQUIRED")
    if isinstance(opening, PrestartEntryTiming):
        return _historical_publication(projection, opening)
    expected = project_opening_timing(
        template=projection.template, edition=projection.edition,
        schedule_fingerprint=projection.edition.schedule_fingerprint, first_play=projection.first_play,
    )
    if expected != opening:
        raise ValueError("OPENING_NOTICE_TIMING_MISMATCH")
    if archived_main:
        # No synthetic command before W1. Retain every real cutoff and publication.
        dates = dates.model_copy(update={"main_open": 0})
    return _resolve_in_run(projection.template, dates, projection.first_play)


def verify_template_ranking_candidate(
    *, projection: EntryTimingTemplateProjection,
    authority: TournamentRankingSnapshotAuthority | PrestartBinding,
    run_id: str, branch_id: str, opening=None, archived_main=False,
) -> TournamentRankingSnapshotAuthority | PrestartBinding:
    """Check exact single candidate identity/week, not publication authenticity.

    The actual Run owner must still verify that the snapshot was published and
    adopted for this Entry process. No new authority or snapshot is manufactured.
    """
    publication = _checked_candidate_week(projection, opening, archived_main)
    if isinstance(opening, PrestartEntryTiming):
        verified = PrestartBinding.model_validate_json(authority.model_dump_json())
        if verified.timing != opening:
            raise ValueError("ENTRY_RANKING_CANDIDATE_MISMATCH")
        _require_candidate_scope(verified, run_id, branch_id, projection.edition.edition_id, publication)
        return verified.verify(
            run_id=run_id, branch_id=branch_id, event_id=verified.event_id,
            version=verified.announcement.edition_version, play=projection.first_play,
        )
    verified = TournamentRankingSnapshotAuthority.model_validate_json(authority.model_dump_json())
    if verified.schema_version != "tournament_ranking_snapshot_authority.v2":
        raise ValueError("ENTRY_RANKING_CANDIDATE_MISMATCH")
    _require_candidate_scope(verified, run_id, branch_id, projection.edition.edition_id, publication)
    return verified


def _require_candidate_scope(candidate, run_id, branch_id, edition_id, publication):
    observed = candidate.run_id, candidate.branch_id, candidate.event_id, candidate.ranking_week
    if observed != (run_id, branch_id, edition_id, publication):
        raise ValueError("ENTRY_RANKING_CANDIDATE_MISMATCH")


def _checked_candidate_week(projection, opening, archived_main):
    checked = project_entry_timing_template(
        template=projection.template, edition=projection.edition,
        schedule_fingerprint=projection.edition.schedule_fingerprint,
        first_play=projection.first_play,
    )
    if checked != projection:
        raise ValueError("ENTRY_PROJECTION_MISMATCH")
    publication = checked.ranking_publication_week
    if opening is not None:
        _, publication = resolve_announced_live_entry(checked, opening, archived_main=archived_main)
    elif checked.blockers or publication is None:
        raise ValueError("ENTRY_TIMING_BLOCKED")
    return publication
