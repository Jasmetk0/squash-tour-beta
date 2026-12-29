"""Opt-in ranking publications by role. Entry can close before seed lists exist."""
from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_timing_template import (
    EntryTemplateOrdinals, EntryTimingTemplateProjection, project_entry_timing_template,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)


class PhaseRankingTemplate(FrozenInput):
    """v1 is direct only. v2 reserves reviewed places before seed lists are applied."""

    schema_version: Literal["phase_rankings.v1", "phase_rankings.v2"]
    template_id: str = Field(min_length=1)
    revision: int = Field(ge=1)
    timing_template_fingerprint: str = Field(min_length=1)
    main_seed_before_play_weeks: int = Field(ge=0)
    qualification_seed_before_play_weeks: int = Field(ge=0)
    promotion_order: Literal["qualification-list.v1"]
    lucky_loser_reference: Literal["main_entry", "qualification_entry", "main_seed", "qualification_seed"] | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )

    @property
    def requires_reviewed_places(self):
        return self.schema_version == "phase_rankings.v2"

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))


def _seed_dates(policy, first):
    main, qualification = policy.main_seed_before_play_weeks, policy.qualification_seed_before_play_weeks
    if type(main) is not int or type(qualification) is not int:
        raise ValueError("PHASE_RANKING_SEED_DATE")
    return first.ordinal - main, first.ordinal - qualification


def checked_phase_ordinals(policy, projection):
    """Check the authored dates before either the Entry or Draw table lookup."""
    dates = projection.nominal_ordinals
    # In-memory copies can bypass strict parsing. True and 1.0 alias week 1.
    if any(type(getattr(dates, field)) is not int for field in EntryTemplateOrdinals.model_fields):
        raise ValueError("PHASE_RANKING_TIMING")
    expected = project_entry_timing_template(
        template=projection.template, edition=projection.edition, first_play=projection.first_play,
        schedule_fingerprint=projection.edition.schedule_fingerprint,
    )
    if (policy.timing_template_fingerprint != projection.template.fingerprint
            or expected != projection or projection.blockers != ("SEPARATE_RANKING_REFERENCES_REQUIRE_POLICY",)):
        raise ValueError("PHASE_RANKING_TIMING")
    return dates, _seed_dates(policy, projection.first_play)


def _verify_publications(first, scope, references):
    seen = {}
    for authority, ordinal in references:
        if (authority.run_id, authority.branch_id, authority.event_id) != scope:
            raise ValueError("PHASE_RANKING_SCOPE")
        week = authority.ranking_week
        if (not isinstance(week, RunWeekPosition) or week.calendar != first.calendar
                or week.ordinal != ordinal):
            raise ValueError("PHASE_RANKING_WEEK")
        # An enclosing model_copy can leave the authority's original week
        # attached to a snapshot taken from a different branch or publication.
        authority.validate_scope_and_week()
        fingerprint = authority.ranking_snapshot_fingerprint
        if seen.setdefault(ordinal, fingerprint) != fingerprint:
            raise ValueError("PHASE_RANKING_PUBLICATION_CONFLICT")


class EntryPublications(FrozenInput):
    policy: PhaseRankingTemplate
    timing: EntryTimingTemplateProjection
    main: TournamentRankingSnapshotAuthority
    qualification: TournamentRankingSnapshotAuthority

    @property
    def run_id(self):
        return self.main.run_id

    @property
    def branch_id(self):
        return self.main.branch_id

    @property
    def event_id(self):
        return self.timing.edition.edition_id

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))

    @property
    def ranking_snapshot_fingerprint(self):
        return canonical_hash(dict(main=self.main.ranking_snapshot_fingerprint,
                                   qualification=self.qualification.ranking_snapshot_fingerprint))

    def references(self):
        dates = self.timing.nominal_ordinals
        return ((self.main, dates.main_ranking_publication),
                (self.qualification, dates.qualification_ranking_publication))

    def seed_dates(self):
        return _seed_dates(self.policy, self.timing.first_play)

    @model_validator(mode="after")
    def verify_entry(self) -> EntryPublications:
        p = self.timing
        dates, seeds = checked_phase_ordinals(self.policy, p)
        if any(not 0 <= date <= dates.draw for date in seeds):
            raise ValueError("PHASE_RANKING_SEED_DATE")
        _verify_publications(p.first_play, (self.run_id, self.branch_id, self.event_id),
                             self.references())
        return self


class DrawPublications(FrozenInput):
    entry: EntryPublications
    main_seed: TournamentRankingSnapshotAuthority
    qualification_seed: TournamentRankingSnapshotAuthority

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))

    @property
    def ranking_snapshot_fingerprint(self):
        return canonical_hash(dict(entry=self.entry.ranking_snapshot_fingerprint,
                                   main_seed=self.main_seed.ranking_snapshot_fingerprint,
                                   qualification_seed=self.qualification_seed.ranking_snapshot_fingerprint))

    @model_validator(mode="after")
    def verify_draw(self) -> DrawPublications:
        entry = self.entry
        main, qualification = entry.seed_dates()
        _verify_publications(
            entry.timing.first_play, (entry.run_id, entry.branch_id, entry.event_id),
            (*entry.references(), (self.main_seed, main), (self.qualification_seed, qualification)),
        )
        return self

    def lucky_loser_publication(self, inputs) -> TournamentRankingSnapshotAuthority:
        """Resolve the preselected table only for this exact frozen Draw Input."""
        if (inputs.tournament_ranking_authority_fingerprint != self.fingerprint
                or inputs.ranking_snapshot_fingerprint != self.ranking_snapshot_fingerprint
                or (inputs.run_id, inputs.branch_id, inputs.event_id) != (
                    self.entry.run_id, self.entry.branch_id, self.entry.event_id)):
            raise ValueError("LL_PHASE_BINDING_MISMATCH")
        role = self.entry.policy.lucky_loser_reference
        if role is None:
            raise ValueError("LL_EXPLICIT_RANKING_ROLE_REQUIRED")
        return {"main_entry": self.entry.main, "qualification_entry": self.entry.qualification,
                "main_seed": self.main_seed, "qualification_seed": self.qualification_seed}[role]

    def ordered_qualification(self, players):
        ranks = {row.player_id: row.rank for row in self.qualification_seed.ranking_snapshot.rows}
        # Equal/unranked players retain the frozen admission order.
        return tuple(sorted(players, key=lambda pid: (ranks.get(pid) is None, ranks.get(pid))))
