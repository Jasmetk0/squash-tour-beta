"""Y3 unit tests with synthetic pair verdicts, no engine runtime."""

from copy import deepcopy
import json
import sqlite3

import pytest

from experiments.phase2_y_differential.shrink import minimize


SIGNATURE = {"operation": "reopen", "rally": 1, "field": "winner"}
FAIL = {"status": "FAIL", "signature": SIGNATURE}
PASS = {"status": "PASS"}
STARTUP = {"status": "FAIL", "signature": {"phase": "startup"}}
SOURCE = {
    "version": 1,
    "weeks": 61,
    "players": 16,
    "rng": "fixture",
    "seed": 71,
    "operations": ["read"] * 21
    + ["draw", "play", "read", "save", "reopen"]
    + ["read"] * 14,
}
CONTEXT = {"builds": ["a", "b"], "profile": "fixture", "fault": "one_rally"}


def legal(trial):
    if trial["players"] not in (2, 4, 8, 16):
        return False
    seen = set()
    for op in trial["operations"]:
        prerequisite = {"play": "draw", "save": "play", "reopen": "save"}.get(op)
        if prerequisite and prerequisite not in seen:
            return False
        seen.add(op)
    return bool(seen)


def verdict(trial):
    assert legal(trial), "invalid candidates must never execute"
    if "reopen" not in trial["operations"]:
        return STARTUP
    if trial["players"] < 8:
        return PASS
    return FAIL


def run(cache, evaluate=verdict, *, source=SOURCE, context=CONTEXT, budget=100):
    return minimize(
        source,
        evaluate=evaluate,
        context=context,
        valid=legal,
        budget=budget,
        cache=cache,
    )


def test_shrink_dependencies_population_and_unique_original_indices(tmp_path):
    source = deepcopy(SOURCE)
    calls = []

    def recording(trial):
        calls.append(deepcopy(trial))
        result = verdict(trial)
        trial["operations"].clear()  # An adapter must not mutate the search.
        return result

    report = run(tmp_path, recording, source=source)
    assert source == SOURCE
    assert report["status"] == "FAIL" and report["complete"]
    assert report["signature"] == SIGNATURE
    assert report["attempts"] == len(calls) <= 100
    assert calls[:2] == [SOURCE, SOURCE]
    assert calls[-2:] == [report["scenario"]] * 2
    assert report["scenario"] == dict(
        SOURCE, players=8, operations=["draw", "play", "save", "reopen"]
    )
    assert report["invalid_skips"] and report["rejected"]["different_failure"]
    assert report["rejected"]["PASS"]
    indices = []
    for edit in report["removed"]:
        if edit["field"] == "operations":
            indices.extend(edit["original_indices"])
            assert [SOURCE["operations"][i] for i in edit["original_indices"]] == edit[
                "values"
            ]
        else:
            assert edit == {"field": "players", "before": 16, "after": 8}
    assert sorted(indices) == [
        i for i, op in enumerate(SOURCE["operations"]) if op == "read"
    ]
    assert json.loads(json.dumps(report)) == report


def test_resume_same_path_and_fresh_confirmations(tmp_path):
    expected = run(tmp_path / "control")
    cache = tmp_path / "resume"
    partial = run(cache, budget=6)
    assert partial["status"] == "FAIL" and partial["stop_reason"] == "budget"
    assert not partial["complete"] and partial["attempts"] <= 6
    resumed = run(cache)
    assert resumed["cache_hits"] and resumed["attempts"] < expected["attempts"]
    assert resumed["removed"] == expected["removed"]
    assert resumed["scenario"] == expected["scenario"]
    replay = run(cache, budget=4)
    assert replay["complete"] and replay["attempts"] == 4


@pytest.mark.parametrize(
    "change",
    [
        {"context": dict(CONTEXT, builds=["a", "c"])},
        {"context": dict(CONTEXT, profile="different")},
        {"context": dict(CONTEXT, fault="different")},
        {"source": dict(SOURCE, weeks=52)},
        {"source": dict(SOURCE, seed=72)},
        {"source": dict(SOURCE, rng="different")},
    ],
)
def test_cache_pins_all_context_and_source_fields(tmp_path, change):
    original = run(tmp_path)
    changed = run(tmp_path, **change)
    assert changed["scope_sha256"] != original["scope_sha256"]
    assert changed["attempts"] == original["attempts"] > 4


def test_stale_success_cannot_replace_fresh_observations(tmp_path):
    completed = run(tmp_path)

    def drift(trial):
        return PASS if trial == completed["scenario"] else verdict(trial)

    result = run(tmp_path, drift)
    assert result["status"] == "INCONCLUSIVE"
    assert result["stop_reason"] == "unstable_final"
    assert not result["complete"] and result["cache_hits"]


@pytest.mark.parametrize("at", [2, 4])
def test_unstable_source_or_candidate(tmp_path, at):
    calls = 0

    def flaky(trial):
        nonlocal calls
        calls += 1
        return PASS if calls == at else FAIL

    report = run(tmp_path, flaky)
    assert calls == at
    assert report["status"] == "INCONCLUSIVE" and not report["complete"]
    assert report["stop_reason"] == ("unstable_source" if at == 2 else "unstable_trial")
    assert report["removed"] == []


@pytest.mark.parametrize(
    "status", ["INFRA ERROR", "UNSUPPORTED", "NOT RUN", "INCONCLUSIVE"]
)
def test_failed_infrastructure_never_shrinks_or_retries(tmp_path, status):
    report = run(
        tmp_path, lambda trial: FAIL if trial == SOURCE else {"status": status}
    )
    assert report["status"] == report["stop_reason"] == status
    assert not report["complete"] and report["scenario"] == SOURCE
    assert report["attempts"] == 3


@pytest.mark.parametrize(
    "outcome", [PASS, {"status": "FAIL"}, {"status": "FAIL", "signature": {}}]
)
def test_requires_specific_original_failure(tmp_path, outcome):
    result = run(tmp_path, lambda _: outcome)
    assert result["status"] == "INCONCLUSIVE" and result["attempts"] == 1
    assert not result["removed"]


def test_json_types_distinguish_signatures_even_if_python_equality_would_pass(tmp_path):
    wrong = dict(FAIL, signature=dict(SIGNATURE, rally=True))
    assert wrong == FAIL
    result = run(tmp_path, lambda trial: FAIL if trial == SOURCE else wrong)
    assert result["complete"] and result["scenario"] == SOURCE
    assert result["rejected"]["different_failure"] > 0
    changed = run(tmp_path, lambda trial: wrong if trial == SOURCE else FAIL)
    assert changed["scope_sha256"] != result["scope_sha256"]


def test_player_reduction_can_unlock_further_operation_removals(tmp_path):
    source = dict(SOURCE, operations=["draw", "read"])

    def conditional(trial):
        if "draw" in trial["operations"] and (
            "read" in trial["operations"] or trial["players"] <= 4
        ):
            return FAIL
        return PASS

    report = run(tmp_path, conditional, source=source)
    assert report["scenario"] == dict(source, players=2, operations=["draw"])
    assert [edit["field"] for edit in report["removed"]] == ["players", "operations"]


@pytest.mark.parametrize("budget", [0, 1, 2, 3, 4, 5, 6, 9, 10, 11])
def test_budget_is_hard_per_invocation(tmp_path, budget):
    report = run(tmp_path, budget=budget)
    assert report["attempts"] <= budget and not report["complete"]
    assert report["stop_reason"] == "budget"
    if budget < 4:
        assert report["status"] == "INCONCLUSIVE"


def test_invalid_source_before_any_engine_call(tmp_path):
    bad = dict(SOURCE, operations=["reopen"])
    report = run(tmp_path, source=bad)
    assert report["attempts"] == 0 and report["stop_reason"] == "invalid_source"


def test_invalid_cache_location_reports_infrastructure_error(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("unchanged", encoding="utf-8")
    report = run(blocker)
    assert report["status"] == "INFRA ERROR" and not report["complete"]
    assert blocker.read_text(encoding="utf-8") == "unchanged"


@pytest.mark.parametrize(
    "outcome",
    [
        None,
        {"status": "FAIL", "signature": True},
        {"status": "FAIL", "signature": {"n": float("nan")}},
    ],
)
def test_invalid_result_is_not_a_witness(tmp_path, outcome):
    report = run(tmp_path, lambda _: outcome)
    assert report["status"] == "INCONCLUSIVE"
    assert report["stop_reason"] == "invalid_result"
    assert report["attempts"] == 1


def test_unrelated_database_at_cache_path_is_not_modified(tmp_path):
    path = tmp_path / "shrink-v1.sqlite3"
    db = sqlite3.connect(path)
    try:
        db.execute("CREATE TABLE unrelated (id INTEGER PRIMARY KEY)")
    finally:
        db.close()
    before = path.read_bytes()
    report = run(tmp_path)
    assert report["status"] == "INFRA ERROR" and report["attempts"] == 2
    assert path.read_bytes() == before


def test_interrupt_keeps_only_completed_decisions(tmp_path):
    calls = 0

    def interrupt(trial):
        nonlocal calls
        calls += 1
        if calls == 10:
            raise KeyboardInterrupt
        return verdict(trial)

    with pytest.raises(KeyboardInterrupt):
        run(tmp_path, interrupt)
    resumed = run(tmp_path)
    assert resumed["cache_hits"] and resumed["complete"]
    assert resumed["removed"] == run(tmp_path / "fresh")["removed"]
