"""Complete WT004 from its approved W3 publication, with no W4."""

from beta_engine.experiment_gen2.fax_four_w3_completion import (
    freeze_four_w3_at_publication,
    require_four_w3_completion_command,
    require_four_w3_completion_successor,
)
from beta_engine.experiment_gen2.fax_four_w3_publication import PUBLICATION_SEQUENCE
from beta_engine.experiment_gen2.fax_four_w3_publish_runtime import (
    FaxFourW3PublicationRuntime,
)
from beta_engine.experiment_gen2.l5store import (
    FAX_FOUR_W3_COMPLETION_SAVE, FAX_FOUR_W3_RESUME_SAVE,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError
from beta_engine.experiment_gen2.runtime_l2 import L2Runtime
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime


class FaxFourW3CompletionRuntime(FaxFourW3PublicationRuntime):
    """Bounded same-week WT004 stock slots and exact final confirmation."""

    @classmethod
    def open(cls, store, run_id, branch_id, *, expected_head, draft_review=None):
        from beta_engine.experiment_gen2.l5audit import _open_verified_fax_w1_pilot

        return _open_verified_fax_w1_pilot(
            store, run_id, branch_id, expected_head, four=True,
            four_completion=True, four_publication=True, four_w2_first_play=True,
            four_w2_completion=True, four_w3_publication=True, four_w3_completion=True, reviewed_w3_draft=draft_review,
        )

    def _after_save(self, revision_id, root, header, components):
        super()._after_save(revision_id, root, header, components)
        if self.header["sequence"] == PUBLICATION_SEQUENCE:
            self._frozen_four_w3_completion = freeze_four_w3_at_publication(
                self, frozen_w2=self._frozen_four_w2_completion,
            )

    def _pilot_command(self, command):
        if self.header["sequence"] < PUBLICATION_SEQUENCE:
            return super()._pilot_command(command)
        self._check_head()
        if not self._replay and not self.pending:
            self._reject_existing_pilot_draft()
        if command.expected_saved_head != self.head_id:
            raise G2ConflictError("Four-Edition W3 completion requires an exact current Saved head")
        if command.command_id in getattr(self, "_w3_abandoned_commands", ()):
            raise G2ConflictError("W3 continuation needs a fresh command ID; the old future is retained")
        return require_four_w3_completion_command(
            self, command, frozen=self._frozen_four_w3_completion,
        )

    def _preview_general(self, command):
        if self.header["sequence"] < PUBLICATION_SEQUENCE:
            return super()._preview_general(command)
        self._require_entry()
        return L2Runtime._preview_general(self, command)

    def _preview_slot(self, command):
        if self.header["sequence"] < PUBLICATION_SEQUENCE:
            return super()._preview_slot(command)
        self._require_entry()
        if self.closed_has("cmd:" + command.command_id):
            raise ValueError("Command ID collides with existing sporting history")
        return L2Runtime._preview_slot(self, command)

    def _require_single_pilot_step(self):
        if self.header["sequence"] < PUBLICATION_SEQUENCE:
            return super()._require_single_pilot_step()
        require_four_w3_completion_successor(self, frozen=self._frozen_four_w3_completion)

    def save(self, revision_id):
        if self.header["sequence"] < PUBLICATION_SEQUENCE:
            return super().save(revision_id)
        self._require_single_pilot_step()
        kind = (FAX_FOUR_W3_RESUME_SAVE if getattr(self, "_w3_restore_sequence", None)
                else FAX_FOUR_W3_COMPLETION_SAVE)
        return L5Runtime.save(self, revision_id, kind=kind)

    def restore(self, target_revision_id, revision_id, *, expected_data_version=None):
        from beta_engine.experiment_gen2.fax_four_w3_restore import restore

        return restore(self, target_revision_id, revision_id,
                       expected_data_version=expected_data_version)
