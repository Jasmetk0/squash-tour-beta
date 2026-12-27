"""Canonical ranking-snapshot field cuts and pre-draw withdrawal repair."""

from __future__ import annotations

from typing import TYPE_CHECKING, Iterable, Literal

if TYPE_CHECKING:
    from beta_engine.domain.tournaments.phase_rankings import EntryPublications

from pydantic import Field, model_validator

from beta_engine.domain.canonical_records import ascii_hash, ascii_model_hash
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.tournaments.bracket_diagnostics import (
    TournamentBracketDiagnostic,
    main_bracket_diagnostics,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)


def _entry_publications(authority):
    from beta_engine.domain.tournaments.phase_rankings import EntryPublications

    if isinstance(authority, EntryPublications):
        checked = EntryPublications.model_validate_json(authority.model_dump_json())
        return checked, checked.main, checked.qualification
    return authority, authority, authority


def _withdrawal_ids(values: Iterable[str]) -> tuple[str, ...]:
    # The IDs "a", "b", and "ab" can all exist in a single field. A scalar
    # must never be treated as an iterable of separate player IDs.
    if isinstance(values, (str, bytes, bytearray)):
        raise ValueError("Pre-draw withdrawal requires a collection of player IDs")
    unique = set()
    for player_id in values:
        if not isinstance(player_id, str) or not player_id:
            raise ValueError("Pre-draw withdrawal requires non-empty player IDs")
        unique.add(player_id)
    return tuple(sorted(unique))


EntryWindow = Literal["main", "qualification"]
FieldResolutionMode = Literal["initial", "pre_draw_repair"]
EntryFieldGeometry = Literal["classic_bracket", "fixed_participant_field"]
EntryFieldSourceKind = Literal[
    "ranking_applications",
    "finals_participant_selection",
    "finals_effective_participant_state",
]


class TournamentEntryApplication(FrozenInput):
    """Caller-resolved active application evidence for one Tournament Edition.

    This model deliberately does not decide application eligibility, deadlines,
    commitments or AI behavior. Those are upstream authorities. It only preserves
    the facts needed by the canonical ranking cut, including the Main-vs-
    Qualification entry window and the stable NR ordering evidence required by
    the Master Vision.
    """

    application_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    event_id: str = Field(min_length=1)
    player_id: str = Field(min_length=1)
    entry_window: EntryWindow
    decision_slot_ordinal: int = Field(ge=1)
    nr_tie_break_token: str = Field(min_length=1)
    eligible: bool = True


class TournamentEntryFieldCapacity(FrozenInput):
    geometry_kind: EntryFieldGeometry = Field(
        default="classic_bracket",
        exclude_if=lambda value: value == "classic_bracket",
    )
    main_draw_size: int = Field(ge=1, le=128)
    qualification_draw_size: int = Field(default=0, ge=0)
    qualifier_spots: int = Field(default=0, ge=0)
    wild_card_slots: int = Field(default=0, ge=0)
    bye_slots: int = Field(default=0, ge=0)

    @classmethod
    def for_main_entrant_count(
        cls,
        *,
        main_entrant_count: int,
        qualification_draw_size: int = 0,
        qualifier_spots: int = 0,
        wild_card_slots: int = 0,
    ) -> "TournamentEntryFieldCapacity":
        """Derive classic Main bracket capacity and explicit BYEs from entrants."""

        if main_entrant_count < 2:
            raise ValueError("Classic Main Draw requires at least two entrants")
        if main_entrant_count > 128:
            raise ValueError(
                "Classic Main Draw supports at most 128 entrants in the current version"
            )
        reserved_non_bye = qualifier_spots + wild_card_slots
        if reserved_non_bye > main_entrant_count:
            raise ValueError(
                "Qualifier and Wild Card slots exceed requested Main entrants"
            )
        bracket_capacity = 1 << (main_entrant_count - 1).bit_length()
        return cls(
            main_draw_size=bracket_capacity,
            qualification_draw_size=qualification_draw_size,
            qualifier_spots=qualifier_spots,
            wild_card_slots=wild_card_slots,
            bye_slots=bracket_capacity - main_entrant_count,
        )

    @model_validator(mode="after")
    def validate_capacity(self) -> "TournamentEntryFieldCapacity":
        reserved = self.qualifier_spots + self.wild_card_slots + self.bye_slots
        if reserved > self.main_draw_size:
            raise ValueError("Reserved Main Draw slots exceed Main Draw capacity")
        if self.geometry_kind == "classic_bracket":
            if self.main_draw_size < 2 or self.main_draw_size & (self.main_draw_size - 1):
                raise ValueError(
                    "Classic Main Draw capacity must be one of 2, 4, 8, 16, 32, 64, 128"
                )
        else:
            if (
                self.qualification_draw_size
                or self.qualifier_spots
                or self.wild_card_slots
                or self.bye_slots
            ):
                raise ValueError(
                    "Fixed participant field cannot reserve Qualification, Wild Card or BYE slots"
                )
        return self

    @property
    def main_diagnostics(self) -> tuple[TournamentBracketDiagnostic, ...]:
        """Derived Admin diagnostics; not persisted and not part of field identity."""

        if self.geometry_kind != "classic_bracket":
            return ()
        entrant_count = self.main_draw_size - self.bye_slots
        return main_bracket_diagnostics(
            entrant_count=entrant_count,
            bracket_capacity=self.main_draw_size,
            bye_count=self.bye_slots,
        )

    @property
    def direct_main_slots(self) -> int:
        return (
            self.main_draw_size
            - self.qualifier_spots
            - self.wild_card_slots
            - self.bye_slots
        )


class MainReservationStamp(FrozenInput):
    """Pin the reviewed allocation and distinguish reserved entrants from ranking admissions."""
    projection_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    assigned_player_ids: tuple[str, ...] = Field(max_length=128)

    @model_validator(mode="after")
    def check_assigned(self):
        if self.assigned_player_ids != tuple(sorted(set(self.assigned_player_ids))):
            raise ValueError("MAIN_RESERVATION_STAMP_ORDER")
        return self


class TournamentEntryField(FrozenInput):
    schema_version: Literal[
        "tournament_entry_field.v1",
        "tournament_entry_field.v2",
        "tournament_entry_field.v3",
        "tournament_entry_field.v4",
    ] = "tournament_entry_field.v1"
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    event_id: str = Field(min_length=1)
    mode: FieldResolutionMode
    capacity: TournamentEntryFieldCapacity
    source_kind: EntryFieldSourceKind = Field(
        default="ranking_applications",
        exclude_if=lambda value: value == "ranking_applications",
    )
    tournament_ranking_authority_fingerprint: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$"
    )
    ranking_snapshot_fingerprint: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$"
    )
    finals_participant_selection_fingerprint: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
        exclude_if=lambda value: value is None,
    )
    finals_effective_participant_state_fingerprint: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
        exclude_if=lambda value: value is None,
    )
    finals_race_snapshot_fingerprint: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
        exclude_if=lambda value: value is None,
    )
    finals_target_season_index: int | None = Field(
        default=None,
        ge=0,
        le=49,
        exclude_if=lambda value: value is None,
    )
    seed_order_player_ids: tuple[str, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )
    applications_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    # Direct to Main includes assigned places, but never WC or Q winners.
    main_reservation: MainReservationStamp | None = Field(default=None, exclude_if=lambda value: value is None)
    direct_main_player_ids: tuple[str, ...] = ()
    qualification_player_ids: tuple[str, ...] = ()
    below_qualification_cut_player_ids: tuple[str, ...] = ()
    withdrawn_player_ids: tuple[str, ...] = ()
    base_field_fingerprint: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$"
    )

    @model_validator(mode="after")
    def validate_partition(self) -> "TournamentEntryField":
        if (self.schema_version == "tournament_entry_field.v4") != (self.main_reservation is not None):
            raise ValueError("MAIN_RESERVATION_FIELD_VERSION")
        if self.main_reservation is not None and (
            self.source_kind != "ranking_applications"
            or not set(self.main_reservation.assigned_player_ids).issubset(self.direct_main_player_ids)
        ):
            raise ValueError("MAIN_RESERVATION_FIELD_SCOPE")
        partitions = (
            self.direct_main_player_ids,
            self.qualification_player_ids,
            self.below_qualification_cut_player_ids,
        )
        ids = [player_id for group in partitions for player_id in group]
        if len(ids) != len(set(ids)):
            raise ValueError("Tournament field contains a player more than once")
        if set(ids) & set(self.withdrawn_player_ids):
            raise ValueError("Withdrawn player remains in active tournament field")
        if len(set(self.withdrawn_player_ids)) != len(self.withdrawn_player_ids):
            raise ValueError("Withdrawn player identities must be unique")
        if len(self.direct_main_player_ids) > self.capacity.direct_main_slots:
            raise ValueError("Direct Main Draw field exceeds capacity")
        if len(self.qualification_player_ids) > self.capacity.qualification_draw_size:
            raise ValueError("Qualification field exceeds capacity")
        if self.mode == "initial" and self.base_field_fingerprint is not None:
            raise ValueError("Initial field cannot reference a predecessor field")
        if self.mode == "pre_draw_repair" and self.base_field_fingerprint is None:
            raise ValueError("Pre-draw repair requires predecessor field identity")

        if self.source_kind == "ranking_applications":
            if (
                self.tournament_ranking_authority_fingerprint is None
                or self.ranking_snapshot_fingerprint is None
            ):
                raise ValueError(
                    "Ranking/Application Entry Field requires Ranking Snapshot authority"
                )
            if (
                self.finals_participant_selection_fingerprint is not None
                or self.finals_effective_participant_state_fingerprint is not None
                or self.finals_race_snapshot_fingerprint is not None
                or self.finals_target_season_index is not None
                or self.seed_order_player_ids
            ):
                raise ValueError(
                    "Ranking/Application Entry Field cannot carry Finals selection authority"
                )
        else:
            if (
                self.tournament_ranking_authority_fingerprint is not None
                or self.ranking_snapshot_fingerprint is not None
            ):
                raise ValueError(
                    "Finals participant Entry Field cannot depend on Official Ranking authority"
                )
            if (
                self.finals_participant_selection_fingerprint is None
                or self.finals_race_snapshot_fingerprint is None
                or self.finals_target_season_index is None
            ):
                raise ValueError(
                    "Finals participant Entry Field requires frozen participant/Race authority"
                )
            if self.capacity.geometry_kind != "fixed_participant_field":
                raise ValueError(
                    "Finals participant Entry Field requires fixed participant geometry"
                )
            if self.source_kind == "finals_participant_selection":
                if self.schema_version != "tournament_entry_field.v2":
                    raise ValueError(
                        "Initial Finals participant Entry Field requires tournament_entry_field.v2"
                    )
                if self.finals_effective_participant_state_fingerprint is not None:
                    raise ValueError(
                        "Initial Finals participant Entry Field cannot carry effective-state authority"
                    )
                if self.mode != "initial":
                    raise ValueError(
                        "Initial Finals participant Entry Field cannot be a repair version"
                    )
                if self.withdrawn_player_ids:
                    raise ValueError(
                        "Initial Finals participant Entry Field contains no withdrawn players"
                    )
            else:
                if self.schema_version != "tournament_entry_field.v3":
                    raise ValueError(
                        "Effective Finals participant Entry Field requires tournament_entry_field.v3"
                    )
                if self.finals_effective_participant_state_fingerprint is None:
                    raise ValueError(
                        "Effective Finals Entry Field requires effective participant-state authority"
                    )
            if self.qualification_player_ids or self.below_qualification_cut_player_ids:
                raise ValueError(
                    "Finals participant Entry Field contains only confirmed participants"
                )
            if self.seed_order_player_ids != self.direct_main_player_ids:
                raise ValueError(
                    "Finals Entry Field seed order must equal frozen Race-selected participant order"
                )
            if len(self.direct_main_player_ids) != self.capacity.main_draw_size:
                raise ValueError(
                    "Finals Entry Field must exactly fill configured participant capacity"
                )
            if self.applications_fingerprint != _fingerprint([]):
                raise ValueError(
                    "Finals participant Entry Field cannot fabricate application evidence"
                )
        return self

    @property
    def source_authority_fingerprint(self) -> str:
        if self.source_kind == "ranking_applications":
            assert self.tournament_ranking_authority_fingerprint is not None
            return self.tournament_ranking_authority_fingerprint
        if self.source_kind == "finals_effective_participant_state":
            assert self.finals_effective_participant_state_fingerprint is not None
            return self.finals_effective_participant_state_fingerprint
        assert self.finals_participant_selection_fingerprint is not None
        return self.finals_participant_selection_fingerprint

    @property
    def active_main_entrant_count(self) -> int:
        """Current non-BYE Main entrants represented by this field.

        Direct players are materialized identities. Qualification and Wild Card
        capacity remains reserved as future Main entrants until those authorities
        resolve the exact identities.
        """

        return (
            len(self.direct_main_player_ids)
            + self.capacity.qualifier_spots
            + self.capacity.wild_card_slots
        )

    @property
    def effective_main_bye_count(self) -> int:
        """Current Main vacancies that will be represented as BYEs if unresolved."""

        return self.capacity.main_draw_size - self.active_main_entrant_count

    @property
    def main_diagnostics(self) -> tuple[TournamentBracketDiagnostic, ...]:
        """Derived Admin warnings for the *current* field, never persisted."""

        if self.capacity.geometry_kind != "classic_bracket":
            return ()
        entrant_count = self.active_main_entrant_count
        if entrant_count < 2:
            # The bracket itself cannot execute below two entrants. Keep inspection
            # readable; hard validity remains owned by the draw-generation boundary.
            return ()
        return main_bracket_diagnostics(
            entrant_count=entrant_count,
            bracket_capacity=self.capacity.main_draw_size,
            bye_count=self.effective_main_bye_count,
        )

    @property
    def fingerprint(self) -> str:
        return ascii_model_hash(self)


class TournamentEntryFieldResolver:
    """Resolve ranking-derived field positions without inventing lifecycle policy."""

    @classmethod
    def build_initial(
        cls,
        *,
        authority: TournamentRankingSnapshotAuthority | EntryPublications,
        applications: Iterable[TournamentEntryApplication],
        capacity: TournamentEntryFieldCapacity,
    ) -> TournamentEntryField:
        return cls._initial_field(authority, applications, capacity, None)

    @classmethod
    def _initial_field(cls, authority, applications, capacity, reservation):
        authority, main, qualifying = _entry_publications(authority)
        apps = cls._canonical_applications(authority, applications)
        applications_fp = cls._applications_fingerprint(apps)
        eligible = tuple(app for app in apps if app.eligible)
        cls._validate_nr_tokens(main, eligible)
        if qualifying is not main:
            cls._validate_nr_tokens(qualifying, eligible)

        main_window = tuple(
            app for app in eligible if app.entry_window == "main"
        )
        qualification_window = tuple(
            app for app in eligible if app.entry_window == "qualification"
        )
        ordered_main = cls._ranked(main, main_window)
        direct, remaining_main = cls._main_cut(ordered_main, capacity.direct_main_slots, reservation)

        qualification_pool = cls._ranked(
            qualifying, (*remaining_main, *qualification_window)
        )
        qualification = qualification_pool[: capacity.qualification_draw_size]
        below_qualification_cut = qualification_pool[capacity.qualification_draw_size :]

        return TournamentEntryField(
            run_id=authority.run_id,
            branch_id=authority.branch_id,
            event_id=authority.event_id,
            mode="initial",
            schema_version="tournament_entry_field.v4" if reservation else "tournament_entry_field.v1",
            main_reservation=reservation,
            capacity=capacity,
            tournament_ranking_authority_fingerprint=authority.fingerprint,
            ranking_snapshot_fingerprint=authority.ranking_snapshot_fingerprint,
            applications_fingerprint=applications_fp,
            direct_main_player_ids=tuple(app.player_id for app in direct),
            qualification_player_ids=tuple(
                app.player_id for app in qualification
            ),
            below_qualification_cut_player_ids=tuple(
                app.player_id for app in below_qualification_cut
            ),
        )

    @staticmethod
    def _main_cut(ordered, slots, reservation):
        if reservation is None or not reservation.assigned_player_ids:
            return ordered[:slots], ordered[slots:]
        assigned = set(reservation.assigned_player_ids)
        admitted = assigned.union(app.player_id for app in ordered[:slots - len(assigned)])
        return (tuple(app for app in ordered if app.player_id in admitted),
                tuple(app for app in ordered if app.player_id not in admitted))

    @classmethod
    def build_from_finals_participant_selection(
        cls,
        *,
        selection,
    ) -> TournamentEntryField:
        """Materialize the frozen Finals selected field without inventing applications.

        Participant order is already authoritative Race order from the Finals selection
        snapshot. This adapter deliberately does not consult Official Ranking and does not
        choose a tournament format; it only feeds the selected identities/order into the
        shared Tournament Preparation Entry Field boundary.
        """

        player_ids = tuple(player.player_id for player in selection.participants)
        if len(player_ids) != selection.participant_capacity:
            raise ValueError(
                "Finals participant selection does not exactly fill configured capacity"
            )
        if tuple(player.seed for player in selection.participants) != tuple(
            range(1, len(selection.participants) + 1)
        ):
            raise ValueError("Finals participant selection seed order is not canonical")
        return TournamentEntryField(
            schema_version="tournament_entry_field.v2",
            run_id=selection.run_id,
            branch_id=selection.branch_id,
            event_id=selection.finals_event_id,
            mode="initial",
            capacity=TournamentEntryFieldCapacity(
                geometry_kind="fixed_participant_field",
                main_draw_size=selection.participant_capacity,
            ),
            source_kind="finals_participant_selection",
            finals_participant_selection_fingerprint=selection.fingerprint,
            finals_race_snapshot_fingerprint=selection.race_snapshot_fingerprint,
            finals_target_season_index=selection.target_season_index,
            seed_order_player_ids=player_ids,
            applications_fingerprint=_fingerprint([]),
            direct_main_player_ids=player_ids,
        )

    @classmethod
    def build_from_finals_effective_participant_state(
        cls,
        *,
        state,
        previous: TournamentEntryField | None = None,
    ) -> TournamentEntryField:
        """Materialize one accepted Finals replacement state into shared Entry authority."""

        player_ids = tuple(player.player_id for player in state.participants)
        if len(player_ids) != state.participant_capacity:
            raise ValueError(
                "Effective Finals participant state does not preserve configured capacity"
            )
        if tuple(player.seed for player in state.participants) != tuple(
            range(1, len(state.participants) + 1)
        ):
            raise ValueError("Effective Finals participant seed order is not canonical")
        if previous is not None:
            if previous.source_kind not in {
                "finals_participant_selection",
                "finals_effective_participant_state",
            }:
                raise ValueError(
                    "Effective Finals Entry Field predecessor is not Finals authority"
                )
            if (previous.run_id, previous.branch_id, previous.event_id) != (
                state.run_id,
                state.branch_id,
                state.finals_event_id,
            ):
                raise ValueError(
                    "Effective Finals Entry Field predecessor scope mismatch"
                )
            if previous.finals_target_season_index != state.target_season_index:
                raise ValueError(
                    "Effective Finals Entry Field predecessor season mismatch"
                )
        return TournamentEntryField(
            schema_version="tournament_entry_field.v3",
            run_id=state.run_id,
            branch_id=state.branch_id,
            event_id=state.finals_event_id,
            mode="initial" if previous is None else "pre_draw_repair",
            capacity=TournamentEntryFieldCapacity(
                geometry_kind="fixed_participant_field",
                main_draw_size=state.participant_capacity,
            ),
            source_kind="finals_effective_participant_state",
            finals_participant_selection_fingerprint=(
                state.initial_selection_fingerprint
            ),
            finals_effective_participant_state_fingerprint=state.fingerprint,
            finals_race_snapshot_fingerprint=state.race_snapshot_fingerprint,
            finals_target_season_index=state.target_season_index,
            seed_order_player_ids=player_ids,
            applications_fingerprint=_fingerprint([]),
            direct_main_player_ids=player_ids,
            withdrawn_player_ids=state.withdrawn_player_ids,
            base_field_fingerprint=previous.fingerprint if previous is not None else None,
        )

    @classmethod
    def repair_pre_draw(
        cls,
        *,
        authority: TournamentRankingSnapshotAuthority | EntryPublications,
        applications: Iterable[TournamentEntryApplication],
        previous: TournamentEntryField,
        withdrawn_player_ids: Iterable[str],
    ) -> TournamentEntryField:
        authority, main, qualifying = _entry_publications(authority)
        apps = cls._canonical_applications(authority, applications)
        applications_fp = cls._applications_fingerprint(apps)
        if previous.main_reservation is not None or previous.schema_version == "tournament_entry_field.v4":
            previous = TournamentEntryField.model_validate_json(previous.model_dump_json())
        cls._validate_previous(
            authority=authority,
            previous=previous,
            applications_fingerprint=applications_fp,
        )
        eligible = tuple(app for app in apps if app.eligible)
        cls._validate_nr_tokens(main, eligible)
        if qualifying is not main:
            cls._validate_nr_tokens(qualifying, eligible)
        apps_by_player = {app.player_id: app for app in eligible}

        active_before = set(
            previous.direct_main_player_ids
            + previous.qualification_player_ids
            + previous.below_qualification_cut_player_ids
        )
        already_withdrawn = set(previous.withdrawn_player_ids)
        requested = _withdrawal_ids(withdrawn_player_ids)
        unknown = [
            player_id
            for player_id in requested
            if player_id not in active_before and player_id not in already_withdrawn
        ]
        if unknown:
            raise ValueError(
                "Pre-draw withdrawal references player outside predecessor field: "
                + ", ".join(unknown)
            )
        newly_withdrawn = tuple(
            player_id for player_id in requested if player_id not in already_withdrawn
        )
        if not newly_withdrawn:
            return previous

        if previous.main_reservation and set(newly_withdrawn).intersection(
            previous.main_reservation.assigned_player_ids,
        ):
            raise ValueError("MAIN_RESERVATION_WITHDRAWAL_REQUIRES_REVIEW")
        withdrawn = already_withdrawn | set(newly_withdrawn)
        previous_main = set(previous.direct_main_player_ids)
        withdrawn_from_main = sum(
            player_id in previous_main for player_id in newly_withdrawn
        )
        surviving_main = [
            apps_by_player[player_id]
            for player_id in previous.direct_main_player_ids
            if player_id not in withdrawn
        ]
        candidate_pool = cls._ranked(
            qualifying,
            tuple(
                apps_by_player[player_id]
                for player_id in (
                    previous.qualification_player_ids
                    + previous.below_qualification_cut_player_ids
                )
                if player_id not in withdrawn
            ),
        )

        promoted = candidate_pool[:withdrawn_from_main]
        remaining = candidate_pool[withdrawn_from_main:]
        qualification_target = len(previous.qualification_player_ids)
        qualification = remaining[:qualification_target]
        below_qualification_cut = remaining[qualification_target:]

        direct = cls._ranked(main, (*surviving_main, *promoted))
        return TournamentEntryField(
            run_id=authority.run_id,
            branch_id=authority.branch_id,
            event_id=authority.event_id,
            mode="pre_draw_repair",
            schema_version="tournament_entry_field.v4" if previous.main_reservation else "tournament_entry_field.v1",
            main_reservation=previous.main_reservation,
            capacity=previous.capacity,
            tournament_ranking_authority_fingerprint=authority.fingerprint,
            ranking_snapshot_fingerprint=authority.ranking_snapshot_fingerprint,
            applications_fingerprint=applications_fp,
            direct_main_player_ids=tuple(app.player_id for app in direct),
            qualification_player_ids=tuple(
                app.player_id for app in qualification
            ),
            below_qualification_cut_player_ids=tuple(
                app.player_id for app in below_qualification_cut
            ),
            withdrawn_player_ids=tuple(sorted(withdrawn)),
            base_field_fingerprint=previous.fingerprint,
        )

    @classmethod
    def review_main_priority(
        cls, *, authority: TournamentRankingSnapshotAuthority,
        applications: Iterable[TournamentEntryApplication],
    ) -> tuple[tuple[str, ...], str]:
        """Eligible Main order before any seat allocation, and identity of the complete application set."""
        apps = cls._canonical_applications(authority, applications)
        eligible = tuple(app for app in apps if app.eligible)
        cls._validate_nr_tokens(authority, eligible)
        ranked = cls._ranked(authority, (app for app in eligible if app.entry_window == "main"))
        return tuple(app.player_id for app in ranked), cls._applications_fingerprint(apps)

    @staticmethod
    def _canonical_applications(
        authority: TournamentRankingSnapshotAuthority | EntryPublications,
        applications: Iterable[TournamentEntryApplication],
    ) -> tuple[TournamentEntryApplication, ...]:
        apps = tuple(
            TournamentEntryApplication.model_validate_json(app.model_dump_json())
            for app in applications
        )
        application_ids = [app.application_id for app in apps]
        player_ids = [app.player_id for app in apps]
        if len(application_ids) != len(set(application_ids)):
            raise ValueError("Duplicate Tournament Entry/Application identity")
        if len(player_ids) != len(set(player_ids)):
            raise ValueError("More than one active application exists for one player")
        for app in apps:
            if (app.run_id, app.branch_id, app.event_id) != (
                authority.run_id,
                authority.branch_id,
                authority.event_id,
            ):
                raise ValueError("Tournament application scope differs from ranking authority")
        return tuple(sorted(apps, key=lambda app: app.application_id))

    @classmethod
    def _ranked(
        cls,
        authority: TournamentRankingSnapshotAuthority,
        applications: Iterable[TournamentEntryApplication],
    ) -> tuple[TournamentEntryApplication, ...]:
        rank_by_player = {
            row.player_id: row.rank
            for row in authority.ranking_snapshot.rows
        }

        return tuple(sorted(applications, key=lambda app: cls.entry_priority_key(rank_by_player, app)))

    @staticmethod
    def entry_priority_key(rank_by_player, app: TournamentEntryApplication):
        """One canonical Main/Q priority key for a Ranked or NR application."""
        rank = rank_by_player.get(app.player_id)
        if rank is not None:
            return (0, rank, 0, "")
        return (1, app.decision_slot_ordinal, 0, app.nr_tie_break_token)

    @staticmethod
    def _validate_nr_tokens(
        authority: TournamentRankingSnapshotAuthority,
        applications: Iterable[TournamentEntryApplication],
    ) -> None:
        ranked = {
            row.player_id for row in authority.ranking_snapshot.rows
        }
        nr_tokens = [
            app.nr_tie_break_token
            for app in applications
            if app.player_id not in ranked
        ]
        if len(nr_tokens) != len(set(nr_tokens)):
            raise ValueError(
                "NR Tournament Entry/Application tie-break tokens must be unique"
            )

    @staticmethod
    def _applications_fingerprint(
        applications: tuple[TournamentEntryApplication, ...],
    ) -> str:
        return _fingerprint(
            [app.model_dump(mode="json") for app in applications]
        )

    @staticmethod
    def _validate_previous(
        *,
        authority: TournamentRankingSnapshotAuthority | EntryPublications,
        previous: TournamentEntryField,
        applications_fingerprint: str,
    ) -> None:
        if (previous.run_id, previous.branch_id, previous.event_id) != (
            authority.run_id,
            authority.branch_id,
            authority.event_id,
        ):
            raise ValueError("Predecessor tournament field scope differs")
        if (
            previous.tournament_ranking_authority_fingerprint
            != authority.fingerprint
            or previous.ranking_snapshot_fingerprint
            != authority.ranking_snapshot_fingerprint
        ):
            raise ValueError("Predecessor tournament field ranking authority changed")
        if previous.applications_fingerprint != applications_fingerprint:
            raise ValueError(
                "Pre-draw repair application set changed; rebuild the field explicitly"
            )


def _fingerprint(value: object) -> str:
    return ascii_hash(value)
