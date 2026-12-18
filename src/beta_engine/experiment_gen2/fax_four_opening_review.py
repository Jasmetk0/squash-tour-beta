"""One reviewed four-edition test opening through the existing stage dispatch.

The opening frame stays the externally reviewed boundary. Opening is not
authority for an arbitrary later Edition, ordinary catalogue registration or
default Admin. These accesses start clean and replay the complete owned history.
"""

from contextlib import closing
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from beta_engine.experiment_gen2.l5store import (
    FAX_FOUR_W3_MAX_SEQUENCE,
    FAX_SETUP_FOUR_OPENING_FRAME,
    FAX_SETUP_SOURCES,
    L5Store,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError

_ID = r"^[A-Za-z0-9._-]{1,128}$"
_SHA256 = r"^[0-9a-f]{64}$"
_FRAME_SEQUENCE = 9


class FaxFourOpeningReview(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    run_id: str = Field(pattern=_ID)
    branch_id: str = Field(pattern=_ID)
    frame_revision: str = Field(pattern=_ID)
    frame_root: str = Field(pattern=_SHA256)
    world_document: str = Field(pattern=_SHA256)
    calendar_document: str = Field(pattern=_SHA256)

    def verify(self, store):
        if store.db.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone():
            raise G2IntegrityError(
                "Reviewed four-edition opening requires a clean Saved source"
            )
        head = store.branch_head(self.run_id, self.branch_id)
        ascending = tuple(
            reversed(
                store.authenticated_lineage(
                    self.run_id,
                    self.branch_id,
                    expected_head=head,
                )
            )
        )
        if not _FRAME_SEQUENCE <= len(ascending) <= FAX_FOUR_W3_MAX_SEQUENCE:
            raise G2IntegrityError(
                "Reviewed direct opening needs its exact signed Stage 9 ancestor"
            )
        revision, root, frame = ascending[_FRAME_SEQUENCE - 1]
        if (revision, root, frame.get("kind"), frame.get("sequence")) != (
            self.frame_revision,
            self.frame_root,
            FAX_SETUP_FOUR_OPENING_FRAME,
            _FRAME_SEQUENCE,
        ):
            raise G2IntegrityError(
                "Reviewed direct opening does not bind the exact four-edition frame"
            )
        source = ascending[1][2]
        if source["kind"] != FAX_SETUP_SOURCES or len(source["steps"]) != 1:
            raise G2IntegrityError(
                "Reviewed direct opening lacks the signed World and Calendar admission"
            )
        actual = store.get_json(source["steps"][0])
        if (actual.get("world_document"), actual.get("calendar_document")) != (
            self.world_document,
            self.calendar_document,
        ):
            raise G2IntegrityError(
                "Reviewed direct opening uses different World or Calendar documents"
            )
        return head

    def inspect(self, path: Path):
        info = path.stat()
        with closing(
            L5Store.inspection_reader(path, self.run_id, (info.st_dev, info.st_ino))
        ) as store:
            store.db.execute("PRAGMA query_only=ON")
            return self.verify(store)

    @staticmethod
    def adoption_inputs(runtime):
        """Expose only the existing reviewed Draws due in the active milestone."""
        from beta_engine.experiment_gen2.fax_four_w1_draw import four_w1_adoption_inputs
        from beta_engine.experiment_gen2.fax_four_w1_pilot_policy import (
            FIRST_DRAW_SEQUENCE,
            PLAY_SEQUENCE,
        )
        from beta_engine.experiment_gen2.fax_four_w2_draw import four_w2_adoption_inputs
        from beta_engine.experiment_gen2.fax_four_w2_publication import (
            PUBLICATION_SEQUENCE,
        )

        sequence = runtime.header["sequence"]
        if FIRST_DRAW_SEQUENCE <= sequence < PLAY_SEQUENCE:
            return four_w1_adoption_inputs(runtime)
        if sequence == PUBLICATION_SEQUENCE:
            return four_w2_adoption_inputs(runtime)
        return []

    def open(self, store, *, expected_head):
        from beta_engine.experiment_gen2.l5audit import _open_verified_fax_w1_pilot

        if self.verify(store) != expected_head:
            raise G2IntegrityError("Reviewed direct opening changed during startup")
        return _open_verified_fax_w1_pilot(
            store,
            self.run_id,
            self.branch_id,
            expected_head,
            four=True,
            four_completion=True,
            four_publication=True,
            four_w2_first_play=True,
            four_w2_completion=True,
            four_w3_publication=True,
            four_w3_completion=True,
            reviewed_from_frame=True,
        )
