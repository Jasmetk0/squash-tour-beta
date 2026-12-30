"""Fresh L5 output, mutated only *after* capture, including masked divergence."""

import pytest

from experiments.phase2_y_differential.__main__ import get_case, parse
from experiments.phase2_y_differential.build import BASE, build
from experiments.phase2_y_differential.compare import Trace, compare, decode, digest
from experiments.phase2_y_differential.runner import Lab, execute
from experiments.phase2_y_differential.worker import alter


@pytest.fixture(scope="module")
def observed():
    case = get_case(parse(["medium"]))
    profile = build(BASE, "off")
    with Lab(dict(A=profile, B=profile)) as lab:
        folder = lab.parent / "control"
        result = execute(
            folder,
            lab.roots["A"],
            case,
            profile,
            "none",
            dict(timeout=60, disk_limit=256 << 20),
        )
        assert result["status"] == "PASS", result
        yield case, folder / "trace"
    assert not folder.exists()


@pytest.mark.parametrize(
    "fault,op,target",
    [
        ("normalization", "create", "/owner/branch"),
        ("event", "schedule", "/state/editions/0"),
        ("revision", "week2", "/revision"),
        ("result", "semis", "winner_player_id"),
        ("rally", "semis", "/rally_log/events/1"),
        ("rng", "semis", "/rally_log/events/1/rally_seed"),
        ("order", "semis", "/rally_log/events/0"),
        ("ranking", "publish", "/ranking/0/points"),
    ],
)
def test_one_transient_fault_in_observation(observed, tmp_path, fault, op, target):
    case, original = observed
    path = tmp_path / "altered"
    ops = case["operations"]
    with original.open("rb") as source, Trace(path, digest(case)) as modified:
        for index, name in enumerate(ops):
            i, operation, payload = decode(source.readline())
            assert (i, operation) == (index, name)
            alter(payload, fault, name)
            modified.add(name, payload)
    delta = compare(original, path, digest(case), ops)
    assert delta["status"] == "FAIL" and delta["differing_frames"] == 1
    assert delta["compared"] == len(ops)
    assert delta["first"]["operation"] == op
    assert target in delta["first"]["path"]


def test_incomplete_capture_invalidates_earlier_difference(observed, tmp_path):
    case, original = observed
    path = tmp_path / "partial"
    with original.open("rb") as source, Trace(path, digest(case)) as modified:
        _, op, payload = decode(source.readline())
        alter(payload, "normalization", op)
        modified.add(op, payload)
    outcome = compare(original, path, digest(case), case["operations"])
    assert outcome["status"] == "INCONCLUSIVE" and outcome["first"] is None
