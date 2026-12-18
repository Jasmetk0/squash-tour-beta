"""Exact four-Edition W1 continuation; no W2 transitions or plays."""

from beta_engine.experiment_gen2.fax_four_w1_completion import (
    freeze_w2_edition_before_first_slot,
    require_four_w1_completion_command,
    require_four_w1_completion_successor,
    require_unchanged_w2_edition,
)
from beta_engine.experiment_gen2.fax_four_w1_first_play import FaxFourW1PilotRuntime
from beta_engine.experiment_gen2.fax_four_w1_pilot_policy import (
    FIRST_SLOT_SEQUENCE,
    PLAY_SEQUENCE,
)
from beta_engine.experiment_gen2.l5store import FAX_FOUR_W1_COMPLETION_SAVE
from beta_engine.experiment_gen2.ledger import G2ConflictError
from beta_engine.experiment_gen2.runtime_l2 import L2Runtime
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime


class FaxFourW1CompletionRuntime(FaxFourW1PilotRuntime):
    """Separate bounded stock sporting continuation around frozen future 003."""

    @classmethod
    def open(cls, store, run_id, branch_id, *, expected_head):
        from beta_engine.experiment_gen2.l5audit import _open_verified_fax_w1_pilot

        return _open_verified_fax_w1_pilot(
            store, run_id, branch_id, expected_head, four=True, four_completion=True,
        )

    def _after_save(self, revision_id, root, header, components):
        super()._after_save(revision_id, root, header, components)
        if self.header["sequence"] == PLAY_SEQUENCE:
            self._frozen_four_w2_edition = freeze_w2_edition_before_first_slot(self)

    def _pilot_command(self, command):
        if self.header["sequence"] < FIRST_SLOT_SEQUENCE:
            return super()._pilot_command(command)
        self._check_head()
        if not self._replay and not self.pending:
            self._reject_existing_pilot_draft()
        if command.expected_saved_head != self.head_id:
            raise G2ConflictError("Four-Edition W1 completion requires an exact current Saved head")
        return require_four_w1_completion_command(
            self, command, frozen=self._frozen_four_w2_edition,
        )

    def _preview_general(self, command):
        if self.header["sequence"] < FIRST_SLOT_SEQUENCE:
            return super()._preview_general(command)
        # Later W1 permits only exact confirmations. The first-Draw selector
        # deliberately cannot inspect already played Editions. Execute's
        # normal stock reducer receives the same authenticated context.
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
            if self.header["sequence"] == PLAY_SEQUENCE:
                require_unchanged_w2_edition(
                    self, self._frozen_four_w2_edition, state=self.state,
                )
            return
        require_four_w1_completion_successor(self, frozen=self._frozen_four_w2_edition)

    def save(self, revision_id):
        if self.header["sequence"] < FIRST_SLOT_SEQUENCE:
            return super().save(revision_id)
        self._require_single_pilot_step()
        return L5Runtime.save(self, revision_id, kind=FAX_FOUR_W1_COMPLETION_SAVE)
