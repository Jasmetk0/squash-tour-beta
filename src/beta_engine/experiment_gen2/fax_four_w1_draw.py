"""Unexposed exact four-Edition W1 Draw selector; no post-slot or write entry point."""

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.fax_opening_draw import DRAWS
from beta_engine.application.fax_opening_history import CALENDAR, following_plan
from beta_engine.application.pre_alpha_fax_reference_opening import opening_plan_for
from beta_engine.application.saved_fax_knockout_feeders import read_saved_fax_draw
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.saved_run_package_component import (
    RUN_PACKAGE_COMPONENT_KEY,
    load_saved_run_package_state,
)
from beta_engine.domain.tournaments.canonical_knockout_feeders import (
    freeze_knockout_feeder_plan,
)
from beta_engine.domain.tournaments.fax_opening_schedule import opening_schedule
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalDrawBinding,
)
from beta_engine.experiment_gen2.l2 import CP_KEY, TOUR_KEY
from beta_engine.experiment_gen2.l5store import FAX_SETUP_SCHEMA, digest_text
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text
from beta_engine.experiment_gen2.saved_draw import SavedDrawService, _w1_owner

# Independently pinned; do not infer a review from a plausible future date.
_FOLLOWING_PIN = "3506d6199ef9eb167ffedf6af2e625e6463a7c563f742704cd19e9d1b2adbcfa"
FOUR_W1_PLAY_IDS = ("FAX-ACCEPT-WT-001", "FAX-ACCEPT-WT-002")
FOUR_W1_DRAW_IDS = (*FOUR_W1_PLAY_IDS, "FAX-ACCEPT-WT-003")


def _scope(runtime):
    proof = _w1_owner(runtime)
    if (
        runtime.header.get("payload_schema_version") != FAX_SETUP_SCHEMA
        or runtime.state != runtime.signed
        or runtime.pending
        or runtime.signed.week.ordinal != 0
        or runtime.signed.slot_cursor != 0
        or runtime.saved.events
    ):
        raise G2IntegrityError(
            "Four-Edition W1 Draws require an exact clean cursor-zero Saved position"
        )
    return proof, _review_season(runtime, proof), _review_ancestry(runtime, proof)


def _review_season(runtime, proof):
    packages = load_saved_run_package_state(
        runtime.payload,
        run_id=proof.run_id,
        branch_id=proof.branch_id,
    )
    if packages is None or packages.fingerprint != proof.package_fingerprint:
        raise G2IntegrityError(
            "Four-Edition W1 Draw Package differs from its owned competition root"
        )
    opening = opening_plan_for(packages, CALENDAR)
    following = following_plan(packages)
    frozen = [v for v in packages.package_versions if v.package_id == DRAWS]
    if (
        not opening
        or tuple(opening["edition_ids"]) != FOUR_W1_PLAY_IDS
        or canonical_hash(following) != _FOLLOWING_PIN
        or len(frozen) != 1
        or frozen[0].source_fingerprint != proof.draw_package_fingerprint
    ):
        raise G2IntegrityError(
            "Four-Edition W1 Draws require exact reviewed FOLLOWING and frozen Draw Package"
        )
    return opening["season"]


def _review_ancestry(runtime, proof, *, replay_chain_attr="_four_w1_replay_chain"):
    store = runtime.store
    if getattr(runtime, "_replay", False) is not True:
        rows = store.authenticated_lineage(
            proof.run_id,
            proof.branch_id,
            expected_head=proof.head,
        )
        return {(rid, root): header for rid, root, header in rows}

    # The replay owner derives this private chain from the actual physical
    # tip before re-executing a historic cursor-zero command. Never resolve
    # an archived parent by temporarily moving that physical branch.
    rows = getattr(runtime, replay_chain_attr, None)
    if (
        not isinstance(rows, tuple)
        or not rows
        or rows[0][:2] != store.branch_head(proof.run_id, proof.branch_id)
    ):
        raise G2IntegrityError(
            "Four-Edition W1 replay lacks its actual authenticated tip"
        )
    start = [i for i, row in enumerate(rows) if row[:2] == proof.head]
    if len(start) != 1:
        raise G2IntegrityError("Four-Edition W1 replay lacks one exact historic source")
    for i, (rid, root, header) in enumerate(rows):
        if (
            digest_text(u_text(header)) != root
            or header["revision_id"] != rid
            or (header["run_id"], header["branch_id"])
            != (proof.run_id, proof.branch_id)
            or (header["parent_revision_id"], header["parent_root"])
            != (rows[i + 1][:2] if i + 1 < len(rows) else (None, None))
        ):
            raise G2IntegrityError("Four-Edition W1 replay ancestry bytes differ")
    reviewed = rows[start[0] :]
    if (
        reviewed[0][2] != runtime.header
        or store.read_header(proof.run_id, *proof.head) != reviewed[0][2]
    ):
        raise G2IntegrityError(
            "Four-Edition W1 replay source differs from its stored header"
        )
    return {(rid, root): header for rid, root, header in reviewed}


def _saved_plan(runtime, proof, season, ancestry, head, event_id):
    """Use only the physical cursor of the actual attested W1 source revision."""
    if (
        event_id not in FOUR_W1_DRAW_IDS
        or head not in proof.allowed_review_heads
        or head not in ancestry
    ):
        raise G2IntegrityError("Four-Edition W1 Draw binds an unverified Saved source")
    return _frozen_source_plan(
        runtime,
        proof,
        season,
        ancestry,
        head,
        event_id,
        source_week=runtime.signed.week,
        checkpoint_fingerprint=proof.checkpoint_fingerprint,
        checkpoint_events=0,
        play_week=1 if event_id in FOUR_W1_PLAY_IDS else 2,
    )


def _frozen_source_plan(
    runtime,
    proof,
    season,
    ancestry,
    head,
    event_id,
    *,
    source_week,
    checkpoint_fingerprint,
    checkpoint_events,
    play_week,
):
    if head not in proof.allowed_review_heads or head not in ancestry:
        raise G2IntegrityError("Four-Edition Draw binds an unverified Saved source")

    header = runtime.store.read_header(proof.run_id, *head)
    if (
        header != ancestry[head]
        or header["payload_schema_version"] != FAX_SETUP_SCHEMA
        or (header["run_id"], header["branch_id"], header.get("sporting_branch_id"))
        != (proof.run_id, proof.branch_id, proof.branch_id)
        or header["checkpoint_fingerprint"] != checkpoint_fingerprint
        or header["components"][RUN_PACKAGE_COMPONENT_KEY]
        != runtime.header["components"][RUN_PACKAGE_COMPONENT_KEY]
    ):
        raise G2IntegrityError(
            "Four-Edition W1 Draw source differs from its Saved owner or Package"
        )
    contents = header["components"]
    # The current mode owns Package-only Draws, never a stock relational Draw.
    if "simulation_slot_match_state" in contents:
        raise G2IntegrityError(
            "Four-Edition W1 Draw cannot accept a second Draw source"
        )
    tour = runtime.store.get_json(contents[TOUR_KEY])
    checkpoint = runtime.store.get_json(contents[CP_KEY])
    frame = tour["frame"]
    root = runtime.store.get_json(checkpoint["root_cp"])
    if (
        (frame["run_id"], frame["branch_id"]) != (proof.run_id, proof.branch_id)
        or frame["week"] != source_week.model_dump(mode="json")
        or type(frame["slot_cursor"]) is not int
        or frame["slot_cursor"] != 0
        or frame["competition_root_saved_head"]
        != runtime.signed.competition_root_saved_head
        or checkpoint["seqs"]["cp.events"]["count"] != checkpoint_events
        or root != proof.competition_root.model_dump(mode="json")
        or digest_text(u_text(runtime._logical(tour))) != header["tour_fingerprint"]
    ):
        raise G2IntegrityError(
            "Four-Edition W1 Draw source has no exact Saved cursor-zero frame"
        )
    packages = runtime.store.get_json(contents[RUN_PACKAGE_COMPONENT_KEY])
    source = read_saved_fax_draw(
        {
            "content": {
                RUN_PACKAGE_COMPONENT_KEY: packages,
                CP_KEY: {"state": root},
                TOUR_KEY: {"state": frame},
            }
        },
        run_id=proof.run_id,
        branch_id=proof.branch_id,
        season=season,
        event_id=event_id,
    )
    if (
        source.schema_version != "fax_reference_player_draw.v1"
        or source.source_event.start_season_week != play_week
        or source.source_event.end_season_week != play_week
        or source.source_event.event_id != event_id
        or str(source.source_event.season) != season
        or source.live_qualification is not None
        or (source.draw.run_id, source.draw.branch_id, source.draw.event_id)
        != (proof.run_id, proof.branch_id, event_id)
        or source.run_package_state_fingerprint != proof.package_fingerprint
    ):
        raise G2IntegrityError(
            "Four-Edition W1 Draw has a foreign scheduled or sporting source"
        )
    return freeze_knockout_feeder_plan(
        source=source,
        source_saved_revision_id=head[0],
        source_saved_content_hash=head[1],
        calendar=proof.clock,
    )


def _pending(runtime, proof, season, ancestry):
    seen = set()
    for authority in runtime.signed.editions:
        eid, binding = authority.edition.edition_id, authority.canonical_binding
        if (
            eid not in FOUR_W1_DRAW_IDS
            or eid in seen
            or binding is None
            or authority.result_confirmed
            or authority.tournament_fingerprint is not None
        ):
            raise G2IntegrityError(
                "Four-Edition W1 has foreign, repeated or already played Draw authority"
            )
        bound = binding.saved_revision_id, binding.saved_content_hash
        if (
            bound not in ancestry
            or ancestry[bound]["sequence"] >= runtime.header["sequence"]
        ):
            raise G2IntegrityError(
                "Four-Edition W1 adoption does not name an earlier Saved source"
            )
        plan = _saved_plan(runtime, proof, season, ancestry, bound, eid)
        if (
            binding
            != NativeCanonicalDrawBinding.from_plan(plan, opening_schedule(plan.source))
            or authority.draw != plan.source.draw
            or authority.edition.week.ordinal
            != plan.source.source_event.start_season_week - 1
        ):
            raise G2IntegrityError(
                "Four-Edition Signed W1 Draw differs from its original cursor-zero source"
            )
        seen.add(eid)
    return tuple(eid for eid in FOUR_W1_DRAW_IDS if eid not in seen)


def four_w1_required_draws(runtime):
    """Check all consumed Saved adoptions; return ordered W1 work still missing."""
    proof, season, ancestry = _scope(runtime)
    return _pending(runtime, proof, season, ancestry)


def four_w1_plan(runtime, event_id):
    """Preflight a new adoption at the current exact Saved head; no writes."""
    proof, season, ancestry = _scope(runtime)
    if event_id not in _pending(runtime, proof, season, ancestry):
        raise ValueError("Four-Edition W1 Draw is not due at this revision")
    return _saved_plan(runtime, proof, season, ancestry, proof.head, event_id)


def four_w1_adoption_inputs(runtime):
    """Expose the same review shape as stock, with WT-003 due but not playing W1."""
    proof, season, ancestry = _scope(runtime)
    options = []
    for eid in _pending(runtime, proof, season, ancestry):
        plan = _saved_plan(runtime, proof, season, ancestry, proof.head, eid)
        options.append(
            {
                "season": season,
                "event_id": eid,
                "source_plan_fingerprint": plan.fingerprint,
                "schedule": opening_schedule(plan.source).model_dump(mode="json"),
            }
        )
    return options


class FourW1SavedDrawService(SavedDrawService):
    """Only provide existing production adoption with a frozen reviewed source."""

    def __init__(self, runtime, command):
        CalendarTourService.__init__(self, None)
        if (
            command.action != "adopt-saved-draw"
            or command.expected_saved_head != runtime.head_id
        ):
            raise ValueError(
                "Four-Edition W1 Draw command differs from its exact Saved source"
            )
        plan = four_w1_plan(runtime, command.data.get("event_id"))
        if (
            command.data.get("schedule")
            != opening_schedule(plan.source).model_dump(mode="json")
            or command.data.get("source_plan_fingerprint") != plan.fingerprint
        ):
            raise ValueError(
                "Four-Edition W1 Draw requires its exact reviewed feeder and schedule"
            )
        life, prospect = runtime._native_inputs()
        self.inputs = (life, prospect, plan, None)
