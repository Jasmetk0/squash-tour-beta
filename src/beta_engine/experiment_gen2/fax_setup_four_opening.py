"""Rebind the exact reviewed four-Edition split through an inert W1 opening."""

from beta_engine.domain.saved_run_package_component import RUN_PACKAGE_COMPONENT_KEY
from beta_engine.experiment_gen2.fax_setup_prestart import (
    _FOLLOWING_FINGERPRINT,
    _FOUR_IDS,
)
from beta_engine.experiment_gen2.l5store import (
    FAX_SETUP_FOUR_FRESH_HEALTH,
    FAX_SETUP_FOUR_PRESTART_DRAW,
    digest_text,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text

FOUR_HEALTH_PHASE = "reviewed_four_edition_fresh_health_confirmed"
FOUR_HEALTH_COMMAND = "confirm_reviewed_four_fax_fresh_opening_health.v1"
FOUR_HEALTH_REVIEW = "fax_setup_four_fresh_opening_health_review.v1"
FOUR_FRAME_PHASE = "reviewed_four_edition_opening_frame_confirmed"
FOUR_FRAME_COMMAND = "confirm_reviewed_four_fax_opening_frame.v1"


def _scope():
    return {
        "following_plan_fingerprint": _FOLLOWING_FINGERPRINT,
        "materialized_draw_edition_ids": list(_FOUR_IDS[:2]),
        "unassigned_following_field_edition_ids": list(_FOUR_IDS[2:]),
    }


def _verified_receipt(header, receipt, *, kind, command):
    if (
        header["kind"] != kind
        or not isinstance(receipt, dict)
        or receipt.get("command") != command
        or header["steps"] != [digest_text(u_text(receipt))]
    ):
        raise G2IntegrityError(
            "Four-Edition setup requires its exact signed parent receipt"
        )
    review = receipt.get("review")
    if (
        not isinstance(review, dict)
        or receipt.get("review_fingerprint") != digest_text(u_text(review))
        or any(review.get(key) != value for key, value in _scope().items())
        or (review.get("run_id"), review.get("branch_id"))
        != (header["run_id"], header["branch_id"])
        or review.get(RUN_PACKAGE_COMPONENT_KEY)
        != header["components"][RUN_PACKAGE_COMPONENT_KEY]
    ):
        raise G2IntegrityError(
            "Four-Edition setup has a foreign FOLLOWING or Draw scope"
        )
    return review


def reviewed_health_receipt(draw, draw_receipt, health_receipt):
    """Wrap the original identity-only Health model in a distinct four review."""
    review = _verified_receipt(
        draw,
        draw_receipt,
        kind=FAX_SETUP_FOUR_PRESTART_DRAW,
        command="confirm_reviewed_four_prestart_draw.v1",
    )
    if (
        draw["sequence"] != 7
        or review.get("schema") != "fax_setup_four_prestart_draw_review.v1"
        or review.get("parent") != [draw["parent_revision_id"], draw["parent_root"]]
    ):
        raise G2IntegrityError("Four-Edition Health requires the reviewed Stage 7 Draw")
    original = health_receipt["review"]
    if (
        (original["run_id"], original["branch_id"])
        != (draw["run_id"], draw["branch_id"])
        or original["expected_parent"]
        != [draw["revision_id"], digest_text(u_text(draw))]
        or original["draw_step"] != draw["steps"][0]
    ):
        raise G2IntegrityError(
            "Four-Edition Health does not bind the exact Draw parent"
        )
    exact = {
        **original,
        "schema_version": FOUR_HEALTH_REVIEW,
        **_scope(),
        RUN_PACKAGE_COMPONENT_KEY: review[RUN_PACKAGE_COMPONENT_KEY],
    }
    return {
        "command": FOUR_HEALTH_COMMAND,
        "review": exact,
        "review_fingerprint": digest_text(u_text(exact)),
    }


def reviewed_frame_scope(health, health_receipt):
    """Rebind already replayed Stage 8 scope to the fork-free physical frame."""
    review = _verified_receipt(
        health,
        health_receipt,
        kind=FAX_SETUP_FOUR_FRESH_HEALTH,
        command=FOUR_HEALTH_COMMAND,
    )
    parent = [health["parent_revision_id"], health["parent_root"]]
    if (
        health["sequence"] != 8
        or review.get("schema_version") != FOUR_HEALTH_REVIEW
        or review.get("expected_parent") != parent
        or review.get("player_health_state")
        != health["components"].get("player_health_state")
    ):
        raise G2IntegrityError(
            "Four-Edition frame requires the reviewed fresh Health and original Draw"
        )
    return {
        **_scope(),
        "draw_step": review["draw_step"],
        RUN_PACKAGE_COMPONENT_KEY: review[RUN_PACKAGE_COMPONENT_KEY],
    }
