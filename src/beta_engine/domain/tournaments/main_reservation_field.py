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
    assigned = tuple(sorted(pid for use in projection.review.uses for pid in use.assigned))
    stamp = MainReservationStamp(projection_fingerprint=projection.fingerprint, assigned_player_ids=assigned)
    field = TournamentEntryFieldResolver._initial_field(authority, rows, capacity, stamp)
    earned = tuple(pid for pid in field.direct_main_player_ids if pid not in assigned)
    if earned != projection.direct_main_player_ids or field.applications_fingerprint != review.applications_fingerprint:
        raise ValueError("MAIN_RESERVATION_FIELD_MISMATCH")
    return field
