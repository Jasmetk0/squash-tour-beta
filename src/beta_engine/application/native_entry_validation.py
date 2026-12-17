"""Close a native qualification window over one immutable set of decisions.

Use the same canonical decision, validation and submission contracts as automatic
Entry. Native confirmations belong to the Tour replay, never to the legacy
week scheduler or its first-application membership trigger.
"""

from dataclasses import dataclass
from typing import Literal

from beta_engine.application.automatic_entry_validation import stable_application_identity
from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.turn_pro import require_professional_for_entry
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.application_validation_authority import (
    ResolvedApplicationValidationSlot,
    TournamentApplicationValidationAuthority,
)
from beta_engine.domain.tournaments.edition_entry_timing import (
    entry_window_at,
    resolve_entry_timing,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldResolver
from beta_engine.domain.tournaments.opening_main import AnnouncedOpeningMain
from beta_engine.domain.tournaments.run_entry_decision_slot import (
    EntryDecisionEvidence,
    RunEntryDecisionSlotAuthority,
)
from beta_engine.domain.tournaments.wild_card_authority import TournamentWildCardAuthorityBuilder


def opening_wild_cards(field, event_id):
    """Build the same frozen WC evidence at nomination and at Draw verification."""
    return TournamentWildCardAuthorityBuilder.build(
        field=field,
        field_sequence=1,
        command_id="fax-wc-" + event_id,
        original_wild_card_player_ids=field.below_qualification_cut_player_ids[
            :field.capacity.wild_card_slots
        ],
    )


# Keep the legacy loader's accepted calendar versions unchanged.
class NativeEntrySlot(RunEntryDecisionSlotAuthority):
    schema_version: Literal["run_entry_decision_slot_authority.v3"] = (
        "run_entry_decision_slot_authority.v3"
    )
    week: RunWeekPosition


class NativeEntryVerdict(TournamentApplicationValidationAuthority):
    schema_version: Literal["tournament_application_validation_authority.v3"] = (
        "tournament_application_validation_authority.v3"
    )
    week: RunWeekPosition


class NativeEntryResolution(ResolvedApplicationValidationSlot):
    slot: NativeEntrySlot
    validations: tuple[NativeEntryVerdict, ...]


def require_active_professional(life, players, player_id):
    player = players.get(player_id)
    if not player or player.status != "active" or not life.policy.requires_turn_pro:
        raise ValueError("Native Entry requires an active professional under v87")
    require_professional_for_entry(life, player_id, life.week)
    return player


def field_applications(submissions):
    """Project full (week, slot) chronology into the field resolver's one ordinal.

    Different weeks may both record slot 1. Only players from the very same
    position may tie on time and use their NR token. Keep the originals intact.
    """
    positions = sorted({row.decision_position for row in submissions})
    order = {position: i for i, position in enumerate(positions, 1)}
    return tuple(
        row.to_entry_field_application().model_copy(
            update={"decision_slot_ordinal": order[row.decision_position]}
        )
        for row in submissions
    )


@dataclass(frozen=True)
class ConcurrentMain:
    binding: AnnouncedOpeningMain
    play: RunWeekPosition
    candidates: dict[str, str]
    source_fingerprint: str

    def decisions_at(self, life):
        notice = self.binding.announcement
        dates = self.binding.timing.resolve(self.play)
        if (
            (notice.run_id, notice.branch_id) != (life.run_id, life.branch_id)
            or notice.effective != self.binding.timing.announcement
            or notice.timing_fingerprint != canonical_hash(self.binding.timing.model_dump(mode="json"))
            or life.week != dates["main_open"]
            or entry_window_at(dates, life.week) != "main"
        ):
            raise ValueError("Concurrent Main requires its own approved public opening")
        return tuple(
            EntryDecisionEvidence(
                event_id=notice.event_id, player_id=pid, target="MAIN",
                source_decision_fingerprint=digest,
            )
            for pid, digest in sorted(self.candidates.items())
        )


def _entry_verdicts(life, players, decisions, slot, policy_id):
    slot_fp = slot.fingerprint
    policy_fp = canonical_hash([policy_id, life.policy.model_dump(mode="json")])
    verdicts = []
    for decision in decisions:
        player = require_active_professional(life, players, decision.player_id)
        identity = stable_application_identity(slot, decision, slot_fingerprint=slot_fp)
        verdicts.append(NativeEntryVerdict(
            validation_id="automatic:" + identity,
            application_id="application:" + identity,
            run_id=slot.run_id,
            branch_id=slot.branch_id,
            week=slot.week,
            decision_slot_ordinal=slot.decision_slot_ordinal,
            source_slot_fingerprint=slot_fp,
            event_id=decision.event_id,
            player_id=decision.player_id,
            entry_window=decision.target.lower(),
            source_decision_fingerprint=decision.source_decision_fingerprint,
            outcome="valid",
            nr_tie_break_token=player.tie_break_token,
            validation_policy_id=policy_id,
            validation_policy_fingerprint=policy_fp,
            provenance=f"{policy_id} evidence={slot_fp}",
        ))
    return tuple(verdicts)


def validate_native_decisions(life, decisions, *, slot_ordinal, batch_fp, context, policy_id):
    """Use one frozen position and the native v87 validator for every Edition."""
    week = life.week
    players = {p.player_id: p for p in life.players}
    slot = NativeEntrySlot(
        run_id=life.run_id,
        branch_id=life.branch_id,
        week=week,
        decision_slot_ordinal=slot_ordinal,
        source_entry_batch_fingerprint=batch_fp,
        source_application_decisions_fingerprint=canonical_hash(
            [d.model_dump(mode="json") for d in decisions]
        ),
        source_active_players_fingerprint=life.fingerprint,
        validation_context_fingerprint=context,
        decisions=decisions,
    )
    verdicts = _entry_verdicts(life, players, decisions, slot, policy_id)
    resolved = NativeEntryResolution(slot=slot, validations=verdicts)
    batch = resolved.to_validated_entry_slot().to_submission_batch()
    return resolved, batch


_BAD_QUALIFICATION = "Qualification requires its actual live close and frozen ranking"


def _require_live_qualification(life, dates):
    week = life.week
    if not isinstance(week, RunWeekPosition) or not life.policy.requires_turn_pro:
        raise ValueError(_BAD_QUALIFICATION)
    if week != dates["qualification_close"] or entry_window_at(dates, week) != "qualification":
        raise ValueError(_BAD_QUALIFICATION)


def _require_frozen_ranking(binding, authority, scope):
    if (authority.run_id, authority.branch_id, authority.event_id) != scope:
        raise ValueError(_BAD_QUALIFICATION)
    if authority.fingerprint != binding.fingerprint:
        raise ValueError(_BAD_QUALIFICATION)
    if authority.ranking_snapshot_fingerprint != binding.publication.fingerprint:
        raise ValueError(_BAD_QUALIFICATION)


def _qualification_authority(life, play, binding, authority):
    scope = (life.run_id, life.branch_id, binding.announcement.event_id)
    dates = resolve_entry_timing(binding.timing, play)
    _require_live_qualification(life, dates)
    publication = binding.publication.effective
    if publication != dates["ranking_publication_week"] or publication.ordinal > life.week.ordinal:
        raise ValueError(_BAD_QUALIFICATION)
    _require_frozen_ranking(binding, authority, scope)
    return scope, dates


def _check_main_submission(row, player, scope, dates, original_ids):
    error = "Invalid Main identity, eligibility or application date"
    if (row.run_id, row.branch_id, row.event_id) != scope or row.entry_window != "main":
        raise ValueError(error)
    if not isinstance(row.submission_week, (PrestartWeek, RunWeekPosition)):
        raise ValueError(error)
    if entry_window_at(dates, row.submission_week) != "main":
        raise ValueError(error)
    _require_main_player(row, player, original_ids)


def _require_main_player(row, player, original_ids):
    error = "Invalid Main identity, eligibility or application date"
    if not player or player.status != "active":
        raise ValueError(error)
    if row.nr_tie_break_token != player.tie_break_token or row.player_id in original_ids:
        raise ValueError(error)


def _require_disjoint_applications(life, main, candidates, scope, dates):
    players = {p.player_id: p for p in life.players}
    original_ids = set()
    for row in main:
        player = players.get(row.player_id)
        _check_main_submission(row, player, scope, dates, original_ids)
        original_ids.add(row.player_id)
    if original_ids.intersection(candidates):
        raise ValueError("Main already covers qualification")


def _qualification_decisions(scope, candidates):
    decisions = tuple(
        EntryDecisionEvidence(
            event_id=scope[2],
            player_id=pid,
            target="QUALIFICATION",
            source_decision_fingerprint=digest,
        )
        for pid, digest in sorted(candidates.items())
    )
    if len(set(candidates.values())) != len(decisions):
        raise ValueError("Duplicate Qualification decision evidence")
    return decisions


def _concurrent_decisions(life, scope, concurrent_main, decisions, batch_fp, context):
    other = concurrent_main.decisions_at(life)
    if concurrent_main.binding.announcement.event_id == scope[2]:
        raise ValueError("Concurrent Main must be for another Edition")
    decisions = tuple(sorted((*decisions, *other), key=lambda d: (d.event_id, d.player_id)))
    if len({d.source_decision_fingerprint for d in decisions}) != len(decisions):
        raise ValueError("Duplicate concurrent decision evidence")
    batch_fp = canonical_hash([batch_fp, concurrent_main.candidates])
    context = canonical_hash([
        context, concurrent_main.binding.announcement.fingerprint,
        concurrent_main.source_fingerprint,
    ])
    return decisions, batch_fp, context


def close_native_qualification(
    *, life, play, binding, authority, capacity, main, candidates, slot_ordinal,
    concurrent_main: ConcurrentMain | None = None,
):
    """Main keeps its original eligibility date. Only new Q decisions are submitted."""
    scope, dates = _qualification_authority(life, play, binding, authority)
    _require_disjoint_applications(life, main, candidates, scope, dates)
    decisions = _qualification_decisions(scope, candidates)
    context = canonical_hash({
        "binding": binding.fingerprint,
        "main": sorted(s.fingerprint for s in main),
        "capacity": capacity.model_dump(mode="json"),
    })
    batch_fp = canonical_hash(candidates)
    if concurrent_main is not None:
        decisions, batch_fp, context = _concurrent_decisions(
            life, scope, concurrent_main, decisions, batch_fp, context
        )
    policy_id = (
        "native_entry_concurrent.v1" if concurrent_main is not None
        else "native_entry_qualification.v1"
    )
    resolved, batch = validate_native_decisions(
        life, decisions, slot_ordinal=slot_ordinal, batch_fp=batch_fp,
        context=context, policy_id=policy_id,
    )
    # A player may enter another play week in this same decision slot.
    # No foreign submission may enter the qualification field.
    extra = tuple(s for s in batch.submissions if s.event_id == scope[2]) if batch else ()
    applications = (*main, *extra)
    field = TournamentEntryFieldResolver.build_initial(
        authority=authority,
        applications=field_applications(applications),
        capacity=capacity,
    )
    return resolved, batch, field
