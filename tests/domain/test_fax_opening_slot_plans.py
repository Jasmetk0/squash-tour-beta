"""Feeder replay must stay local to the same frozen inputs."""

import pytest

from tests.domain.test_native_canonical_knockout_contracts import _authority
from tests.infrastructure import test_fax_reference_player_draw as fax

pytestmark = [pytest.mark.smoke, pytest.mark.pr_critical]


def test_slot_plan_reuse_requires_the_same_draw_and_binding_in_one_replay(
    tmp_path_factory,
):
    from beta_engine.domain.tournaments.calendar_global_slots import (
        _slot_feeders,
        global_replay_projection_scope,
        match_seed,
        slot_match_id,
    )

    authority = _authority(fax.fax_source.__wrapped__(tmp_path_factory))
    source = _slot_feeders(authority)
    with global_replay_projection_scope():
        verified = _slot_feeders(authority)
        assert verified is not source and verified == source
        assert _slot_feeders(authority) is verified
        for index, node in enumerate(source.topology.plans):
            assert slot_match_id(authority, index) == node.match_id
            assert match_seed(authority, node.match_id) == source.match_seed(
                node.match_id
            )
        for key in ("draw", "canonical_binding"):
            other = authority.model_copy(
                update={key: getattr(authority, key).model_copy()}
            )
            assert _slot_feeders(other) is not verified
        broken = authority.canonical_binding.model_copy(
            update={"source_plan_fingerprint": "0" * 64}
        )
        with pytest.raises(ValueError, match="exact Saved feeder"):
            _slot_feeders(authority.model_copy(update={"canonical_binding": broken}))
    assert _slot_feeders(authority) is not verified
