"""One isolated first slot after the three stock-reviewed four-mode Draws."""

from beta_engine.application.fax_opening_draw import DRAWS
from beta_engine.application.fax_opening_history import (
    CALENDAR,
    FOLLOWING,
    following_plan,
)
from beta_engine.application.pre_alpha_fax_reference_opening import opening_plan_for
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
from beta_engine.experiment_gen2.fax_four_w1_pilot_policy import (
    W1_DRAW_IDS,
    W1_PLAY_IDS,
    require_first_w1_command,
    require_first_w1_successor,
)
from beta_engine.experiment_gen2.fax_setup_prestart import _FOLLOWING_FINGERPRINT
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.runtime_l2 import L2Runtime
from beta_engine.experiment_gen2.runtime_l5 import FaxW1PilotRuntime, L5Runtime


class FaxFourW1PilotRuntime(FaxW1PilotRuntime):
    """Separate authenticated W1 first slot; neither completion nor W2 play."""

    @classmethod
    def open(cls, store, run_id, branch_id, *, expected_head):
        from beta_engine.experiment_gen2.l5audit import _open_verified_fax_w1_pilot

        return _open_verified_fax_w1_pilot(
            store, run_id, branch_id, expected_head, four=True,
        )

    def _bind_opening(self, frame):
        rid, root, header = frame
        self._fax_review_heads = ()
        self._decode(rid, root, header, expected_head=(rid, root))
        packages = load_saved_run_package_state(
            self.payload, run_id=self.run_id, branch_id=self.branch_id,
        )
        if packages is None or packages.fingerprint != self.cp.competition_root.package_fingerprint:
            raise G2IntegrityError("Four-Edition W1 does not reproduce its signed Package")
        (draw,) = [row for row in packages.package_versions if row.package_id == DRAWS]
        plan = opening_plan_for(packages, CALENDAR)
        following = following_plan(packages)
        if (
            not plan
            or tuple(plan["edition_ids"]) != W1_PLAY_IDS
            or following != FOLLOWING
            or canonical_hash(following) != _FOLLOWING_FINGERPRINT
            or tuple(eid for eid, row in following["editions"].items() if row["draw"] == 1)
            != W1_DRAW_IDS[2:]
        ):
            raise G2IntegrityError("Four-Edition W1 requires the original owned FOLLOWING plan")
        self._fax_draws = W1_DRAW_IDS
        self._fax_draw_package = draw.source_fingerprint
        self._bind_draw_proof()

    def _pilot_command(self, command):
        self._check_head()
        if not self._replay and not self.pending:
            self._reject_existing_pilot_draft()
        require_first_w1_command(self, command)

    def _general_service(self, command):
        if command.action == "adopt-saved-draw":
            from beta_engine.experiment_gen2.fax_four_w1_draw import (
                FourW1SavedDrawService,
            )

            return FourW1SavedDrawService(self, command)
        return super()._general_service(command)

    def _preview_slot(self, command):
        from beta_engine.experiment_gen2.fax_four_w1_draw import four_w1_required_draws

        self._require_entry()
        if four_w1_required_draws(self):
            raise G2IntegrityError("Four-Edition first slot requires exactly three reviewed Saved Draws")
        if self.closed_has("cmd:" + command.command_id):
            raise ValueError("Command ID collides with existing sporting history")
        return L2Runtime._preview_slot(self, command)

    def _require_single_pilot_step(self):
        require_first_w1_successor(self)

    def save(self, revision_id):
        from beta_engine.experiment_gen2.l5store import FAX_FOUR_W1_PILOT_SAVE

        self._require_single_pilot_step()
        return L5Runtime.save(self, revision_id, kind=FAX_FOUR_W1_PILOT_SAVE)
