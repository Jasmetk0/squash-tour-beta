"""The synthetic review has no authority over other Draws or historical decisions."""
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from beta_engine.experiment_gen2.managed_atp_lucky_losers import Confirmation, Offers, options
from beta_engine.experiment_gen2.managed_atp_templates import DENSE_OPENING, DENSE_PROFILE, require_managed_review

pytestmark = pytest.mark.smoke


def _offers():
    return {"schema_version": "managed_atp_ll_offers.v1", "expected_saved_head": "current",
            "event_id": DENSE_OPENING, "field_fingerprint": "a" * 64, "order_fingerprint": "b" * 64,
            "withdrawals": ("player",), "responses": ({"player_id": "candidate", "status": "available"},)}


@pytest.mark.parametrize("changes", [
    {"withdrawals": ()}, {"withdrawals": (1,)}, {"responses": ()},
    {"responses": ({"player_id": "p", "status": "assumed"},)}, {"event_id": "synthetic-side"},
    {"selection": {}}, {"ranking_policy_sha256": "c" * 64}, {"process": {}}, {"main_window": 3},
    {"replacement_player_id": "candidate"}, {"seed": 1}, {"explicit_confirmation": True},
])
def test_no_assumed_answers_or_client_authorities(changes):
    request = _offers()
    assert Offers.model_validate(request).withdrawals == ("player",)
    with pytest.raises(ValidationError):
        Offers.model_validate({**request, **changes})


@pytest.mark.parametrize("change", ["true", 1, 1.0, None])
def test_no_implicit_consent(change):
    with pytest.raises(ValidationError):
        Confirmation(offers=_offers(), explicit_confirmation=change, expected_preview_fingerprint="e" * 64)


@pytest.mark.parametrize("binding", [None, {}, {"profile_id": DENSE_PROFILE}, {
    "schema_version": "managed_w52_template_binding.v1", "profile_id": DENSE_PROFILE,
    "status": "saved_ancestry_required",
}])
def test_no_review_through_a_partial_or_inactive_binding(binding):
    with pytest.raises(ValueError, match="LL_REQUIRES_MANAGED_ATP_FIXTURE"):
        options(None, binding, "local", "current")


def _raw(event):
    return SimpleNamespace(action="resolve-live-entry", data={
        "schema_version": "native_template_seats.v1", "window": {"process": {"event_id": event}}})


def test_generic_route_requires_local_confirmation_only_for_the_reviewed_draw():
    binding = {"profile_id": DENSE_PROFILE}
    with pytest.raises(ValueError, match="Managed ATP Lucky Loser review"):
        require_managed_review(binding, None, _raw(DENSE_OPENING))
    for other in (None, {}, {"profile_id": "unrelated"}):
        require_managed_review(other, None, _raw(DENSE_OPENING))
    require_managed_review(binding, None, _raw("synthetic-side"))
    command = _raw("invalid")
    for damaged in (None, "main", {"process": []}):
        command.data["window"] = damaged
        require_managed_review(binding, None, command)  # The regular sporting parser still rejects malformed windows.
