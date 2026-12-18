"""One real reviewed W2 slot with retained WT-003 and future WT-004."""

from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
from beta_engine.experiment_gen2.fax_four_w2_draw import (
    FOUR_W2_DRAW_ID,
    FOUR_W2_PLAY_ID,
    AuthenticatedFaxFourW2Draw,
    FourW2SavedDrawService,
    four_w2_required_draws,
)
from beta_engine.experiment_gen2.fax_four_w2_publication import PUBLICATION_SEQUENCE
from beta_engine.experiment_gen2.fax_four_w2_publish_runtime import (
    FaxFourW2PublicationRuntime,
)
from beta_engine.experiment_gen2.l5store import FAX_FOUR_W2_FIRST_PLAY_SAVE
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported, L2Runtime
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

_W2_DRAW_SEQUENCE = PUBLICATION_SEQUENCE + 1
_W2_FIRST_SLOT_SEQUENCE = PUBLICATION_SEQUENCE + 2


class FaxFourW2FirstSlotRuntime(FaxFourW2PublicationRuntime):
    """W2 Draw and first slot only; not a season or continued play mode."""

    @classmethod
    def open(cls, store, run_id, branch_id, *, expected_head):
        from beta_engine.experiment_gen2.l5audit import _open_verified_fax_w1_pilot

        return _open_verified_fax_w1_pilot(
            store, run_id, branch_id, expected_head, four=True,
            four_completion=True, four_publication=True, four_w2_first_play=True,
        )

    def _after_save(self, revision_id, root, header, components):
        super()._after_save(revision_id, root, header, components)
        seq = self.header["sequence"]
        if seq == PUBLICATION_SEQUENCE:
            (current,) = self.signed.editions
            if current.edition.edition_id != FOUR_W2_PLAY_ID:
                raise G2IntegrityError("Four-Edition W2 must retain only its approved earlier adoption")
            binding = current.canonical_binding
            original = binding.saved_revision_id, binding.saved_content_hash
            if original not in self._fax_review_heads:
                raise G2IntegrityError("Four-Edition W2 retained source was not replayed")
            original_header = self.store.read_header(self.run_id, *original)
            self._w2_earlier_wt003 = original
            self._w1_original_checkpoint = original_header["checkpoint_fingerprint"]
            self._w2_publication = revision_id, root
        if seq in (PUBLICATION_SEQUENCE, _W2_DRAW_SEQUENCE):
            self._authenticated_fax_four_w2_draw = AuthenticatedFaxFourW2Draw(
                owner=self._authenticated_fax_w1_draw,
                wt003_w1_source=self._w2_earlier_wt003,
                w1_checkpoint_fingerprint=self._w1_original_checkpoint,
                publication_head=self._w2_publication,
            )

    def _pilot_command(self, command):
        seq = self.header["sequence"]
        if seq < PUBLICATION_SEQUENCE:
            return super()._pilot_command(command)
        self._check_head()
        if not self._replay and not self.pending:
            self._reject_existing_pilot_draft()
        if (
            self.pending or self.signed.week.ordinal != 1
            or self.signed.slot_cursor or seq not in (PUBLICATION_SEQUENCE, _W2_DRAW_SEQUENCE)
        ):
            raise G2Unsupported("Four-Edition W2 permits only its Draw and first slot")
        if command.expected_saved_head != self.head_id:
            raise G2ConflictError("Four-Edition W2 first-slot command has a stale Saved head")
        allowed = (
            command.action == "adopt-saved-draw"
            and command.edition_id in (None, FOUR_W2_DRAW_ID)
            and command.data.get("event_id") == FOUR_W2_DRAW_ID
        ) if seq == PUBLICATION_SEQUENCE else (
            command.action == "next-slot" and command.edition_id is None and not command.data
        )
        if not allowed:
            raise G2Unsupported("Four-Edition W2 requires the approved WT004 Draw before WT003 play")

    def _general_service(self, command):
        if self.header["sequence"] == PUBLICATION_SEQUENCE and command.action == "adopt-saved-draw":
            return FourW2SavedDrawService(self, command)
        return super()._general_service(command)

    def _preview_general(self, command):
        if self.header["sequence"] < PUBLICATION_SEQUENCE:
            return super()._preview_general(command)
        self._check_head()
        return self._general_service(command)._prepare_from_context(
            None, self.run_id, self.branch_id, command, self._ctx(), self.state,
            self.signed, _validate_planned=self._validate_tour,
        )

    def _preview_slot(self, command):
        if self.header["sequence"] < PUBLICATION_SEQUENCE:
            return super()._preview_slot(command)
        self._require_entry()
        if four_w2_required_draws(self):
            raise G2IntegrityError("Four-Edition W2 requires its exact Saved WT004 Draw")
        if self.closed_has("cmd:" + command.command_id):
            raise ValueError("Command ID collides with existing sporting history")
        return L2Runtime._preview_slot(self, command)

    @staticmethod
    def _edition_bytes(state, eid):
        rows = [a for a in state.editions if a.edition.edition_id == eid]
        if len(rows) != 1:
            raise G2IntegrityError("Four-Edition W2 requires the exact two Edition witnesses")
        return u_text(rows[0].model_dump(mode="json"))

    def _require_single_pilot_step(self):
        seq = self.header["sequence"]
        if seq < PUBLICATION_SEQUENCE:
            return super()._require_single_pilot_step()
        if len(self.pending) != 1 or seq not in (PUBLICATION_SEQUENCE, _W2_DRAW_SEQUENCE):
            raise G2Unsupported("Four-Edition W2 requires one bounded command per Save")
        ids = tuple(a.edition.edition_id for a in self.state.editions)
        if (
            len(ids) != 2 or set(ids) != {FOUR_W2_PLAY_ID, FOUR_W2_DRAW_ID}
            or self.state.week != self.signed.week or self.cp.week != self.saved.week
            or self.state.rankings != self.signed.rankings
            or self.state.transitions != self.signed.transitions
        ):
            raise G2IntegrityError("Four-Edition W2 changed its fixture or weekly authority")
        if seq == PUBLICATION_SEQUENCE:
            if (
                self.cp != self.saved or self.state.slot_cursor
                or self._edition_bytes(self.state, FOUR_W2_PLAY_ID)
                != self._edition_bytes(self.signed, FOUR_W2_PLAY_ID)
            ):
                raise G2IntegrityError("Four-Edition W2 Draw changed the published checkpoint")
            return
        if (
            self._edition_bytes(self.state, FOUR_W2_DRAW_ID)
            != self._edition_bytes(self.signed, FOUR_W2_DRAW_ID)
            or len(self.cp.events) != len(self.saved.events) + 1
            or self.cp.events[:-1] != self.saved.events
            or self.state.slot_cursor != 1
        ):
            raise G2IntegrityError("Four-Edition W2 first slot changed WT004 or earlier history")
        slot = self.cp.events[-1]
        if (
            not isinstance(slot, GlobalSlot) or slot.week != self.signed.week
            or slot.number != 1 or not slot.accepted
            or len(slot.scheduled) != len(slot.accepted)
            or len({m.match_id for m in slot.accepted}) != len(slot.accepted)
            or {m.match_id for m in slot.accepted} != {m.match_id for m in slot.scheduled}
            or {m.edition_id for m in slot.scheduled} != {FOUR_W2_PLAY_ID}
        ):
            raise G2IntegrityError("Four-Edition W2 first slot must play exactly WT003 matches")

    def save(self, revision_id):
        if self.header["sequence"] < PUBLICATION_SEQUENCE:
            return super().save(revision_id)
        self._require_single_pilot_step()
        return L5Runtime.save(self, revision_id, kind=FAX_FOUR_W2_FIRST_PLAY_SAVE)
