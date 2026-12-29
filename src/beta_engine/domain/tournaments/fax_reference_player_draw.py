"""Exact-source, real-player initial FAX Draw; no match execution or Q winners."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator
from beta_engine.domain.tournaments.fax_live_qualification import LiveFaxQualification


from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.configured_qmain import (
    CONFIGURED_SOURCES, CONFIGURED_TEMPLATES_BY_SOURCE, configured_geometry_from_event,
    reviewed_qualification_wild_card_slots, qualification_seed_rule_from_event,
)
from beta_engine.domain.tournaments.draw_authority import (
    TournamentDrawAuthority,
    TournamentDrawAuthorityBuilder,
    _build_nodes,
)
from beta_engine.domain.tournaments.draw_input_authority import (
    TEMPLATE_DRAW, TournamentDrawInputAuthority,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldCapacity
from beta_engine.domain.tournaments.fax_reference_bracket_topology import (
    build_fax_finals_bracket_topology,
    build_fax_reference_bracket_topology,
    build_synthetic_qmain_topology,
    build_configured_qmain_topology,
)
from beta_engine.domain.tournaments.models import SeasonCalendarEvent


FINALS_DRAW_INPUT_VERSIONS = frozenset({
    "tournament_draw_input_authority.v10",
    "tournament_draw_input_authority.v11",
})


def fax_reference_entry_capacity(
    event: SeasonCalendarEvent,
) -> TournamentEntryFieldCapacity:
    """Keep the source admission cut, padding only the physical Main bracket.

    In particular Platinum Q24 must not admit 32 players just because its four
    six-player sections need eight physical positions apiece at the Draw stage.
    """
    topology = build_fax_reference_bracket_topology(event)
    return TournamentEntryFieldCapacity.for_main_entrant_count(
        main_entrant_count=topology.main.source_main_entrants,
        qualification_draw_size=event.qualification_draw_size,
        qualifier_spots=event.qualifier_spots,
        wild_card_slots=event.wild_cards,
    )


class FaxReferencePlayerDraw(FrozenInput):
    """Validated source + canonical initial input/Draw, safe to inspect/replay.

    This projection is not a Saved component or proof of Entry eligibility. Its
    authorities must be loaded through their normal authenticated stores.
    """

    schema_version: Literal[
        "fax_reference_player_draw.v1", "fax_reference_player_draw.v2",
        "native_synthetic_qmain_player_draw.v1", "native_configured_qmain_player_draw.v1",
        "native_configured_qmain_player_draw.v2", "native_configured_qmain_player_draw.v3",
    ] = "fax_reference_player_draw.v1"
    source_binding_scope: Literal["current_copied_calendar_geometry"] = (
        "current_copied_calendar_geometry"
    )
    sporting_execution_ready: Literal[False] = False
    run_package_state_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    calendar_projection_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_event: SeasonCalendarEvent
    draw_input: TournamentDrawInputAuthority
    draw: TournamentDrawAuthority
    live_qualification: LiveFaxQualification | None = Field(default=None, exclude_if=lambda v: v is None)
    post_draw_revision_fingerprints: tuple[str, ...] = Field(default=(), exclude_if=lambda v: not v)

    def _validate_repaired_entrants(self) -> None:
        main_players = {
            slot.player_id for slot in self.draw.main.slots if slot.player_id is not None
        }
        expected_main = (
            set(self.draw_input.direct_main_player_ids)
            | set(self.draw_input.wild_card_player_ids)
            | set(self.draw_input.lucky_loser_player_ids)
        )
        q_players = {
            slot.player_id
            for bracket in self.draw.qualification_brackets
            for slot in bracket.slots
            if slot.player_id is not None
        }
        if (
            main_players != expected_main
            or q_players != set(self.draw_input.qualification_player_ids)
            or (main_players | q_players) & set(self.draw_input.withdrawn_player_ids)
        ):
            raise ValueError("Repaired FAX Draw entrants differ from successor Draw Input")

    def _validate_repaired_q_sections(self, *, topology, configured: bool) -> None:
        single = configured and len(topology.qualification_sections) == 1
        for bracket, section in zip(
            self.draw.qualification_brackets,
            topology.qualification_sections,
            strict=True,
        ):
            section_id, nodes = section.section_id, section.nodes
            if single:
                if section_id != "Q1" or section.qualifier_placeholder_id != "Q1":
                    raise ValueError("Configured single Qualification bracket must feed Q1")
                section_id = None
                nodes = _build_nodes(self.draw.event_id, "qualification", section.bracket_capacity)
            if (
                bracket.section_id != section_id
                or bracket.nodes != nodes
                or (single and bracket.bracket_size != section.bracket_capacity)
                or len(bracket.bye_slot_indexes) < section.unplaced_byes
            ):
                raise ValueError("Repaired FAX Qualification Draw changes source section topology")

    def _validate_repaired_draw(
        self,
        *,
        topology,
        configured: bool,
        q_wc_slots: int,
        expected_algorithm: str,
    ) -> None:
        repaired_schemas = (
            {"tournament_draw_input_authority.q_wc_repair.v1"}
            if q_wc_slots
            else {
                "tournament_draw_input_authority.v4",
                "tournament_draw_input_authority.v5",
                "tournament_draw_input_authority.v6",
                "tournament_draw_input_authority.v7",
                "tournament_draw_input_authority.v8",
                "tournament_draw_input_authority.v9",
            }
        )
        fps = self.post_draw_revision_fingerprints
        valid_fps = len(set(fps)) == len(fps) and all(
            len(fp) == 64 and all(c in "0123456789abcdef" for c in fp) for fp in fps
        )
        if (
            not valid_fps
            or self.draw_input.schema_version not in repaired_schemas
            or self.draw.draw_input_fingerprint != self.draw_input.fingerprint
            or self.draw.algorithm_version != expected_algorithm
            or self.draw.main.nodes != topology.main.nodes
            or len(self.draw.qualification_brackets) != len(topology.qualification_sections)
        ):
            raise ValueError("Repaired FAX Draw violates canonical post-draw lineage or topology")
        self._validate_repaired_entrants()
        self._validate_repaired_q_sections(topology=topology, configured=configured)

    @model_validator(mode="after")
    def validate_source_draw(self) -> FaxReferencePlayerDraw:
        finals = self.schema_version == "fax_reference_player_draw.v2"
        synthetic = self.schema_version == "native_synthetic_qmain_player_draw.v1"
        configured = self.schema_version in CONFIGURED_SOURCES
        if configured and self.source_event.template_id != CONFIGURED_TEMPLATES_BY_SOURCE[self.schema_version]:
            raise ValueError("Configured Q/Main source version differs from its declared schedule kind")
        if self.live_qualification is not None:
            if finals or synthetic or configured:
                raise ValueError("A Finals field cannot inherit live Qualification")
            self.live_qualification.verify(self)
        if finals and self.post_draw_revision_fingerprints:
            raise ValueError("Finals Draw cannot carry ordinary knockout post-draw revisions")
        if finals and self.draw_input.schema_version not in FINALS_DRAW_INPUT_VERSIONS:
            raise ValueError("Main-only FAX source requires a Finals Draw Input")
        topology = (
            build_configured_qmain_topology(self.source_event) if configured else
            build_synthetic_qmain_topology(self.source_event) if synthetic else
            build_fax_finals_bracket_topology(self.source_event) if finals else
            build_fax_reference_bracket_topology(self.source_event)
        )
        if self.draw_input.event_id != topology.source_event_id:
            raise ValueError("FAX Draw Input references another source Edition")
        q_wc_slots = reviewed_qualification_wild_card_slots(self.source_event) if configured else 0
        rule = None
        if synthetic or configured:
            capacity = TournamentEntryFieldCapacity.for_main_entrant_count(
                main_entrant_count=topology.main.source_main_entrants,
                qualification_draw_size=self.source_event.qualification_draw_size,
                qualifier_spots=self.source_event.qualifier_spots,
                wild_card_slots=topology.main.wild_card_slots,
            )
            rule = qualification_seed_rule_from_event(self.source_event) if configured else None
            if self.draw_input.qualification_seed_rule != rule:
                raise ValueError("Q_SEED_DRAW_SOURCE_MISMATCH")
            input_schema = (
                TEMPLATE_DRAW if rule is not None else
                "tournament_draw_input_authority.v13" if q_wc_slots else
                configured_geometry_from_event(self.source_event).draw_input_schema if configured else
                "tournament_draw_input_authority.v3"
            )
            if self.draw_input.qualification_wild_card_slot_count != q_wc_slots:
                raise ValueError("Native Q/Main Draw Input changes reviewed Qualification WC capacity")
            if not self.post_draw_revision_fingerprints:
                if self.draw_input.schema_version != input_schema or self.draw_input.main_seed_count != self.source_event.seeds_count:
                    raise ValueError("Native Q/Main requires its exact seeding and versioned initial Draw Input")
        else:
            capacity = (
                TournamentEntryFieldCapacity.for_main_entrant_count(
                    main_entrant_count=topology.main.source_main_entrants
                )
                if finals
                else fax_reference_entry_capacity(self.source_event)
            )
        if self.draw_input.capacity != capacity:
            raise ValueError(
                "FAX Draw Input changes source entrant/WC/BYE/Q capacities"
            )
        expected_algorithm = (
            "padded_qualification_sections.v3"
            if self.draw_input.schema_version == "tournament_draw_input_authority.v12"
            else "idealized_seed_tiers.v2"
        )
        if self.post_draw_revision_fingerprints:
            self._validate_repaired_draw(
                topology=topology,
                configured=configured,
                q_wc_slots=q_wc_slots,
                expected_algorithm=expected_algorithm,
            )
            return self
        count = len(self.draw_input.qualification_player_ids)
        expected = self.source_event.qualification_draw_size
        with_initial_byes = rule is not None and count < expected and rule.accepts_field(count, expected)
        if (
            len(self.draw_input.direct_main_player_ids)
            != topology.main.direct_main_slots
            or len(self.draw_input.wild_card_player_ids)
            != topology.main.wild_card_slots
            or (count != expected and not with_initial_byes)
        ):
            raise ValueError(
                "FAX initial Draw requires the complete real source-sized field"
            )
        if finals and self.draw_input.main_seed_count != self.source_event.seeds_count:
            raise ValueError("Finals Draw Input changes source seed count")
        allowed_initial = {"tournament_draw_input_authority.v3", "tournament_draw_input_authority.v12"}
        if configured and input_schema == TEMPLATE_DRAW:
            allowed_initial.add(TEMPLATE_DRAW)
        elif configured and q_wc_slots:
            allowed_initial.add("tournament_draw_input_authority.v13")
        if not finals and self.draw_input.schema_version not in allowed_initial:
            raise ValueError(
                "FAX initial Draw requires canonical pre-repair WC Draw Input"
            )
        if self.draw.algorithm_version != expected_algorithm:
            raise ValueError(
                "FAX initial Draw requires the matching Master-aligned algorithm"
            )
        replay = TournamentDrawAuthorityBuilder.build(
            draw_input=self.draw_input,
            command_id=self.draw.generated_by_command_id,
            algorithm_version=self.draw.algorithm_version,
        )
        if self.draw != replay:
            raise ValueError("FAX Draw does not replay exactly from its frozen input")
        if self.draw.main.nodes != topology.main.nodes:
            raise ValueError("FAX Main Draw changes source topology")
        if len(self.draw.qualification_brackets) != len(
            topology.qualification_sections
        ):
            raise ValueError("FAX Qualification Draw changes source section count")
        for bracket, section in zip(
            self.draw.qualification_brackets,
            topology.qualification_sections,
            strict=True,
        ):
            # For a single qualifier the existing Draw compiler has always
            # used an unsectioned physical bracket. Its only logical feeder is
            # Q1; accept exactly that mapping for the new configured source.
            single = configured and len(topology.qualification_sections) == 1
            section_id, nodes = section.section_id, section.nodes
            if single:
                if section_id != "Q1" or section.qualifier_placeholder_id != "Q1":
                    raise ValueError("Configured single Qualification bracket must feed Q1")
                section_id = None
                nodes = _build_nodes(self.draw.event_id, "qualification", section.bracket_capacity)
            if (
                bracket.section_id != section_id
                or bracket.nodes != nodes
                or (single and bracket.bracket_size != section.bracket_capacity)
                # Initial attendance BYEs are checked by the exact replay above.
                # Physical padding is still fixed by the nominal section topology.
                or (not with_initial_byes and len(bracket.bye_slot_indexes) != section.unplaced_byes)
            ):
                raise ValueError(
                    "FAX Qualification Draw changes source section topology/BYEs"
                )
        return self

    @property
    def fingerprint(self) -> str:
        return canonical_hash(self.model_dump(mode="json"))
