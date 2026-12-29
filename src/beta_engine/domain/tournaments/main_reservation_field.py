"""Materialize fully reconciled, eligible Main reservations at one frozen Entry cut."""
from beta_engine.domain.tournaments.entry_field import (
    MainReservationStamp, TournamentEntryField, TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.main_reservation_review import (
    MainReservationReview, MainReservationTemplate, project_main_reservations,
)
from beta_engine.domain.tournaments.ordinary_knockout_template import (
    OrdinaryKnockoutTemplate, capacity_after_main_review,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority


def checked_shortfall(authority, applications, ordinary, error):
    """A short cut carries no reservation stamp. Verify the entire field, including qualification."""
    expected = TournamentEntryFieldResolver.build_initial(
        authority=authority, applications=applications, capacity=ordinary.capacity,
    )
    if ordinary != expected:
        raise ValueError(error)
    return ordinary


def build_reserved_main_field(
    *, template: OrdinaryKnockoutTemplate, policy: MainReservationTemplate,
    review: MainReservationReview, authority: TournamentRankingSnapshotAuthority, applications,
) -> TournamentEntryField:
    """Rebuild evidence from original inputs. A preview or a fingerprint alone cannot allocate seats."""
    rows = tuple(applications)
    projection = project_main_reservations(
        template=template, policy=policy, review=review, authority=authority, applications=rows,
    )
    if projection.pending_places:
        raise ValueError("MAIN_RESERVATION_PENDING")
    capacity = capacity_after_main_review(projection.format)
    assigned = tuple(sorted(projection.review.assigned_player_ids))
    stamp = MainReservationStamp(projection_fingerprint=projection.fingerprint, assigned_player_ids=assigned)
    field = TournamentEntryFieldResolver._initial_field(authority, rows, capacity, stamp)
    earned = tuple(pid for pid in field.direct_main_player_ids if pid not in assigned)
    if earned != projection.direct_main_player_ids or field.applications_fingerprint != review.applications_fingerprint:
        raise ValueError("MAIN_RESERVATION_FIELD_MISMATCH")
    return field
