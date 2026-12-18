"""Complete the reviewed WT003 W2 Edition without enabling W3."""

from beta_engine.experiment_gen2.fax_four_w2_completion import (
    DRAW_SEQUENCE,
    FIRST_SLOT_SEQUENCE,
    freeze_four_w2_before_first_slot,
    require_four_w2_completion_command,
    require_four_w2_completion_successor,
    require_four_w2_first_slot_preserved,
)
from beta_engine.experiment_gen2.fax_four_w2_first_play import FaxFourW2FirstSlotRuntime
from beta_engine.experiment_gen2.l5store import FAX_FOUR_W2_COMPLETION_SAVE
from beta_engine.experiment_gen2.ledger import G2ConflictError
from beta_engine.experiment_gen2.runtime_l2 import L2Runtime
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime


class FaxFourW2CompletionRuntime(FaxFourW2FirstSlotRuntime):
    """Bounded stock next-slot and final result only, with WT004 frozen."""

    @classmethod
    def open(cls, store, run_id, branch_id, *, expected_head):
        from beta_engine.experiment_gen2.l5audit import _open_verified_fax_w1_pilot

        return _open_verified_fax_w1_pilot(
            store, run_id, branch_id, expected_head, four=True,
            four_completion=True, four_publication=True, four_w2_first_play=True,
            four_w2_completion=True,
        )

    def _after_save(self, revision_id, root, header, components):
        super()._after_save(revision_id, root, header, components)
        if self.header["sequence"] == DRAW_SEQUENCE:
            self._frozen_four_w2_completion = freeze_four_w2_before_first_slot(self)

    def _pilot_command(self, command):
        if self.header["sequence"] < FIRST_SLOT_SEQUENCE:
            return super()._pilot_command(command)
        self._check_head()
        if not self._replay and not self.pending:
            self._reject_existing_pilot_draft()
        if command.expected_saved_head != self.head_id:
            raise G2ConflictError("Four-Edition W2 completion requires an exact current Saved head")
        return require_four_w2_completion_command(
            self, command, frozen=self._frozen_four_w2_completion,
        )

    def _preview_general(self, command):
        if self.header["sequence"] < FIRST_SLOT_SEQUENCE:
            return super()._preview_general(command)
        self._require_entry()
        return L2Runtime._preview_general(self, command)

    def _preview_slot(self, command):
        if self.header["sequence"] < FIRST_SLOT_SEQUENCE:
            return super()._preview_slot(command)
        self._require_entry()
        if self.closed_has("cmd:" + command.command_id):
            raise ValueError("Command ID collides with existing sporting history")
        return L2Runtime._preview_slot(self, command)

    def _require_single_pilot_step(self):
        if self.header["sequence"] < FIRST_SLOT_SEQUENCE:
            super()._require_single_pilot_step()
            if self.header["sequence"] == DRAW_SEQUENCE:
                require_four_w2_first_slot_preserved(
                    self, frozen=self._frozen_four_w2_completion,
                )
            return
        require_four_w2_completion_successor(self, frozen=self._frozen_four_w2_completion)

    def save(self, revision_id):
        if self.header["sequence"] < FIRST_SLOT_SEQUENCE:
            return super().save(revision_id)
        self._require_single_pilot_step()
        return L5Runtime.save(self, revision_id, kind=FAX_FOUR_W2_COMPLETION_SAVE)
