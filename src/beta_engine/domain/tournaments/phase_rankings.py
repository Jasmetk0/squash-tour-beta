"""Opt-in ranking publications by role. Entry can close before seed lists exist."""
from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_timing_template import (
    EntryTimingTemplateProjection, project_entry_timing_template,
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

    def publication_roles(self, timing):
        """Positions in the Run calendar, independent of the order of the four dates."""
        if timing.template.fingerprint != self.timing_template_fingerprint:
            raise ValueError("PHASE_RANKING_TIMING")
        first = timing.first_play.ordinal
        dates = timing.nominal_ordinals
        return {
            "main_entry": dates.main_ranking_publication,
            "qualification_entry": dates.qualification_ranking_publication,
            "main_seed": first - self.main_seed_before_play_weeks,
            "qualification_seed": first - self.qualification_seed_before_play_weeks,
        }

    @property
    def requires_reviewed_places(self):
        return self.schema_version == "phase_rankings.v2"

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))


def _verify_publications(first, scope, references):
    seen = {}
    for authority, ordinal in references:
        if (authority.run_id, authority.branch_id, authority.event_id) != scope:
            raise ValueError("PHASE_RANKING_SCOPE")
        week = authority.ranking_week
        if (not isinstance(week, RunWeekPosition) or week.calendar != first.calendar
                or week.ordinal != ordinal):
            raise ValueError("PHASE_RANKING_WEEK")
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
        roles = self.policy.publication_roles(self.timing)
        return roles["main_seed"], roles["qualification_seed"]

    @model_validator(mode="after")
    def verify_entry(self) -> EntryPublications:
        p = self.timing
        expected = project_entry_timing_template(
            template=p.template, edition=p.edition, first_play=p.first_play,
            schedule_fingerprint=p.edition.schedule_fingerprint,
        )
        if (self.policy.timing_template_fingerprint != p.template.fingerprint
                or expected != p or p.blockers != ("SEPARATE_RANKING_REFERENCES_REQUIRE_POLICY",)):
            raise ValueError("PHASE_RANKING_TIMING")
        if any(not 0 <= date <= p.nominal_ordinals.draw for date in self.seed_dates()):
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

    def lucky_loser_publication(self):
        role = self.entry.policy.lucky_loser_reference
        if role is None:
            raise ValueError("LL_EXPLICIT_RANKING_ROLE_REQUIRED")
        return {"main_entry": self.entry.main, "qualification_entry": self.entry.qualification,
                "main_seed": self.main_seed, "qualification_seed": self.qualification_seed}[role]

    def ordered_qualification(self, players):
        ranks = {row.player_id: row.rank for row in self.qualification_seed.ranking_snapshot.rows}
        # Equal/unranked players retain the frozen admission order.
        return tuple(sorted(players, key=lambda pid: (ranks.get(pid) is None, ranks.get(pid))))
