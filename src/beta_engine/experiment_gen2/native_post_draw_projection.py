"""Detached proof that an authenticated repair resolves future Main opponents.

No scheduling, command execution, edition mutation, match records or ranking
publication. Unlike a rebuilt initial feeder, the sealed Q source and actual
receipts are unchanged. The future Main graph is the only substituted input.
"""

from dataclasses import dataclass

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import CalendarEditionAuthority
from beta_engine.domain.tournaments.canonical_knockout_feeders import (
    CanonicalKnockoutFeederPlan,
    CanonicalKnockoutProgress,
    _project_draw_progress,
)
from beta_engine.domain.tournaments.canonical_knockout_topology import (
    CanonicalTournamentTopologyProjection,
    project_canonical_draw_nodes,
)
from beta_engine.experiment_gen2.native_post_draw_review import ReviewRepairEvidence
from beta_engine.experiment_gen2.native_post_draw_successor import (
    NativePostDrawSuccessor,
)


@dataclass(frozen=True)
class _DetachedFeeder:
    initial: CanonicalKnockoutFeederPlan
    topology: CanonicalTournamentTopologyProjection
    fingerprint: str

    @property
    def calendar(self):
        return self.initial.calendar

    @property
    def source(self):
        return self.initial.source

    @property
    def source_saved_revision_id(self):
        return self.initial.source_saved_revision_id

    def match_seed(self, match_id):
        # The post-Draw replacement cannot change canonical node identities
        # or the existing edition/season/node seed derivation.
        return self.initial.match_seed(match_id)


def project_main(
    authority: CalendarEditionAuthority,
    current: ReviewRepairEvidence,
    repair: NativePostDrawSuccessor,
    *,
    expected_successor_fingerprint: str,
) -> CanonicalKnockoutProgress:
    """Project the first pre-Main repair; never accept live or synthetic result rows.

    The expected successor hash must come from independently verified assembly,
    never from an unverified external payload. Existing schedulers do not call
    this function; the return value's fingerprint is not a Saved feeder binding.
    """
    if repair.fingerprint != expected_successor_fingerprint or repair.anchor != current.anchor:
        raise ValueError("Detached Main projection requires the exact verified successor and Saved anchor")
    if authority.execution_fingerprint != current.anchor.edition_authority_fingerprint:
        raise ValueError("Detached Main projection requires the source Edition")
    binding, original = authority.canonical_binding, authority.draw
    if not binding or original.fingerprint != current.anchor.draw_fingerprint:
        raise ValueError("Detached Main projection requires the original Draw")
    future = repair.fill.successor_draw
    index = current.anchor.requested_physical_slot - 1
    if (
        future.qualification_brackets != original.qualification_brackets
        or future.main.nodes != original.main.nodes
        or (future.run_id, future.branch_id, future.event_id) != (original.run_id, original.branch_id, original.event_id)
        or len(future.main.slots) != len(original.main.slots)
        or future.main.slots[:index] != original.main.slots[:index]
        or future.main.slots[index + 1:] != original.main.slots[index + 1:]
        or future.main.slots[index].player_id != repair.availability.decisions[-1].player_id
        or future.main.slots[index].seed_number is not None
    ):
        raise ValueError("Detached Main projection can only replace the exact physical Main slot")

    initial = binding.plan(original)
    topology = project_canonical_draw_nodes(draw=future)
    if {row.match_id for row in topology.plans} != {row.match_id for row in initial.topology.plans}:
        raise ValueError("Detached Main projection cannot change executable nodes")
    qualifiers = {node.node_id for bracket in original.qualification_brackets for node in bracket.nodes}
    if (
        tuple(row for row in topology.plans if row.match_id in qualifiers)
        != tuple(row for row in initial.topology.plans if row.match_id in qualifiers)
        or {match.match_id for _, match in current.qualification_receipts} != qualifiers
        or current.anchor.qualification_receipts_fingerprint != canonical_hash([
            (slot, match.match_id, match.fingerprint) for slot, match in current.qualification_receipts
        ])
    ):
        raise ValueError("Detached Main projection requires the unchanged accepted Qualification receipts and graph")
    progress = _project_draw_progress(
        plan=_DetachedFeeder(initial, topology, expected_successor_fingerprint), draw=future,
        source_season_index=authority.edition.week.season_index,
        matches=tuple(match for _, match in current.qualification_receipts),
    )
    if progress.main_blocked_by_qualification or not progress.ready_matches or any(
        match.draw_type != "main" for match in progress.ready_matches
    ):
        raise ValueError("Detached successor did not resolve the next Main round from the saved Qualification")
    return progress
