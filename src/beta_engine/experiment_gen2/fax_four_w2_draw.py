"""Unexposed WT-004 Draw selector for the exact stock four-Edition W2 only."""

from dataclasses import dataclass

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
    CalendarNativeSportingWeek,
)
from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
from beta_engine.domain.tournaments.fax_opening_schedule import opening_schedule
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalDrawBinding,
)
from beta_engine.experiment_gen2.fax_four_w1_draw import (
    FOUR_W1_DRAW_IDS,
    _frozen_source_plan,
    _review_ancestry,
    _review_season,
)
from beta_engine.experiment_gen2.l2 import CP_KEY
from beta_engine.experiment_gen2.l5store import FAX_SETUP_SCHEMA
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.saved_draw import (
    AuthenticatedFaxW1Draw,
    SavedDrawService,
    _w1_owner,
    pending_entry,
)

FOUR_W2_PLAY_ID = FOUR_W1_DRAW_IDS[-1]
FOUR_W2_DRAW_ID = "FAX-ACCEPT-WT-004"


@dataclass(frozen=True, slots=True)
class AuthenticatedFaxFourW2Draw:
    """Runtime-only pins from full replay; never manufacture these from a flag."""

    owner: AuthenticatedFaxW1Draw
    wt003_w1_source: tuple[str, str]
    w1_checkpoint_fingerprint: str
    publication_head: tuple[str, str]


def _scope(runtime):
    proof = _w1_owner(runtime)
    review = getattr(runtime, "_authenticated_fax_four_w2_draw", None)
    if type(review) is not AuthenticatedFaxFourW2Draw or review.owner is not proof:
        raise G2IntegrityError(
            "Four-Edition W2 Draw requires its exact audited transition and W1 source"
        )
    state, checkpoint = runtime.signed, runtime.saved
    week = state.week
    advances = tuple(
        event
        for event in checkpoint.events
        if isinstance(event, CalendarNativeSportingWeek)
    )
    if (
        runtime.header.get("payload_schema_version") != FAX_SETUP_SCHEMA
        or runtime.state != state
        or runtime.pending
        or (week.season_index, week.week, week.ordinal) != (0, 2, 1)
        or checkpoint.week != week
        or state.slot_cursor != 0
        or len(advances) != 1
        or any(
            not isinstance(event, GlobalSlot) or event.week.ordinal >= week.ordinal
            for event in checkpoint.events
            if not isinstance(event, CalendarNativeSportingWeek)
        )
        or len(state.transitions) != 1
    ):
        raise G2IntegrityError(
            "Four-Edition W2 Draw requires clean Saved W2 cursor zero and one transition"
        )
    (sport,) = advances
    (transition,) = state.transitions
    opening = proof.competition_root.week
    if (
        sport.advance.completed_week != opening
        or sport.advance.target_week != week
        or transition.completed_week != opening
        or transition.target_week != week
        or len(state.rankings) != 2
        or transition.ranking_fingerprint != state.rankings[-1].fingerprint
    ):
        raise G2IntegrityError(
            "Four-Edition W2 Draw lacks the original authenticated W1-to-W2 publication"
        )
    season = _review_season(runtime, proof)
    if pending_entry(runtime):
        raise ValueError(
            "Resolve and Save the actual live W2 Entry prerequisite before the four-Edition Draw"
        )
    ancestry = _review_ancestry(
        runtime, proof, replay_chain_attr="_four_w2_replay_chain"
    )
    original, publication = review.wt003_w1_source, review.publication_head
    if (
        original not in ancestry
        or publication not in ancestry
        or original not in proof.allowed_review_heads
        or publication not in proof.allowed_review_heads
        or ancestry[original]["sequence"] >= ancestry[publication]["sequence"]
        or ancestry[publication]["checkpoint_fingerprint"]
        != proof.checkpoint_fingerprint
    ):
        raise G2IntegrityError(
            "Four-Edition W2 Draw lacks the exact retained source ancestry"
        )
    editions = {}
    for authority in state.editions:
        eid = authority.edition.edition_id
        if (
            eid not in (FOUR_W2_PLAY_ID, FOUR_W2_DRAW_ID)
            or eid in editions
            or authority.canonical_binding is None
            or authority.result_confirmed
            or authority.tournament_fingerprint is not None
        ):
            raise G2IntegrityError(
                "Four-Edition W2 has foreign, repeated or already played Draw authority"
            )
        editions[eid] = authority
    if FOUR_W2_PLAY_ID not in editions:
        raise G2IntegrityError(
            "WT-003 requires its retained W1 adoption; no fresh W2 adoption"
        )
    retained = editions[FOUR_W2_PLAY_ID]
    binding = retained.canonical_binding
    if (binding.saved_revision_id, binding.saved_content_hash) != original:
        raise G2IntegrityError(
            "WT-003 does not bind the authenticated earlier W1 source"
        )
    plan = _frozen_source_plan(
        runtime,
        proof,
        season,
        ancestry,
        original,
        FOUR_W2_PLAY_ID,
        source_week=opening,
        checkpoint_fingerprint=review.w1_checkpoint_fingerprint,
        checkpoint_events=0,
        play_week=2,
    )
    _require_original(retained, plan, 1)
    return review, season, ancestry, editions


def _require_original(authority, plan, play_ordinal):
    if (
        authority.canonical_binding
        != NativeCanonicalDrawBinding.from_plan(plan, opening_schedule(plan.source))
        or authority.draw != plan.source.draw
        or authority.edition.week.ordinal != play_ordinal
    ):
        raise G2IntegrityError(
            "Four-Edition Draw authority differs from its original Saved feeder"
        )


def _wt004_plan(runtime, review, season, ancestry):
    proof, source = review.owner, review.publication_head
    checkpoint = runtime.store.get_json(runtime.header["components"][CP_KEY])
    return _frozen_source_plan(
        runtime,
        proof,
        season,
        ancestry,
        source,
        FOUR_W2_DRAW_ID,
        source_week=runtime.signed.week,
        checkpoint_fingerprint=proof.checkpoint_fingerprint,
        checkpoint_events=checkpoint["seqs"]["cp.events"]["count"],
        play_week=3,
    )


def _needs_wt004(runtime, review, season, ancestry, editions):
    if FOUR_W2_DRAW_ID not in editions:
        if review.owner.head != review.publication_head:
            raise G2IntegrityError(
                "WT-004 is due only at its exact W2 publication head"
            )
        return True
    authority = editions[FOUR_W2_DRAW_ID]
    binding = authority.canonical_binding
    if (
        review.owner.head == review.publication_head
        or (binding.saved_revision_id, binding.saved_content_hash)
        != review.publication_head
    ):
        raise G2IntegrityError(
            "WT-004 adoption does not name its earlier W2 publication"
        )
    _require_original(authority, _wt004_plan(runtime, review, season, ancestry), 2)
    return False


def four_w2_required_draws(runtime):
    """Retained WT-003 plays this week; only WT-004 has a due Draw."""
    return (FOUR_W2_DRAW_ID,) if _needs_wt004(runtime, *_scope(runtime)) else ()


def four_w2_plan(runtime, event_id):
    """Preflight only WT-004 as a fresh Saved Draw at the pinned W2 publication."""
    if event_id != FOUR_W2_DRAW_ID:
        raise ValueError("Only WT-004 can receive a new four-Edition W2 Saved Draw")
    review, season, ancestry, editions = _scope(runtime)
    if event_id in editions or review.owner.head != review.publication_head:
        raise ValueError("WT-004 Saved Draw is not due at this revision")
    return _wt004_plan(runtime, review, season, ancestry)


def four_w2_adoption_inputs(runtime):
    review, season, ancestry, editions = _scope(runtime)
    if not _needs_wt004(runtime, review, season, ancestry, editions):
        return []
    plan = _wt004_plan(runtime, review, season, ancestry)
    return [
        {
            "season": str(plan.source.source_event.season),
            "event_id": FOUR_W2_DRAW_ID,
            "source_plan_fingerprint": plan.fingerprint,
            "schedule": opening_schedule(plan.source).model_dump(mode="json"),
        }
    ]


class FourW2SavedDrawService(SavedDrawService):
    """Pass the WT-004 frozen source only to the existing adoption reducer."""

    def __init__(self, runtime, command):
        CalendarTourService.__init__(self, None)
        if (
            command.action != "adopt-saved-draw"
            or command.expected_saved_head != runtime.head_id
        ):
            raise ValueError(
                "Four-Edition W2 Draw command differs from its exact Saved source"
            )
        plan = four_w2_plan(runtime, command.data.get("event_id"))
        if (
            command.data.get("schedule")
            != opening_schedule(plan.source).model_dump(mode="json")
            or command.data.get("source_plan_fingerprint") != plan.fingerprint
        ):
            raise ValueError("WT-004 requires its exact reviewed feeder and schedule")
        life, prospect = runtime._native_inputs()
        self.inputs = (life, prospect, plan, None)
