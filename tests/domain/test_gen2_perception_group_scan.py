"""Exact reference for self-perception before the group traversal experiment."""
import json
import math
from statistics import median
import time

import pytest

from beta_engine.domain.players.attribute_catalog import ATTRIBUTE_TO_GROUP, CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.players.turn_pro_perception import (
    ATTRIBUTE_GROUPS, REFLECTION_ATTRIBUTES, CONFIDENCE_ATTRIBUTE, SelfPerceptionPolicy,
    TurnProObservation, default_self_perception_policy, perceive_self, _normal, _GROUP_MEMBERS,
)

def reference_perceive_self(
    *,
    policy: SelfPerceptionPolicy,
    run_id: str,
    player_id: str,
    attributes: tuple[tuple[str, int], ...],
    seed: int,
    week_ordinal: int,
    ambition: float | None = None,
    professionalism: float | None = None,
    financial_level: int | None = None,
) -> TurnProObservation:
    names = tuple(name for name, _ in attributes)
    if names != CANONICAL_PLAYER_ATTRIBUTES:
        raise ValueError("Self-perception requires the canonical 57 attributes")
    true = dict(attributes)
    reflection = sum(true[name] for name in REFLECTION_ATTRIBUTES) / len(REFLECTION_ATTRIBUTES)
    factor = policy.max_accuracy_factor - (
        policy.max_accuracy_factor - policy.min_accuracy_factor
    ) * min(max(reflection, 0.0), 200.0) / 200.0
    if financial_level is not None:
        raise ValueError("Financial Level is not modelled yet; record it as unknown")
    persistent = (policy.fingerprint, run_id, player_id)
    group_true = {
        group: sum(true[a] for a in CANONICAL_PLAYER_ATTRIBUTES if ATTRIBUTE_TO_GROUP[a] == group)
        / sum(1 for a in CANONICAL_PLAYER_ATTRIBUTES if ATTRIBUTE_TO_GROUP[a] == group)
        for group in ATTRIBUTE_GROUPS
    }
    strongest = max(ATTRIBUTE_GROUPS, key=lambda g: (group_true[g], g))
    level = (
        policy.confidence_bias_per_point * (true[CONFIDENCE_ATTRIBUTE] - 100)
        + factor * policy.level_error_sd * _normal(*persistent, "level")
        + factor * policy.weekly_error_sd * _normal(*persistent, "week", seed, week_ordinal)
    )
    group_sd = dict(policy.group_error_sd)
    group_error = {
        group: factor
        * group_sd[group]
        * (policy.strongest_group_factor if group == strongest else 1.0)
        * _normal(*persistent, "group", group)
        for group in ATTRIBUTE_GROUPS
    }
    perceived = {
        name: true[name]
        + level
        + group_error[ATTRIBUTE_TO_GROUP[name]]
        + factor * policy.attribute_error_sd * _normal(*persistent, "attribute", name)
        for name in CANONICAL_PLAYER_ATTRIBUTES
    }
    overall = sum(perceived.values()) / len(perceived)
    groups = tuple(
        (
            group,
            round(
                sum(perceived[a] for a in CANONICAL_PLAYER_ATTRIBUTES if ATTRIBUTE_TO_GROUP[a] == group)
                / sum(1 for a in CANONICAL_PLAYER_ATTRIBUTES if ATTRIBUTE_TO_GROUP[a] == group),
                6,
            ),
        )
        for group in ATTRIBUTE_GROUPS
    )
    readiness = 1.0 / (
        1.0 + math.exp(-(overall - policy.professional_threshold) / policy.readiness_scale)
    )
    return TurnProObservation(
        player_id=player_id,
        perceived_overall=round(overall, 6),
        perceived_groups=groups,
        perceived_attributes=tuple(
            (name, round(perceived[name], 6)) for name in CANONICAL_PLAYER_ATTRIBUTES
        ),
        financial_level=None,
        ambition=ambition,
        professionalism=professionalism,
        readiness=round(readiness, 12),
        policy_fingerprint=policy.fingerprint,
    )


def scenarios():
    base = default_self_perception_policy()
    narrow = base.model_copy(update={"min_accuracy_factor": 0.8, "max_accuracy_factor": 1.1})
    return [
        dict(policy=base if i % 2 else narrow, run_id="component-run",
             player_id=f"component-{i:04d}", seed=2030001,
             week_ordinal=67 if i % 3 else 14,
             attributes=tuple((name, (i * 13 + j * 7) % 201)
                              for j, name in enumerate(CANONICAL_PLAYER_ATTRIBUTES)),
             ambition=(i % 101) / 100, professionalism=(100 - i % 101) / 100)
        for i in range(1040)
    ]


def test_group_members_preserve_canonical_order():
    assert _GROUP_MEMBERS == tuple(
        (group, tuple(name for name in CANONICAL_PLAYER_ATTRIBUTES if ATTRIBUTE_TO_GROUP[name] == group))
        for group in ATTRIBUTE_GROUPS
    )
    assert sum(len(members) for _, members in _GROUP_MEMBERS) == 57


def test_exact_original_observation_bytes_varied_players_policies_and_weeks():
    for kwargs in scenarios():
        expected = reference_perceive_self(**kwargs)
        actual = perceive_self(**kwargs)
        assert actual.model_dump_json() == expected.model_dump_json()


def test_original_invalid_inputs_still_fail():
    kwargs = scenarios()[0]
    for invalid in (dict(kwargs, attributes=kwargs["attributes"][::-1]),
                    dict(kwargs, financial_level=5)):
        for f in (reference_perceive_self, perceive_self):
            with pytest.raises(ValueError):
                f(**invalid)


def test_same_process_warm_self_perception_abba():
    inputs = scenarios()
    expected = [reference_perceive_self(**k).model_dump_json() for k in inputs]
    samples = []
    for mode in ("A", "B", "B", "A"):
        # Identical keys are already populated; no unbalanced cache warmup.
        fn = reference_perceive_self if mode == "A" else perceive_self
        wall, cpu = time.perf_counter(), time.process_time()
        values = [fn(**k) for k in inputs]
        samples.append(dict(mode=mode, wall_s=time.perf_counter()-wall,
                            cpu_s=time.process_time()-cpu))
        assert [x.model_dump_json() for x in values] == expected
    medians = {mode: {key: median(s[key] for s in samples if s["mode"] == mode)
                      for key in ("wall_s", "cpu_s")} for mode in ("A", "B")}
    print("SELF_PERCEPTION_ABBA " + json.dumps(dict(
        observations_per_leg=len(inputs), medians=medians, samples=samples,
        scope="warm component only, not whole FAX timing"
    ), sort_keys=True))
