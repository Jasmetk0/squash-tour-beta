"""Saved Auto Entry authority on a fork restored before its Main decision."""

import pytest

from tests.api.test_gen2_native_auto_entry import auto, create_auto
from tests.support.gen2_reviewed_campaign import advance_to


@pytest.mark.smoke
def test_restored_fork_recalculates_its_owned_main_stage_without_changing_parent(tmp_path):
    career = create_auto(tmp_path)
    with career.serve() as original:
        original.execute(auto(original, "announce"))
        original.save()
        before_main = advance_to(original, 0, 4)
        main = original.execute(auto(original, "main"))["entry"]
        after_main = original.save()
    branch = "automatic-entry-fork"
    career.fork(branch=branch, revision="native-automatic-entry-fork-v1")
    with career.serve(branch=branch) as alternate:
        alternate.restore(before_main["saved_head_revision_id"])
        restored = alternate.view()
        assert restored["state"]["week"] == before_main["state"]["week"]
        assert restored["saved_head_revision_id"] != after_main["saved_head_revision_id"]
        assert restored["pending_auto_entry"]["stage"] == "main"
        reviewed = auto(alternate, "main")
        repeated = alternate.execute(reviewed)
        assert alternate.execute(reviewed) == repeated
        alternate_main = repeated["entry"]
        assert alternate_main["ranking"] == main["ranking"]
        assert alternate_main["resolution"]["validations"] == main["resolution"]["validations"]
        alternate_saved = alternate.save()
    with career.serve() as original:
        assert original.view()["saved_head_revision_id"] == after_main["saved_head_revision_id"]
        assert "pending_auto_entry" not in original.view()
    assert career.audit(branch=branch)["head"] == alternate_saved["saved_head_revision_id"]
