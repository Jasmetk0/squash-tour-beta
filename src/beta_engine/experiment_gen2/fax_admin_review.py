"""Explicit signed W3 publication boundary for the local Admin pilot."""

from contextlib import closing
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from beta_engine.experiment_gen2.l5store import (
    FAX_FOUR_W3_MAX_SEQUENCE, FAX_FOUR_W3_PUBLICATION_SAVE, FAX_SETUP_SOURCES, L5Store,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError

_SHA256 = r"^[0-9a-f]{64}$"
_ID = r"^[A-Za-z0-9._-]{1,128}$"


class FaxW3AdminReview(BaseModel):
    """Operator-reviewed source documents and exact immutable publication head."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    run_id: str = Field(pattern=_ID)
    branch_id: str = Field(pattern=_ID)
    publication_revision: str = Field(pattern=_ID)
    publication_root: str = Field(pattern=_SHA256)
    world_document: str = Field(pattern=_SHA256)
    calendar_document: str = Field(pattern=_SHA256)

    def verify(self, store, *, draft_review=None):
        """Check semantic replay admission inputs; do not authorize any command."""
        if draft_review is None:
            if store.db.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone():
                raise G2IntegrityError("Reviewed W3 Admin requires a clean Saved source")
            return self.verify_lineage(store)

        from beta_engine.experiment_gen2.fax_w3_draft_recovery import pinned_slot

        head = self.verify_lineage(store)
        pinned_slot(store, self.run_id, self.branch_id, head, draft_review)
        return head

    def verify_lineage(self, store):
        """Check Saved ownership only; callers still need the exact draft position."""
        from beta_engine.experiment_gen2.fax_four_w3_publication import PUBLICATION_SEQUENCE

        head = store.branch_head(self.run_id, self.branch_id)
        ascending = tuple(reversed(store.authenticated_lineage(
            self.run_id, self.branch_id, expected_head=head,
        )))
        if not PUBLICATION_SEQUENCE <= len(ascending) <= FAX_FOUR_W3_MAX_SEQUENCE:
            raise G2IntegrityError("Reviewed W3 Admin accepts only bounded W3 publication descendants")
        revision, root, publication = ascending[PUBLICATION_SEQUENCE - 1]
        if (revision, root, publication.get("kind")) != (
            self.publication_revision, self.publication_root, FAX_FOUR_W3_PUBLICATION_SAVE,
        ):
            raise G2IntegrityError("W3 Admin lineage does not bind the reviewed publication")
        receipt = ascending[1][2]
        if receipt["kind"] != FAX_SETUP_SOURCES or len(receipt["steps"]) != 1:
            raise G2IntegrityError("W3 Admin lineage lacks its reviewed source admission")
        actual = store.get_json(receipt["steps"][0])
        if (actual.get("world_document"), actual.get("calendar_document")) != (
            self.world_document, self.calendar_document,
        ):
            raise G2IntegrityError("W3 Admin source digests do not match the operator review")
        return head

    def inspect(self, path: Path, *, draft_review=None):
        """Refuse an invalid mount before creating a writable connection."""
        stat = path.stat()
        with closing(L5Store.inspection_reader(path, self.run_id, (stat.st_dev, stat.st_ino))) as store:
            store.db.execute("PRAGMA query_only=ON")
            return self.verify(store, draft_review=draft_review)

    def open(self, store, *, expected_head, draft_review=None):
        from beta_engine.experiment_gen2.fax_four_w3_continue import FaxFourW3CompletionRuntime

        if self.verify(store, draft_review=draft_review) != expected_head:
            raise G2IntegrityError("Reviewed W3 Admin source changed during startup")
        options = {} if draft_review is None else {"draft_review": draft_review}
        return FaxFourW3CompletionRuntime.open(
            store, self.run_id, self.branch_id, expected_head=expected_head, **options,
        )
