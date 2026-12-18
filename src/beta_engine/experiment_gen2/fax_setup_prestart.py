"""Reviewed W1 prestart setup calculation, with explicitly frozen inputs."""

import json
from collections.abc import Mapping

from beta_engine.application.fax_opening_history import (
    FOLLOWING,
    opening_events,
    reviewed_plan,
)
from beta_engine.application.fax_prestart_history_proposal import (
    FaxTimingReview,
    propose_fax_prestart_history,
)
from beta_engine.application.pre_alpha_fax_reference_source import (
    PreparedFaxReferenceSources,
)
from beta_engine.application.saved_initial_world_component import (
    load_saved_initial_world,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.entries import EntryTuningConfig
from beta_engine.domain.players.calendar_lifecycle import CalendarPlayerLifecycleState
from beta_engine.domain.players.saved_week_state import _parse_lifecycle_json
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.saved_run_package_component import RUN_PACKAGE_COMPONENT_KEY
from beta_engine.experiment_gen2.l5store import digest_text
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text

_PRESTART_SCHEMA = "fax_setup_prestart_review_inputs.v1"
_FOLLOWING_SCHEMA = "fax_setup_prestart_four_review_inputs.v1"
# Exact stock reviewed test-only following contract. Its four Editions are not
# a generic extension, nor a new rule/approval for another Run or season.
_FOLLOWING_FINGERPRINT = (
    "3506d6199ef9eb167ffedf6af2e625e6463a7c563f742704cd19e9d1b2adbcfa"
)
_FOUR_IDS = tuple(f"FAX-ACCEPT-WT-{ordinal:03d}" for ordinal in range(1, 5))
_FOLLOWING_COMMAND = "install_reviewed_fax_four_prestart_history.v1"
_TUNING_SCHEMA = "entry_tuning_snapshot.v1"
_TIMING_SCHEMA = "fax_edition_timing_reviews.v1"
_COMMAND = "install_reviewed_fax_w1_prestart_history.v1"


def freeze_inputs(
    tuning: EntryTuningConfig, timing_reviews: Mapping[str, FaxTimingReview]
):
    """Detach caller-owned DTOs; persist a canonical, complete review snapshot."""
    if type(tuning) is not EntryTuningConfig or not isinstance(timing_reviews, Mapping):
        raise ValueError(
            "Prestart preparation requires typed tuning and Edition reviews"
        )
    if any(
        not isinstance(eid, str) or type(review) is not FaxTimingReview
        for eid, review in timing_reviews.items()
    ):
        raise ValueError("Prestart preparation requires typed Edition reviews")
    body = {
        "schema_version": _PRESTART_SCHEMA,
        "tuning": {
            "schema_version": _TUNING_SCHEMA,
            "state": tuning.model_dump(mode="json"),
        },
        "timing_reviews": {
            "schema_version": _TIMING_SCHEMA,
            "state": {
                eid: review.model_dump(mode="json")
                for eid, review in timing_reviews.items()
            },
        },
    }
    # Reparse and compare canonical bytes so model_copy coercions, malformed
    # nested data, ignored extras and non-finite user inputs cannot enter Save.
    _parse_inputs(body)
    return body


def freeze_four_edition_inputs(
    tuning: EntryTuningConfig, timing_reviews: Mapping[str, FaxTimingReview]
):
    """Freeze a distinct opt-in review of the exact stock four-Edition plan."""
    body = {
        **freeze_inputs(tuning, timing_reviews),
        "schema_version": _FOLLOWING_SCHEMA,
        "following": json.loads(u_text(FOLLOWING)),
    }
    _parse_inputs(body)
    return body


def _parse_inputs(body):
    if not isinstance(body, dict):
        raise TypeError("Malformed FAX prestart review snapshot")
    schema = body.get("schema_version")
    fields = {"schema_version", "tuning", "timing_reviews"}
    following = None
    if schema == _FOLLOWING_SCHEMA:
        fields.add("following")
        if (
            canonical_hash(body.get("following")) != _FOLLOWING_FINGERPRINT
            or canonical_hash(FOLLOWING) != _FOLLOWING_FINGERPRINT
        ):
            raise ValueError(
                "Four-Edition setup requires the exact stock FOLLOWING plan"
            )
        following = reviewed_plan(body["following"])
    elif schema != _PRESTART_SCHEMA:
        raise ValueError("Unsupported FAX prestart review schema")
    if set(body) != fields:
        raise ValueError("Malformed FAX prestart review snapshot")
    for key, schema in (("tuning", _TUNING_SCHEMA), ("timing_reviews", _TIMING_SCHEMA)):
        value = body[key]
        if (
            not isinstance(value, dict)
            or set(value) != {"schema_version", "state"}
            or value["schema_version"] != schema
            or not isinstance(value["state"], dict)
        ):
            raise ValueError("Unsupported or malformed FAX prestart input")
    raw_tuning = body["tuning"]["state"]
    raw_reviews = body["timing_reviews"]["state"]
    tuning = EntryTuningConfig.model_validate_json(
        json.dumps(raw_tuning, allow_nan=False)
    )
    reviews = {
        eid: FaxTimingReview.model_validate_json(json.dumps(value, allow_nan=False))
        for eid, value in raw_reviews.items()
    }
    if u_text(tuning.model_dump(mode="json")) != u_text(raw_tuning) or u_text(
        {eid: value.model_dump(mode="json") for eid, value in reviews.items()}
    ) != u_text(raw_reviews):
        raise ValueError(
            "FAX prestart inputs do not exactly round-trip their typed schema"
        )
    if following is not None and (
        set(reviews) != set(_FOUR_IDS)
        or len({review.command_id for review in reviews.values()}) != len(_FOUR_IDS)
    ):
        raise ValueError("Four-Edition setup requires one distinct review per Edition")
    return tuning, reviews, following


def _review_four_release_editions(package_state, week, following):
    reviewed = tuple(opening_events(package_state, week, following=following))
    if tuple(event.event_id for event, _, _ in reviewed) != _FOUR_IDS:
        raise ValueError(
            "Four-Edition setup requires the exact opening release fixture"
        )
    for ordinal, (event, entity, _) in enumerate(reviewed, start=1):
        if (
            entity.provenance != "package"
            or entity.content_fingerprint != entity.source_baseline_fingerprint
            or event.event_level_overrides
            != {"pre_alpha_release_fixture": True, "acceptance_ordinal": ordinal}
            or event.is_world_tour is not True
            or event.tour_level != "WORLD_TOUR"
            or event.is_elite_tour
        ):
            raise ValueError(
                "Four-Edition setup requires unchanged release-test Edition rows"
            )

    return reviewed


def installed_history(
    origin,
    parent,
    package_state,
    population_components,
    sources: PreparedFaxReferenceSources,
    review_inputs,
):
    """Derive exact History and Edition bindings from fully owned setup inputs."""
    tuning, reviews, following = _parse_inputs(review_inputs)
    run_id, branch_id = origin["run_id"], origin["branch_id"]
    clock = RunCalendar.from_metadata(origin["time_frame"])
    world = load_saved_initial_world(
        {
            "run": {"run_calendar": origin["time_frame"]},
            "content": population_components,
        },
        run_id=run_id,
        branch_id=branch_id,
    )
    (life,) = population_components["player_lifecycle"]["states"]
    lifecycle = _parse_lifecycle_json(u_text(life))
    if world is None or not isinstance(lifecycle, CalendarPlayerLifecycleState):
        raise G2IntegrityError(
            "Reviewed prestart History requires exact initial v87 population"
        )
    if following is not None:
        _review_four_release_editions(package_state, lifecycle.week, following)
    result = propose_fax_prestart_history(
        sources=sources,
        installed=package_state,
        world=world,
        lifecycle=lifecycle,
        clock=clock,
        tuning=tuning,
        timing_reviews=reviews,
        following=following,
    )
    state = result.packages
    component = {
        "fingerprint": state.fingerprint,
        "state": state.model_dump(mode="json"),
    }
    receipt = {
        "command": _FOLLOWING_COMMAND if following is not None else _COMMAND,
        "run_id": run_id,
        "branch_id": branch_id,
        "expected_parent": list(parent),
        "expected_population": world.fingerprint,
        "expected_lifecycle": lifecycle.fingerprint,
        "source_package_state_fingerprint": package_state.fingerprint,
        "review_inputs": digest_text(u_text(review_inputs)),
        "history_source_fingerprint": result.history.document.source_fingerprint,
        "timing_edition_ids": [eid for eid, _ in result.history.timings],
        "prestart_package_state_fingerprint": state.fingerprint,
        RUN_PACKAGE_COMPONENT_KEY: digest_text(u_text(component)),
    }
    if following is not None:
        receipt["following_plan_fingerprint"] = _FOLLOWING_FINGERPRINT
    return component, receipt
