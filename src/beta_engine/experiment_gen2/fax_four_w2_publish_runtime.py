"""One stock W2 publication on the actual completed four-Edition W1."""

from beta_engine.experiment_gen2.fax_four_w1_continue import FaxFourW1CompletionRuntime
from beta_engine.experiment_gen2.fax_four_w2_publication import (
    SOURCE_SEQUENCE,
    require_four_w2_publication_command,
    require_four_w2_publication_successor,
)
from beta_engine.experiment_gen2.l5store import FAX_FOUR_W2_PUBLICATION_SAVE
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime


class FaxFourW2PublicationRuntime(FaxFourW1CompletionRuntime):
    """Terminal W2 authority, with preserved 003 but no W2 sports mutation."""

    @classmethod
    def open(cls, store, run_id, branch_id, *, expected_head):
        from beta_engine.experiment_gen2.l5audit import _open_verified_fax_w1_pilot

        return _open_verified_fax_w1_pilot(
            store, run_id, branch_id, expected_head,
            four=True, four_completion=True, four_publication=True,
        )

    def _pilot_command(self, command):
        if self.header["sequence"] < SOURCE_SEQUENCE:
            return super()._pilot_command(command)
        self._check_head()
        if not self._replay and not self.pending:
            self._reject_existing_pilot_draft()
        return require_four_w2_publication_command(
            self, command, frozen=self._frozen_four_w2_edition,
        )

    def _require_single_pilot_step(self):
        if self.header["sequence"] < SOURCE_SEQUENCE:
            return super()._require_single_pilot_step()
        require_four_w2_publication_successor(self, frozen=self._frozen_four_w2_edition)

    def save(self, revision_id):
        if self.header["sequence"] < SOURCE_SEQUENCE:
            return super().save(revision_id)
        self._require_single_pilot_step()
        return L5Runtime.save(self, revision_id, kind=FAX_FOUR_W2_PUBLICATION_SAVE)
