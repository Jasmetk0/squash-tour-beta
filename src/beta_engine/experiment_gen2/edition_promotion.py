"""Exact Draft -> Scheduled for already frozen, reviewed synthetic Q/Main sources."""

from typing import Literal

from pydantic import Field

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarEditionAuthority,
    CalendarTourEdition,
    NativeDraftPromotionEvidence,
)
from beta_engine.domain.tournaments.edition_draft import EditionDraft, edition_findings
from beta_engine.experiment_gen2 import edition_drafts
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text

SCHEMA = "native_edition_draft_promotion.v1"
# Append-only historical pins for the already reviewed managed fixtures.
# Do not read the mutable configuration registry to replay a Saved command.
APPROVED = frozenset({
    ("generated-synthetic-neutral-w52", "bbc1c3386bcf423afc6d120c7aa20925fd861f448d77674b28a83f6c0a3a3f2c"),
    ("generated-synthetic-neutral-w52-two-round-q", "f999688d09efbdc3756f9079eba86c5eb61cfb86b184d8a0cbfe18bf3490d34e"),
    ("generated-synthetic-neutral-w52-padded", "fbdfb3928ad4efb028f3cfa1833ca3ebd623ead84517bdb277f92a1a671c44ac"),
})


class PromotionData(FrozenInput):
    schema_version: Literal["native_edition_draft_promotion.v1"]
    edition_id: str = Field(pattern=r"^synthetic-[a-z0-9][a-z0-9-]{0,62}$")
    expected_draft_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    source_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")


def is_promotion(command):
    return command.action == "create-edition" and command.data.get("schema_version") == SCHEMA


def source_for(runtime, pilot=None):
    """Only recognize an exact Category which the owning native birth already froze."""
    from beta_engine.experiment_gen2.native_qmain import (
        KIND_V2,
        PADDED_KIND,
        ConfiguredNativeQMainSpec,
    )

    pilot = runtime.native_qmain if pilot is None else pilot
    if not isinstance(pilot, ConfiguredNativeQMainSpec) or pilot.schema_version not in (KIND_V2, PADDED_KIND):
        return None
    root = runtime.summary["facts"].get("native_creation", {}).get("edition_package", {})
    package_id, source_fingerprint = root.get("package_id"), root.get("source_fingerprint")
    if (
        (package_id, source_fingerprint) not in APPROVED
        or root.get("edition_id") != pilot.edition_id
        or root.get("edition_fingerprint") != pilot.fingerprint
        or pilot.announcement_week.ordinal + 1 != pilot.week.ordinal
    ):
        return None
    return package_id, source_fingerprint, pilot


def reviewable_draft(source):
    package_id, _, spec = source
    return EditionDraft(
        edition_id=spec.edition_id, name=spec.name, ranking_status="ranked", week=spec.week,
        announcement_week=spec.announcement_week, geometry=spec.geometry, seed=spec.seed,
        qualification_slots=spec.qualification_slots, main_slots=spec.main_slots,
        point_table=spec.point_table, source_package_id=package_id,
    )


def matches_source(draft, source):
    # The archived source remains exact. A legacy null seed-count spelling is
    # equivalent to the exact canonical count, not to an arbitrary override.
    if draft is None or draft.geometry is None:
        return False
    expected = reviewable_draft(source)
    def normalized(item):
        shape = item.geometry
        return item.model_copy(update={"geometry": shape.model_copy(
            update={"main_seed_count": shape.standard_main_seeds},
        )})
    return normalized(draft) == normalized(expected)


def _digest(draft):
    return canonical_hash(draft.model_dump(mode="json"))


def _authority(runtime, edition_id, *, saved=False):
    state = runtime.signed if saved else runtime.state
    row = next((item for item in state.editions if item.edition.edition_id == edition_id), None)
    if row is not None:
        return row
    if saved and any(a.edition.edition_id == edition_id for a in runtime.state.editions):
        return None  # The working-only Schedule must never masquerade as Saved.
    return runtime.history_edition(edition_id) if saved or state == runtime.signed else None


def _announced(state, spec):
    return any(transition.target_week == spec.announcement_week
               and transition.public_event.get("announced_edition_ids", []).count(spec.edition_id) == 1
               for transition in state.transitions)


def linked_draft(runtime, *, source):
    """Cold validation can require the private review as well as the Tour marker."""
    text = runtime.comp_texts.get(edition_drafts.KEY)
    if source is None or text is None:
        return None
    return edition_drafts._book(runtime, text).drafts.get(source[2].edition_id)


def inspect(runtime, working, saved):
    if (source := source_for(runtime)) is None:
        return None
    _package_id, fingerprint, spec = source
    working_draft, saved_draft = working.drafts.get(spec.edition_id), saved.drafts.get(spec.edition_id)
    active = _authority(runtime, spec.edition_id)
    signed = _authority(runtime, spec.edition_id, saved=True)
    state = "source_available"
    if active is not None:
        if active.draft_promotion is None:
            return None  # The unchanged no-Draft lane already owns this Edition.
        if active.canonical_binding is not None:
            state = "entered"
        elif signed is None:
            state = "schedule_pending_save"
        elif runtime.signed.week == spec.week and _announced(runtime.signed, spec) and not runtime.pending:
            state = "ready_for_entry"
        elif _announced(runtime.signed, spec):
            state = "announced"
        else:
            state = "scheduled"
    elif runtime.state.week.ordinal >= spec.announcement_week.ordinal:
        return None
    elif working_draft is not None:
        if not matches_source(working_draft, source):
            state = "draft_needs_correction"
        elif runtime.pending or working_draft != saved_draft:
            state = "save_draft_before_review"
        else:
            state = "ready_to_schedule"
    from beta_engine.experiment_gen2.native_qmain import (
        ADOPT_V2,
        PADDED_ADOPT,
        PADDED_KIND,
    )

    return {
        "state": state, "source_fingerprint": fingerprint,
        "draft_digest": _digest(saved_draft) if saved_draft is not None else None,
        "draft": reviewable_draft(source).model_dump(mode="json"),
        "entry_count": spec.shape.population, "adoption_schema": PADDED_ADOPT if spec.schema_version == PADDED_KIND else ADOPT_V2,
    }


def tour_inspection(runtime):
    text = runtime.comp_texts.get(edition_drafts.KEY)
    if text is None:
        return None
    source = source_for(runtime)
    if source is None:
        return None
    working = edition_drafts._book(runtime, text)
    if source[2].edition_id not in working.drafts:
        return None
    saved_digest = runtime.header["components"].get(edition_drafts.KEY)
    saved = edition_drafts._book(runtime, runtime.store.get_blob(saved_digest) if saved_digest else None)
    offer = inspect(runtime, working, saved)
    if offer is None:
        # A linked but never Scheduled Draft whose announcement elapsed must
        # not bring back the legacy pre-announcement adoption button.
        return {"edition_id": source[2].edition_id, "state": "draft_needs_correction"}
    return {"edition_id": source[2].edition_id, "state": offer["state"]}


def _planned_edition(spec):
    # Pre-Entry view on the existing Tour. The exact complete Q and Main
    # awards remain in the Package; the v2 Tour planning view carries Main
    # only and may never be simulated or mutated by generic Main-only lanes.
    return CalendarTourEdition(
        schema_version="calendar_tournament_edition.v2", edition_id=spec.edition_id,
        name=spec.name, week=spec.week, announcement_week=spec.announcement_week,
        main_entrant_count=spec.shape.main_entrants, start_slot=spec.schedule().first_slot,
        simulation_seed=spec.seed, ranked=True, validity_weeks=spec.week.calendar.weeks_per_year,
        # The unsporting v2 shell uses its existing legacy Main-only
        # vocabulary; Entry binds the exact versioned source and replaces it.
        point_table={"round16" if stage == "round_of_16" else stage: spec.point_table[stage]
                     for stage in spec.shape.main_points_stages},
    )


def __getattr__(name):
    if name != "PromoteEditionDraftService":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from beta_engine.application.calendar_tour_service import CalendarTourService

    class PromoteEditionDraftService(CalendarTourService):
        def __init__(self, runtime):
            super().__init__(None)
            self.runtime = runtime

        def _apply(self, _session, _ctx, state, authority, command, **kwargs):
            runtime = self.runtime
            data = PromotionData.model_validate_json(u_text(command.data))
            source = source_for(runtime)
            if (
                not is_promotion(command) or command.edition_id is not None or authority is not None or source is None
                or runtime.pending or state != runtime.signed
                or runtime.state.week.ordinal >= source[2].announcement_week.ordinal
            ):
                raise G2ConflictError("Schedule requires its exact reviewed native source, clean Saved Draft and future announcement")
            _, fingerprint, spec = source
            book = edition_drafts._book(runtime, runtime.comp_texts.get(edition_drafts.KEY))
            draft = book.drafts.get(data.edition_id)
            if (
                data.edition_id != spec.edition_id or fingerprint != data.source_fingerprint
                or not matches_source(draft, source) or _digest(draft) != data.expected_draft_digest
                or runtime.history_edition(spec.edition_id) is not None
                or any(f.blocks for f in edition_findings(draft, current_week=state.week) if f.code != "unadmitted-draft")
            ):
                raise G2ConflictError("The complete Saved Draft differs from its owned reviewed Package or already has a Tour Edition")
            proof = NativeDraftPromotionEvidence(
                schema_version=SCHEMA, command_id=command.command_id, saved_head=runtime.head_id,
                draft_digest=data.expected_draft_digest, source_fingerprint=data.source_fingerprint,
            )
            planned = CalendarEditionAuthority(
                edition=_planned_edition(spec), created_command_id=command.command_id, created_saved_head=runtime.head_id,
                draft_promotion=proof,
            )
            return state.model_copy(update={"editions": (*state.editions, planned)}), {
                "action": command.action, "command_id": command.command_id, "manual_save_required": True,
                "scheduled_edition_id": spec.edition_id, "scheduled_announcement_week": spec.announcement_week.model_dump(mode="json"),
                "scheduled_play_week": spec.week.model_dump(mode="json"), "scheduled_source_fingerprint": fingerprint,
                "entries_open": False, "draw_created": False,
            }

    PromoteEditionDraftService.__qualname__ = "PromoteEditionDraftService"
    return globals().setdefault(name, PromoteEditionDraftService)


def reviewed_entry(runtime, spec, scheduled):
    """An approved source is not an Entry signal; require public, Saved time."""
    text = runtime.comp_texts.get(edition_drafts.KEY)
    if text is None:
        return None
    draft = edition_drafts._book(runtime, text).drafts.get(spec.edition_id)
    if draft is None:
        return None
    if (
        scheduled is None or scheduled.draft_promotion is None or scheduled.canonical_binding is not None
        or runtime.signed.week != spec.week or not _announced(runtime.signed, spec)
        or runtime.signed.slot_cursor != 0
    ):
        raise G2ConflictError("Linked Edition Draft must be Scheduled and announced for a full Saved week before Entry")
    return scheduled.draft_promotion


def verify_scheduled(runtime, authority, *, source, current_draft, chain):
    """Authenticate proof against the original Saved Draft and ordinary Tour receipt."""
    proof = authority.draft_promotion
    revision = next((h for rid, _, h in chain if rid == proof.saved_head), None)
    blob = revision["components"].get(edition_drafts.KEY) if revision else None
    if (
        source is None or blob is None or proof.source_fingerprint != source[1]
        or not matches_source(current_draft, source) or _digest(current_draft) != proof.draft_digest
    ):
        raise G2IntegrityError("Scheduled Edition lacks an owned Saved Draft and reviewed Package")
    spec = source[2]
    book = edition_drafts._book(runtime, runtime.store.get_blob(blob))
    draft = book.drafts.get(spec.edition_id)
    if (
        not matches_source(draft, source) or _digest(draft) != proof.draft_digest
        or authority.edition.edition_id != spec.edition_id
        or (authority.canonical_binding is None and authority.edition != _planned_edition(spec))
    ):
        raise G2IntegrityError("Scheduled Edition differs from its exact Saved Draft")
    receipt = next((r for r in runtime.state.receipts if r.command_id == proof.command_id), None)
    receipt = receipt or runtime.history_receipt(proof.command_id)
    command = receipt.request.get("command", {}) if receipt is not None else {}
    if (
        receipt is None or not isinstance(command, dict) or command.get("expected_saved_head") != proof.saved_head
        or command.get("command_id") != proof.command_id or command.get("action") != "create-edition"
        or command.get("edition_id") is not None or receipt.request.get("explicit_confirmation") is not True
        or command.get("data") != {"schema_version": SCHEMA, "edition_id": spec.edition_id,
                                   "expected_draft_digest": proof.draft_digest, "source_fingerprint": proof.source_fingerprint}
        or receipt.result.get("scheduled_edition_id") != spec.edition_id
        or receipt.result.get("scheduled_source_fingerprint") != proof.source_fingerprint
    ):
        raise G2IntegrityError("Scheduled Edition differs from its authenticated promotion receipt")
    if authority.canonical_binding is not None:
        from beta_engine.experiment_gen2.l2 import TOUR_KEY

        bound = authority.canonical_binding
        base = next((h for rid, root, h in chain if (rid, root) == (bound.saved_revision_id, bound.saved_content_hash)), None)
        if base is None:
            raise G2IntegrityError("Promoted Q/Main lacks Saved Entry ancestry")
        manifest = runtime.store.get_json(base["components"][TOUR_KEY])
        # These sources require the immediately preceding announcement, so
        # the authenticated current-window transition is available at Entry.
        window = manifest["seqs"]["tour.transitions"]["window"]
        if (
            manifest["frame"]["week"] != spec.week.model_dump(mode="json")
            or not any(
                row["target_week"] == spec.announcement_week.model_dump(mode="json")
                and row["public_event"].get("announced_edition_ids", []).count(spec.edition_id) == 1
                for row in (runtime.store.get_json(digest) for digest in window[-2:])
            )
        ):
            raise G2IntegrityError("Promoted Q/Main Entry does not follow its actual Saved announcement")
