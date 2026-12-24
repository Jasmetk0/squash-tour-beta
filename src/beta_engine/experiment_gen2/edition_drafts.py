"""Authenticated L5 working/Saved Edition Drafts, not the public Tour authority."""

from typing import Literal

from pydantic import Field, field_validator, model_validator

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.edition_draft import (
    OPERATIONS,
    EditionDraft,
    edition_findings,
)
from beta_engine.experiment_gen2.l5store import NATIVE_SCHEMA, digest_text
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text

KEY = "native_edition_drafts"
SCHEMA = "native_edition_drafts.v1"
COMMIT = "native_edition_draft_commit.v1"
_DIGEST = r"^[a-f0-9]{64}$"
_ID = r"^[A-Za-z0-9._-]{1,128}$"
_COMMAND = r"^[A-Za-z0-9._-]{1,100}$"


class DraftPosition(FrozenInput):
    run_id: str = Field(pattern=_ID)
    branch_id: str = Field(pattern=_ID)
    expected_head: str = Field(pattern=_ID)
    expected_head_root: str = Field(pattern=_DIGEST)
    expected_draft_count: int = Field(ge=0)
    expected_drafts_digest: str | None = Field(pattern=_DIGEST)


class DraftCommand(FrozenInput):
    command_id: str = Field(pattern=_COMMAND)
    position: DraftPosition
    draft: EditionDraft


class DraftCommit(FrozenInput):
    schema_version: Literal["native_edition_draft_commit.v1"]
    command: DraftCommand
    expected_preview_fingerprint: str = Field(pattern=_DIGEST)
    explicit_confirmation: Literal[True]

    @field_validator("explicit_confirmation", mode="before")
    @classmethod
    def exact_confirmation(cls, value):
        # A model-wide Python pre-validation would interpret JSON round
        # arrays as invalid strict Python tuples on the second validation.
        if value is not True:
            raise ValueError("Confirm the exact Edition Draft review")
        return value


class DraftReceipt(FrozenInput):
    command_id: str = Field(pattern=_COMMAND)
    edition_id: str
    draft_digest: str = Field(pattern=_DIGEST)


class ReceiptRecord(FrozenInput):
    exact_request_digest: str = Field(pattern=_DIGEST)
    receipt: DraftReceipt


class DraftBook(FrozenInput):
    schema_version: Literal["native_edition_drafts.v1"] = SCHEMA
    run_id: str = Field(pattern=_ID)
    sporting_branch_id: str = Field(pattern=_ID)
    drafts: dict[str, EditionDraft] = Field(default_factory=dict, max_length=64)
    receipts: dict[str, ReceiptRecord] = Field(default_factory=dict, max_length=512)

    @model_validator(mode="after")
    def consistent_book(self):
        if any(key != draft.edition_id for key, draft in self.drafts.items()) or any(
            key != record.receipt.command_id or record.receipt.edition_id not in self.drafts
            for key, record in self.receipts.items()
        ):
            raise ValueError("Edition Draft book contains foreign identities")
        recorded = {(rec.receipt.edition_id, rec.receipt.draft_digest) for rec in self.receipts.values()}
        if set(self.drafts) != {edition_id for edition_id, _ in recorded} or any(
            (key, canonical_hash(draft.model_dump(mode="json"))) not in recorded
            for key, draft in self.drafts.items()
        ):
            raise ValueError("Edition Draft lacks its recorded review receipt")
        return self


def _native(runtime):
    if runtime.header["payload_schema_version"] != NATIVE_SCHEMA:
        raise ValueError("Internal Edition Drafts need a parentless native Tour")


def _book(runtime, text=None):
    if text is None:
        return DraftBook(run_id=runtime.run_id, sporting_branch_id=runtime.branch_id)
    try:
        _native(runtime)
        book = DraftBook.model_validate_json(text)
        if (
            not book.drafts or not book.receipts
            or book.run_id != runtime.run_id or book.sporting_branch_id != runtime.branch_id
            or u_text(book.model_dump(mode="json")) != text
        ):
            raise ValueError("Edition Draft book differs from its owned canonical data")
        return book
    except ValueError as exc:
        raise G2IntegrityError("Invalid owned Saved Edition Draft component") from exc


def _require_unused_id(runtime, draft, *, saved_component=False):
    from beta_engine.experiment_gen2 import edition_promotion
    from beta_engine.experiment_gen2.native_qmain import owned_edition

    edition_id = draft.edition_id
    source = edition_promotion.source_for(runtime)
    linked = source is not None and (draft.source_package_id, edition_id) == (source[0], source[2].edition_id)
    historical = runtime.history_edition(edition_id)
    if linked and (historical is None or (saved_component and historical.draft_promotion is not None)):
        return
    if (
        getattr(runtime.native_edition, "edition_id", None) == edition_id
        or owned_edition(runtime.native_qmain, edition_id) is not None
        or historical is not None
    ):
        raise G2ConflictError("An active, reviewed or historical Edition already owns this identity")


def validate_saved_component(runtime):
    """Cold reads and audit/Restore can only accept an owned canonical component."""
    book = _book(runtime, runtime.comp_texts[KEY])
    for draft in book.drafts.values():
        _require_unused_id(runtime, draft, saved_component=True)


def _position(runtime, *, replay=False):
    text = runtime.comp_texts.get(KEY)
    return DraftPosition(
        run_id=runtime.run_id,
        branch_id=runtime.header["branch_id"] if replay else runtime.pointer_id,
        expected_head=runtime.head_id, expected_head_root=runtime.head_root,
        expected_draft_count=len(runtime.pending),
        expected_drafts_digest=None if text is None else digest_text(text),
    )


def _project(draft, current_week, source=None, *, archived=False):
    # Current readiness must not turn a successfully scheduled, immutable
    # historical review into a past-date alert in Admin attention.
    findings = () if archived else edition_findings(draft, current_week=current_week)
    if not archived and source is not None and (draft.source_package_id, draft.edition_id) == (source[0], source[2].edition_id):
        from beta_engine.domain.tournaments.edition_draft import EditionFinding
        from beta_engine.experiment_gen2.edition_promotion import matches_source

        findings = tuple(f for f in findings if f.code != "unadmitted-draft")
        if not matches_source(draft, source):
            findings = (*findings, EditionFinding(
                code="reviewed-source-mismatch", field="source_package_id", classification="unresolved_dependency",
                severity="critical", blocks=OPERATIONS,
                reason="The Draft differs from the exact reviewed synthetic source frozen in this Run.",
                repair="Complete the Draft with the selected source's exact reviewed fields; this editor cannot edit the Package.",
            ))

    return {
        "draft": draft.model_dump(mode="json"), "lifecycle": "draft", "public_stage": "hidden",
        **({"archived_review": True} if archived else {}),
        "findings": [item.model_dump(mode="json") for item in findings],
        "blocked_operations": [operation for operation in OPERATIONS if any(operation in item.blocks for item in findings)],
    }


def inspect(runtime):
    from beta_engine.experiment_gen2 import edition_promotion

    runtime._check_head()
    _native(runtime)
    source = edition_promotion.source_for(runtime)
    working = _book(runtime, runtime.comp_texts.get(KEY))
    saved_digest = runtime.header["components"].get(KEY)
    saved = _book(runtime, runtime.store.get_blob(saved_digest) if saved_digest else None)
    promotion = edition_promotion.inspect(runtime, working, saved) if source is not None else None
    archived_working = archived_saved = None
    if promotion is not None:
        if promotion["state"] in {"schedule_pending_save", "scheduled", "announced", "ready_for_entry", "entered"}:
            archived_working = promotion["draft"]["edition_id"]
        if promotion["state"] != "schedule_pending_save":
            archived_saved = archived_working
    return {
        "position": _position(runtime).model_dump(mode="json"),
        "working": [
            _project(working.drafts[key], runtime.state.week, source, archived=key == archived_working)
            for key in sorted(working.drafts)
        ],
        "saved": [
            _project(saved.drafts[key], runtime.signed.week, source, archived=key == archived_saved)
            for key in sorted(saved.drafts)
        ],
        **({"promotion": promotion} if source is not None else {}),
    }


def _preview(runtime, command, book):
    if command.position != _position(runtime, replay=runtime._replay):
        raise G2ConflictError("Edition Draft review needs the current owned Saved/Draft position")
    from beta_engine.experiment_gen2.edition_promotion import source_for

    _require_unused_id(runtime, command.draft)
    if command.command_id in book.receipts:
        raise G2ConflictError("Edition Draft command ID was already used")
    if len(book.receipts) >= 512 or (len(book.drafts) >= 64 and command.draft.edition_id not in book.drafts):
        raise ValueError("Bounded Edition Draft pilot capacity reached")
    if book.drafts.get(command.draft.edition_id) == command.draft:
        raise ValueError("Edition Draft inputs are unchanged")
    return {
        "command": command.model_dump(mode="json"),
        "preview_fingerprint": canonical_hash({"schema_version": COMMIT, "command": command.model_dump(mode="json")}),
        "projection": _project(command.draft, runtime.state.week, source_for(runtime)),
    }


def preview(runtime, command):
    runtime._check_head()
    _native(runtime)
    return _preview(runtime, command, _book(runtime, runtime.comp_texts.get(KEY)))


def execute(runtime, request, *, journal):
    """Apply one private edit through the existing L5 append and Saved CAS."""
    runtime._check_head()
    _native(runtime)
    raw = request.model_dump(mode="json")
    # Keep exact idempotent retry in its own command family, with no view or
    # mutation of a sibling branch even when an inherited receipt exists.
    if (request.command.position.run_id, request.command.position.branch_id) != (
        runtime.run_id, runtime.header["branch_id"] if runtime._replay else runtime.pointer_id,
    ):
        raise G2ConflictError("Edition Draft command belongs to another Run or Branch")
    book = _book(runtime, runtime.comp_texts.get(KEY))
    command_id = request.command.command_id
    fingerprint = canonical_hash(raw)
    if prior := book.receipts.get(command_id):
        if prior.exact_request_digest != fingerprint:
            raise G2ConflictError("Edition Draft command ID has different reviewed inputs")
        return prior.receipt.model_dump(mode="json")
    reviewed = _preview(runtime, request.command, book)
    if request.expected_preview_fingerprint != reviewed["preview_fingerprint"]:
        raise G2ConflictError("Edition Draft review changed; inspect it again")
    draft = request.command.draft
    receipt = DraftReceipt(command_id=command_id, edition_id=draft.edition_id,
                           draft_digest=canonical_hash(draft.model_dump(mode="json")))
    book = DraftBook(
        run_id=book.run_id, sporting_branch_id=book.sporting_branch_id,
        drafts={**book.drafts, draft.edition_id: draft},
        receipts={**book.receipts, command_id: ReceiptRecord(exact_request_digest=fingerprint, receipt=receipt)},
    )
    text = u_text(book.model_dump(mode="json"))
    change = {KEY: {"text": text}}
    with runtime._adopting(durable=not journal):
        if journal:
            runtime._journal(raw, change)
        runtime.comp_texts[KEY] = text
        # Data is not handed to the stock mirror, Tour, Viewer or AI.
        runtime.pending.append((raw, change))
        runtime.draft_version += 1
    return receipt.model_dump(mode="json")


def transparent_sporting_root(runtime, *, actual_root, first_saved_head):
    """Follow a reviewed pre-sporting position back to its native genesis.

    A Restore preserves the physical future but resumes the target's sporting
    lineage. Traverse only exact owned copy edges, then check every remaining
    administrative step against the actual immutable opening. The command's
    confirmed current Saved head is never rewritten.
    """
    from beta_engine.experiment_gen2.l5store import NATIVE_CREATION

    if runtime.header["payload_schema_version"] != NATIVE_SCHEMA or not isinstance(first_saved_head, str):
        return False
    chain = list(reversed(runtime.store.authenticated_lineage(runtime.run_id, runtime.pointer_id)))
    index = {rid: i for i, (rid, _, _) in enumerate(chain)}
    if (
        chain[0][0] != actual_root or chain[0][2]["kind"] != NATIVE_CREATION
        or first_saved_head not in index or runtime.head_id not in index
        or not 0 < index[first_saved_head] <= index[runtime.head_id]
        or chain[index[runtime.head_id]][1] != runtime.head_root
    ):
        return False
    genesis = chain[0][2]
    base = genesis["components"]
    fixed = ("summary", "top", "tour_fingerprint", "checkpoint_fingerprint", "payload_schema_version")
    i = index[first_saved_head]
    while i:
        rid, _, header = chain[i]
        if any(header[field] != genesis[field] for field in fixed):
            return False
        if {key: value for key, value in header["components"].items() if key != KEY} != base:
            return False
        parent_id, parent_root, parent = chain[i - 1]
        if header["kind"] == "g2_ledger_fork":
            # The authenticated physical-lineage walk already validates that
            # this zero-step Fork copies its exact parent.
            i -= 1
            continue
        if header["kind"] == "branch_restore_saved_revision":
            change = header["change_summary"]
            target_id = change.get("target_saved_revision_id") if isinstance(change, dict) else None
            target_index = index.get(target_id, i) if isinstance(target_id, str) else i
            if target_index >= i:
                return False
            target = chain[target_index][2]
            expected = {
                **target,
                "kind": "branch_restore_saved_revision",
                "revision_id": rid,
                "branch_id": parent["branch_id"],
                "sequence": parent["sequence"] + 1,
                "parent_revision_id": parent_id,
                "parent_root": parent_root,
                "steps": [],
                "change_summary": {
                    "previous_head_revision_id": parent_id,
                    "target_saved_revision_id": target_id,
                },
            }
            expected.pop("fork", None)
            if header != expected:
                return False
            i = target_index
            continue
        if header["kind"] != "calendar_tour_authority" or KEY not in header["components"] or not header["steps"]:
            return False
        for offset, blob in enumerate(header["steps"]):
            try:
                request = DraftCommit.model_validate_json(runtime.store.get_blob(blob))
            except ValueError:
                return False
            position = request.command.position
            if (position.run_id, position.branch_id, position.expected_head, position.expected_head_root,
                    position.expected_draft_count) != (runtime.run_id, header["branch_id"], parent_id, parent_root, offset):
                return False
        i -= 1
    return True
