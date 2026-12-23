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
    EditionEntryTiming, resolve_entry_timing,
)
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
        pair = (
            self.main_ranking_publication_before_play_weeks,
            self.qualification_ranking_publication_before_play_weeks,
        )
        mode = self.ranking_reference_rule
        if (
            (mode == "single-main-close.v1" and pair != (None, None))
            or (mode == "single-explicit-publication.v1" and (pair[0] is None or pair[1] is not None))
            or (mode == "separate-reference-proposal.v1" and None in pair)
        ):
            raise ValueError("RANKING_REFERENCE_EXPLICIT_SHAPE")
        return self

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


def project_entry_timing_template(
    *, template: EntryTimingTemplate, edition: EntryTimingEditionRef,
    schedule_fingerprint: str, first_play: RunWeekPosition,
) -> EntryTimingTemplateProjection:
    """Resolve ordinary in-Run windows without bypassing the prestart owner."""
    template = EntryTimingTemplate.model_validate(template.model_dump(round_trip=True))
    edition = EntryTimingEditionRef.model_validate(edition.model_dump(round_trip=True))
    first_play = RunWeekPosition.model_validate_json(first_play.model_dump_json())
    if (
        edition.schedule_fingerprint != schedule_fingerprint
        or edition.template_id != template.template_id
        or edition.template_revision != template.revision
        or edition.template_fingerprint != template.fingerprint
    ):
        raise ValueError("ENTRY_TIMING_BINDING_MISMATCH")
    anchor = first_play.ordinal
    main_close = anchor - template.main_close_offset
    q_close = anchor - template.qualification_close_offset
    main_reference = template.main_ranking_publication_before_play_weeks
    q_reference = template.qualification_ranking_publication_before_play_weeks
    main_publication = main_close if main_reference is None else anchor - main_reference
    q_publication = main_publication if q_reference is None else anchor - q_reference
    nominal = EntryTemplateOrdinals(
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
    blockers: list[EntryTimingBlocker] = []
    if min(nominal.model_dump().values()) < 0:
        blockers.append("PRESTART_BINDING_REQUIRED")
    if template.ranking_reference_rule == "separate-reference-proposal.v1":
        blockers.append("SEPARATE_RANKING_REFERENCES_REQUIRE_POLICY")
    if main_publication > main_close or q_publication > q_close:
        blockers.append("RANKING_NOT_AVAILABLE_AT_INITIAL_CUT")

    timing = None
    publication = None
    clock = first_play.calendar
    def at(ordinal: int) -> RunWeekPosition:
        return RunWeekPosition(
            calendar=clock, season_index=ordinal // clock.weeks_per_year,
            week=ordinal % clock.weeks_per_year + 1,
        )

    if not blockers:
        timing = EditionEntryTiming(
            main_open=at(nominal.main_open),
            main_duration_weeks=template.main_duration_weeks,
            qualification_duration_weeks=template.qualification_duration_weeks,
            final_commitment=at(nominal.final_commitment),
            ranking_publication_override=at(main_publication) if main_reference is not None else None,
        )
        resolved = resolve_entry_timing(timing, first_play)
        checks = (
            "main_open", "main_close", "qualification_open", "qualification_close",
            "final_commitment", "default_ranking_completed_week",
        )
        if any(resolved[name].ordinal != getattr(nominal,name) for name in checks):
            raise ValueError("ENTRY_SHARED_TIMING_MISMATCH")
        publication = resolved["ranking_publication_week"]
        if publication is None or publication.ordinal != main_publication:
            raise ValueError("ENTRY_SHARED_RANKING_WEEK_MISMATCH")

    return EntryTimingTemplateProjection(
        template=template, edition=edition, first_play=first_play,
        nominal_ordinals=nominal, blockers=tuple(blockers),
        initial_timing=timing, ranking_publication_week=publication,
    )


def verify_template_ranking_candidate(
    *, projection: EntryTimingTemplateProjection,
    authority: TournamentRankingSnapshotAuthority,
    run_id: str, branch_id: str,
) -> TournamentRankingSnapshotAuthority:
    """Check exact single candidate identity/week, not publication authenticity.

    The actual Run owner must still verify that the snapshot was published and
    adopted for this Entry process. No new authority or snapshot is manufactured.
    """
    checked = project_entry_timing_template(
        template=projection.template, edition=projection.edition,
        schedule_fingerprint=projection.edition.schedule_fingerprint,
        first_play=projection.first_play,
    )
    if checked != projection:
        raise ValueError("ENTRY_PROJECTION_MISMATCH")
    if checked.blockers or checked.ranking_publication_week is None:
        raise ValueError("ENTRY_TIMING_BLOCKED")
    verified = TournamentRankingSnapshotAuthority.model_validate_json(authority.model_dump_json())
    if (
        verified.schema_version != "tournament_ranking_snapshot_authority.v2"
        or verified.run_id != run_id or verified.branch_id != branch_id
        or verified.event_id != checked.edition.edition_id
        or verified.ranking_week != checked.ranking_publication_week
    ):
        raise ValueError("ENTRY_RANKING_CANDIDATE_MISMATCH")
    return verified
