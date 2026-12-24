"""Unit checks for the L5 Saved Draw adapter. Real histories run in gen2-fax-w7."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from beta_engine.experiment_gen2 import saved_draw
from beta_engine.experiment_gen2.ledger import G2IntegrityError

pytestmark = pytest.mark.pr_critical


def runtime():
    tour = SimpleNamespace(week=SimpleNamespace(ordinal=1))
    return SimpleNamespace(
        state=tour, signed=tour, pending=[], pointer_id="branch", branch_id="branch",
        head_id="saved", run_id="run", clock="clock",
        summary={"facts": {"root_prefix_verified": True,
                           "migrated_from": {"revision_id": "saved"},
                           saved_draw.KEY: {"edition": {}}}},
    )


def test_review_requires_clean_draft_and_original_sporting_owner():
    owner = runtime()
    assert saved_draw.eligible_sources(owner) == ({"edition": {}}, None)
    owner.pointer_id = "fork"
    with pytest.raises(ValueError, match="sporting Branch"):
        saved_draw.eligible_sources(owner)
    owner.pointer_id = owner.branch_id
    owner.pending.append({})
    with pytest.raises(ValueError, match="clean Saved"):
        saved_draw.eligible_sources(owner)
    owner.pending.clear()
    owner.summary["facts"]["root_prefix_verified"] = False
    with pytest.raises(ValueError, match="authenticated migration"):
        saved_draw.eligible_sources(owner)


@pytest.mark.parametrize("field", ["run_id", "branch_id", "event_id", "source_saved_revision_id", "calendar"])
def test_migration_plan_binds_every_source_identity(monkeypatch, field):
    owner = runtime()
    draw = SimpleNamespace(run_id=owner.run_id, branch_id=owner.branch_id, event_id="edition")
    plan = SimpleNamespace(source=SimpleNamespace(draw=draw), calendar=owner.clock,
                           source_saved_revision_id=owner.head_id)
    reader = Mock(return_value=plan)
    monkeypatch.setattr(saved_draw.CanonicalKnockoutFeederPlan, "model_validate_json", reader)
    assert saved_draw.plan_for(owner, "edition", {}, None) is plan
    setattr(plan if hasattr(plan, field) else draw, field, "other")
    with pytest.raises(G2IntegrityError, match="foreign source"):
        saved_draw.plan_for(owner, "edition", {}, None)


def test_closed_receipt_requires_the_original_position():
    owner = runtime()
    seq = SimpleNamespace(base=1, pages=[], tail=["tail"], _check_segment=Mock())
    owner.closed = {"tour.receipts": seq}
    owner.sink = Mock()
    owner.sink.get_json.return_value = {"start": 1, "elements": ["wrong"]}
    with pytest.raises(G2IntegrityError, match="foreign position"):
        saved_draw.first_receipt(owner)
    owner.sink.get_blob.assert_not_called()
