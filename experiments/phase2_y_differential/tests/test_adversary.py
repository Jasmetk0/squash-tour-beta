"""Independent comparator probes. These are capture fixtures, never engine evidence."""

import hashlib
import json
from math import nextafter

import pytest

from experiments.phase2_y_differential import compare as comparator
from experiments.phase2_y_differential.compare import Trace, compare


CASE = "a" * 64
OTHER = "b" * 64
PLAN = ["save", "reopen", "reopen", "audit"]


def _write(path, observed, *, case=CASE, plan=PLAN):
    # Repeated operation names and a common final state defeat name-only joins
    # and binary search on individual state equality. All summaries are equal.
    with Trace(path, case) as trace:
        for index, operation in enumerate(plan):
            state = observed if index == 1 else {"head": "saved-1"}
            trace.add(operation, {"summary": "same-visible-result", "state": state})
    return path


def _difference(tmp_path, left, right, field):
    a = _write(tmp_path / "a", left)
    b = _write(tmp_path / "b", right)
    report = compare(a, b, CASE, PLAN)
    assert report["status"] == "FAIL", report
    first = report["first"]
    assert (first["index"], first["operation"]) == (1, "reopen")
    assert field in first["path"]
    json.dumps(report, allow_nan=False)
    return first


def test_same_input_repeated_reopen_is_clean(tmp_path):
    a = _write(tmp_path / "a", {"rank": 3, "points": 30})
    b = _write(tmp_path / "b", {"rank": 3, "points": 30})
    report = compare(a, b, CASE, PLAN)
    assert report["status"] == "PASS", report
    assert report["first"] is None


def test_same_score_and_summary_hide_one_rally_on_reopen(tmp_path):
    def slot(cause):
        return {
            "slot": 1,
            "matches": {
                "cup:sf2": {
                    "winner": "P1",
                    "sets": [[11, 5], [11, 6], [11, 7]],
                    "rally_log": {"events": [{"cause": "STROKE"}, {"cause": cause}]},
                }
            },
        }

    first = _difference(tmp_path, slot("RETURN_OUT"), slot("RETURN_DOWN"), "cause")
    assert all(
        part in first["path"] for part in ("cup:sf2", "rally_log", "events", "1")
    )
    assert first["expected"] == "RETURN_OUT"
    assert first["actual"] == "RETURN_DOWN"


@pytest.mark.parametrize(
    ("field", "original", "changed"),
    [
        ("winner_player_id", "P1", "P2"),
        ("rally_log", [{"i": 1}, {"i": 2}], [{"i": 1}]),
        ("matches", ["sf1", "sf2"], ["sf2", "sf1"]),
        ("rng_draw", 2**60, 2**60 + 1),
        ("rng_draw", 0.5, nextafter(0.5, 1.0)),
        ("revisions", ["root", "saved-1"], ["saved-1"]),
        ("ranking", [{"points": 30}], [{"points": 29}]),
        ("events", [{"week": 2}], [{"week": 3}]),
        ("event_hash", "0123", "0124"),
        ("elapsed", 1, 2),  # telemetry-like names inside sport are still evidence
        ("player_id", "P\u00e9", "Pe\u0301"),
        ("seed", 1, True),
        ("points", 1, 1.0),
        ("delta", 0.0, -0.0),
    ],
)
def test_no_fuzzy_identity_or_sporting_projection(tmp_path, field, original, changed):
    first = _difference(tmp_path, {field: original}, {field: changed}, field)
    if not isinstance(original, list):
        # Python considers True == 1 == 1.0 and -0.0 == 0.0.
        assert json.dumps(first["expected"]) == json.dumps(original)
        assert json.dumps(first["actual"]) == json.dumps(changed)


def test_absent_is_not_json_null(tmp_path):
    first = _difference(tmp_path, {"revision": None}, {}, "revision")
    assert first["expected"] != first["actual"]


@pytest.mark.parametrize("both", [False, True])
def test_identical_visible_state_cannot_authorize_another_input(tmp_path, both):
    a = _write(tmp_path / "a", {"score": 11}, case=OTHER if both else CASE)
    b = _write(tmp_path / "b", {"score": 11}, case=OTHER)
    assert compare(a, b, CASE, PLAN)["status"] == "UNSUPPORTED"


@pytest.mark.parametrize(
    "wrong",
    [
        PLAN[:-1],
        PLAN + ["audit"],
        [PLAN[1], PLAN[0], *PLAN[2:]],
    ],
)
def test_matching_complete_files_must_also_match_plan(tmp_path, wrong):
    a = _write(tmp_path / "a", {}, plan=wrong)
    b = _write(tmp_path / "b", {}, plan=wrong)
    assert compare(a, b, CASE, PLAN)["status"] not in {"PASS", "FAIL"}


@pytest.mark.parametrize(
    "fault", ["empty", "prefix", "trailing", "changed", "bad_utf8"]
)
def test_identically_damaged_files_are_not_agreement(tmp_path, fault):
    a = _write(tmp_path / "a", {"winner": "player-one"})
    raw = a.read_bytes()
    damaged = {
        "empty": b"",
        "prefix": raw[: len(raw) // 2],
        "trailing": raw + b"{}\n",
        "changed": raw.replace(b"player-one", b"player-two"),
        "bad_utf8": b"\xff" + raw,
    }[fault]
    assert damaged != raw
    a.write_bytes(damaged)
    b = tmp_path / "b"
    b.write_bytes(damaged)
    assert compare(a, b, CASE, PLAN)["status"] not in {"PASS", "FAIL"}


def test_incomplete_tail_invalidates_an_earlier_sporting_difference(tmp_path):
    a = _write(tmp_path / "a", {"winner": "P1"})
    b = _write(tmp_path / "b", {"winner": "P2"})
    # The divergence precedes the cut. A fail-fast reader could accidentally
    # give the shrinker a plausible signature for this incomplete run.
    raw = b.read_bytes()
    assert b"P2" in raw[:-10]
    b.write_bytes(raw[:-10])
    assert compare(a, b, CASE, PLAN)["status"] not in {"PASS", "FAIL"}


@pytest.mark.parametrize(
    "body",
    [
        b'{"seed":1,"seed":2}',
        b'{"seed":NaN}',
        b'{"player":"\xff"}',
        b"{},{}",
        b'{"score":11}{"score":5}',
    ],
)
def test_seal_cannot_substitute_for_valid_records(tmp_path, body):
    # Model two runs of a faulty emitter. Both have a correct transport SHA,
    # neither contains one well-formed observation with unambiguous fields.
    raw = b'[0,"save",' + body + b"]\n"
    footer = ["Y1", CASE, 1, hashlib.sha256(raw).hexdigest()]
    framed = raw + json.dumps(footer, separators=(",", ":")).encode() + b"\n"
    a, b = tmp_path / "a", tmp_path / "b"
    for path in (a, b):
        path.write_bytes(framed)
    assert compare(a, b, CASE, ["save"])["status"] == "INCONCLUSIVE"


def test_an_id_with_slashes_cannot_alias_a_deeper_path(tmp_path):
    key = "a/b~c"
    first = _difference(tmp_path, {key: 1}, {key: 2}, "a~1b~0c")
    assert first["path"] == "/state/a~1b~0c"


def test_equal_prefix_in_long_values_still_identifies_both_values(tmp_path):
    text = "Ž" * 2048
    first = _difference(tmp_path, {"log": text + "x"}, {"log": text + "y"}, "log")
    assert first["expected"]["prefix"] == first["actual"]["prefix"]
    assert first["expected"]["sha256"] != first["actual"]["sha256"]
    assert len(json.dumps(first)) < 3000


def test_literal_absent_marker_and_omission_are_distinct(tmp_path):
    first = _difference(tmp_path, {"revision": {"$absent": True}}, {}, "revision")
    assert first["missing"] == "actual"


def test_observation_error_after_last_operation_is_not_complete(tmp_path):
    a = _write(tmp_path / "a", {})
    b = tmp_path / "b"
    with pytest.raises(RuntimeError, match="crash before seal"):
        with Trace(b, CASE) as trace:
            for operation in PLAN:
                trace.add(operation, {})
            raise RuntimeError("crash before seal")
    assert compare(a, b, CASE, PLAN)["status"] == "INCONCLUSIVE"


def test_missing_input_is_infrastructure_failure(tmp_path):
    a = _write(tmp_path / "a", {})
    assert compare(a, tmp_path / "missing", CASE, PLAN)["status"] == "INFRA ERROR"


def test_sealed_empty_plan_is_not_evidence(tmp_path):
    a = _write(tmp_path / "a", {}, plan=[])
    b = _write(tmp_path / "b", {}, plan=[])
    assert compare(a, b, CASE, [])["status"] == "INCONCLUSIVE"


def test_oversized_middle_observation_is_never_skipped(tmp_path, monkeypatch):
    a = _write(tmp_path / "a", {"log": "a" * 2048})
    b = _write(tmp_path / "b", {"log": "b" * 2048})
    monkeypatch.setattr(comparator, "LIMIT", 1024)
    assert compare(a, b, CASE, PLAN)["status"] == "INCONCLUSIVE"


def test_late_multiple_divergences_agree_across_both_decoders(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    operations = ["load"] * 300
    for target, delta in ((a, 0), (b, 1)):
        with Trace(target, CASE) as trace:
            for i, operation in enumerate(operations):
                trace.add(operation, {"seed": i + (delta if i in (279, 293) else 0)})
    normal = compare(a, b, CASE, operations)
    assert normal == compare(a, b, CASE, operations, eager=True)
    assert normal["status"] == "FAIL"
    assert normal["first"]["index"] == 279
    assert normal["compared"] == 300
    assert normal["differing_frames"] == 2
