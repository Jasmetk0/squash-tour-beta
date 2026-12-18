"""Reviewed W1 prestart setup calculation, with explicitly frozen inputs."""

import json
from collections.abc import Mapping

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
from beta_engine.domain.saved_run_package_component import RUN_PACKAGE_COMPONENT_KEY
from beta_engine.experiment_gen2.l5store import digest_text
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text

_PRESTART_SCHEMA = "fax_setup_prestart_review_inputs.v1"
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


def _parse_inputs(body):
    if not isinstance(body, dict) or set(body) != {
        "schema_version",
        "tuning",
        "timing_reviews",
    }:
        raise ValueError("Malformed FAX prestart review snapshot")
    if body["schema_version"] != _PRESTART_SCHEMA:
        raise ValueError("Unsupported FAX prestart review schema")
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
    return tuning, reviews


def installed_history(
    origin,
    parent,
    package_state,
    population_components,
    sources: PreparedFaxReferenceSources,
    review_inputs,
):
    """Derive exact History and Edition bindings from fully owned setup inputs."""
    tuning, reviews = _parse_inputs(review_inputs)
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
    result = propose_fax_prestart_history(
        sources=sources,
        installed=package_state,
        world=world,
        lifecycle=lifecycle,
        clock=clock,
        tuning=tuning,
        timing_reviews=reviews,
        following=None,
    )
    state = result.packages
    component = {
        "fingerprint": state.fingerprint,
        "state": state.model_dump(mode="json"),
    }
    receipt = {
        "command": _COMMAND,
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
    return component, receipt
