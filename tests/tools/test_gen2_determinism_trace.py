"""Synthetic mutation controls for the L5 trace contract. No engine initialization."""

import json
import os
import subprocess
import sys
from copy import deepcopy
from types import SimpleNamespace

import pytest

from tools import gen2_determinism_trace as trace

pytestmark = pytest.mark.pr_critical


def seal(report):
    report["sha256"] = trace.fingerprint([report["schema"], report["manifest"], report["rows"]])
    return report


@pytest.fixture
def sample():
    build = {
        "os": "Linux",
        "release": "6.1",
        "machine": "x86_64",
        "implementation": "CPython",
        "python": "3.12.16",
        "python_compiler": "Clang 23",
        "python_build": "fixture",
        "sqlite": "3.46.1",
        "zlib": "1.3.1",
        "pydantic": "2.14.2",
        "pydantic_core": "2.50.2",
        "sqlalchemy": "2.1.6",
        "fastapi": "0.162.0",
        "writer_build": "GCC 14.2.0 -O3 C++17",
        "writer_sha256": "a" * 64,
    }
    manifest = {key: "b" * 40 for key in trace.SOURCE}
    manifest.update(
        case=deepcopy(trace.CASE),
        build=build,
        probe_sha256="b" * 64,
        world_sha256="a" * 64,
        fixture_sha256="c" * 64,
        plan_sha256=trace.fingerprint(trace.PLAN),
    )
    rows = []
    for i, key in enumerate(trace.BOUNDARIES):
        layers = trace.COMMON | (trace.COMMAND if i else trace.ORIGIN)
        if i == 20:
            layers |= trace.SLOT
        rows.append(
            {
                "id": key,
                "position": trace.position(i),
                "hashes": {name: trace.fingerprint([i, name]) for name in layers},
            }
        )
    return relink({"schema": trace.SCHEMA, "manifest": manifest, "rows": rows})


def relink(report, origin="1" * 32):
    run, branch = "run-" + origin, "branch-" + origin
    for i, row in enumerate(report["rows"]):
        h = row["hashes"]
        head = trace.saved_id(origin, i)
        h.update(
            run=trace.fingerprint(run),
            branch=trace.fingerprint(branch),
            head=trace.fingerprint(head),
            identity=trace.fingerprint([run, branch, head]),
        )
        if i != len(trace.PLAN):
            h["rng"] = trace.fingerprint(231 if i else 2030001)
        if not i:
            row["origin"] = origin
            continue
        previous = report["rows"][i - 1]["hashes"]
        row["pre"] = {k: previous[k] for k in ("head", "root", "checkpoint", "tour")}
        req = trace.expected_request(
            trace.PLAN[i - 1], trace.saved_id(origin, i - 1), row["pre"], h["preview"]
        )
        h.update(command=trace.fingerprint(req["command"]), step_canonical=trace.fingerprint(req))
        h["receipt_link"] = trace.receipt_link(row["id"], h["step_canonical"], h["result"], h)
    return seal(report)


def test_exact_and_first_difference(sample):
    assert trace.compare(sample, deepcopy(sample))["status"] == "equal"
    other = deepcopy(sample)
    other["rows"][3]["hashes"]["root"] = "e" * 64
    other["rows"][2]["hashes"]["step_raw"] = "d" * 64
    diff = trace.compare(sample, relink(other))
    assert diff["first"]["id"] == "transition-o0"
    assert [row["index"] for row in diff["differences"]] == [2, 3]
    assert set(diff["first"]["hashes"]) == {"step_raw"}
    assert diff["first_by_layer"] == {"step_raw": 2, "root": 3}


@pytest.mark.parametrize(
    "layer",
    [
        "match_identity",
        "match_raw",
        "match_canonical",
        "step_raw",
        "rng",
        "sport",
        "root",
        "observer_raw",
    ],
)
def test_one_nibble_alone_is_different(sample, layer):
    other = deepcopy(sample)
    hashes = other["rows"][-1]["hashes"]
    original = hashes[layer]
    hashes[layer] = original[:-1] + ("0" if original[-1] != "0" else "1")
    diff = trace.compare(sample, seal(other), trace.FACTORS)
    assert diff["status"] == "different"
    assert diff["sport_comparable"] == (layer != "match_identity")
    assert diff["first"]["index"] == 20
    assert diff["first"]["hashes"] == {layer: [original, hashes[layer]]}


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("seed", 42),
        ("weeks", 52),
        ("players", 1040),
        ("slots", True),
        ("last_ordinal", 66),
        ("command_seed", None),
        ("environment", {}),
        ("matches", 2.0),
    ],
)
def test_workload_is_fixed_even_if_both_wrong(sample, key, value):
    sample["manifest"]["case"][key] = value
    with pytest.raises(ValueError, match="workload"):
        trace.compare(seal(sample), sample, trace.FACTORS)


@pytest.mark.parametrize("key", sorted(trace.SOURCE | trace.INPUTS))
def test_no_source_or_fixture_override(sample, key):
    other = deepcopy(sample)
    other["manifest"][key] = "d" * len(other["manifest"][key])
    with pytest.raises(ValueError, match="incomparable|plan"):
        trace.compare(sample, seal(other), trace.FACTORS)


def test_controlled_build_differences_remain_visible(sample):
    other = deepcopy(sample)
    build = other["manifest"]["build"]
    build.update(os="Windows", pydantic="2.12.5", pydantic_core="2.41.5")
    with pytest.raises(ValueError, match="uncontrolled"):
        trace.compare(sample, seal(other), ["os"])
    result = trace.compare(sample, other, ["os", "pydantic"])
    assert result["status"] == "equal"
    assert set(result["build_differences"]) == {"os", "pydantic", "pydantic_core"}
    build["python"] = "3.12.10"
    with pytest.raises(ValueError, match="python"):
        trace.compare(sample, seal(other), trace.FACTORS)
    with pytest.raises(ValueError, match="unknown"):
        trace.compare(sample, sample, ["seed"])


@pytest.mark.parametrize("key", sorted(trace.FIXED.union(*trace.FACTORS.values())))
def test_missing_metadata_fails_even_for_varied_fields(sample, key):
    del sample["manifest"]["build"][key]
    with pytest.raises(ValueError, match="missing"):
        trace.compare(seal(sample), sample, trace.FACTORS)


@pytest.mark.parametrize("bad", [None, "", " ", "unknown", False, 0, "x" * 257, "1.0x"])
def test_bad_version(sample, bad):
    sample["manifest"]["build"]["pydantic"] = bad
    with pytest.raises(ValueError, match="pydantic"):
        trace.validate(seal(sample))


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        (lambda rows: rows.pop(), "missing command"),
        (lambda rows: rows.pop(5), "missing command"),
        (lambda rows: rows.insert(3, rows[2]), "duplicate command"),
        (lambda rows: rows.reverse(), "reordered"),
        (lambda rows: rows[4]["position"].update(ordinal=10), "misaligned"),
        (lambda rows: rows[3]["position"].update(save_id="other"), "misaligned"),
        (lambda rows: rows[2]["position"].update(pre_index=0), "misaligned"),
        (lambda rows: rows[4].update(id="foreign"), "foreign command"),
        (lambda rows: rows[-1]["hashes"].pop("sport"), "missing"),
        (lambda rows: rows[2]["hashes"].update(sport="a" * 64), "foreign"),
        (lambda rows: rows[2]["hashes"].update(root="A" * 64), "digest"),
        (lambda rows: rows[1]["hashes"].update(rng=None), "digest"),
    ],
)
def test_resealed_bad_alignment_or_evidence(sample, mutation, message):
    mutation(sample["rows"])
    with pytest.raises(ValueError, match=message):
        trace.compare(seal(sample), sample)


def test_checksum_schema_and_historical_aggregates(sample):
    sample["rows"][0]["hashes"]["root"] = "f" * 64
    with pytest.raises(ValueError, match="checksum"):
        trace.validate(sample)
    for schema in ("gen2.runner_reference.v1", "gen2.synthetic_l5_trace.v1"):
        with pytest.raises(ValueError, match="schema"):
            trace.compare({"schema": schema, "identity_digest": "a" * 64}, sample)


@pytest.mark.parametrize("raw", [b'{"schema":', b'{"a":1,"a":2}', b"\xff", b" " * (trace.LIMIT + 1)])
def test_bad_files(tmp_path, raw):
    path = tmp_path / "input"
    path.write_bytes(raw)
    with pytest.raises(SystemExit) as exc:
        trace.main(["compare", str(path), str(path)])
    assert exc.value.code == 2


def test_cli_status(tmp_path, sample, capsys):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(trace.encode(sample))
    b.write_bytes(a.read_bytes())
    args = ["compare", str(a), str(b)]
    assert trace.main(args) == 0
    assert json.loads(capsys.readouterr().out)["first"] is None
    b.write_bytes(trace.encode(relink(sample, "2" * 32)))
    assert trace.main(args) == 1
    assert json.loads(capsys.readouterr().out)["first"]["index"] == 0


def test_sport_projection_separates_labels_seeds_and_points():
    # Deliberately minimal doubles exercise extraction, not native execution.
    model = SimpleNamespace(model_dump=lambda mode: {}, model_dump_json=lambda: "{}")
    score = SimpleNamespace(winner_player_id="a", winner_games=11, loser_games=3)
    event = SimpleNamespace(rally_seed="123")
    result = SimpleNamespace(
        **vars(model),
        player_a_id="a",
        player_b_id="b",
        winner_player_id="a",
        retired_player_id=None,
        match_id="m",
        termination_reason=SimpleNamespace(value="completed"),
        rally_log=SimpleNamespace(**vars(model), events=[event], input_snapshot_hash="h"),
        timeline_log=model,
        stamina_log=model,
        sets=[score],
    )
    context = SimpleNamespace(
        **vars(model),
        match_id="m",
        player_a=SimpleNamespace(player=SimpleNamespace(player_id="a")),
        player_b=SimpleNamespace(player=SimpleNamespace(player_id="b")),
    )
    match = SimpleNamespace(
        match_id="m",
        result=result,
        seed=3,
        effective_health=model,
        input_context=context,
        log_anchor_hash="h",
    )
    other = deepcopy(match)
    other.match_id = other.input_context.match_id = other.result.match_id = "second"
    with pytest.raises(ValueError, match="duplicate match"):
        trace.match_hashes([match, match])
    with pytest.raises(ValueError, match="inconsistent match"):
        other.input_context.player_a.player.player_id = "foreign"
        trace.match_hashes([match, other])
    other.input_context.player_a.player.player_id = "a"
    before = trace.match_hashes([match, other])
    context.player_a.player.player_id = result.player_a_id = result.winner_player_id = (
        score.winner_player_id
    ) = "relabeled"
    event.rally_seed = "456"
    after = trace.match_hashes([match, other])
    assert {k for k in before if before[k] != after[k]} == {"match_identity", "rng"}
    score.loser_games += 1
    assert trace.match_hashes([match, other])["sport"] != before["sport"]


@pytest.mark.parametrize(
    ("key", "bad"), [("writer_sha256", "0" * 64), ("writer_build", "GCC"), ("python_build", "unknown")]
)
def test_placeholder_builds(sample, key, bad):
    sample["manifest"]["build"][key] = bad
    with pytest.raises(ValueError):
        trace.validate(seal(sample))


def test_capture_guard_before_runtime(tmp_path, monkeypatch):
    destination = tmp_path / "trace"
    monkeypatch.setenv("PYTHONHASHSEED", "123")
    args = ["capture", str(destination), "--writer-build", "GCC 14.2.0 -O3 C++17"]
    with pytest.raises(SystemExit) as exc:
        trace.main(args)
    assert exc.value.code == 2 and not destination.exists()
    destination.write_bytes(b"keep")
    with pytest.raises(SystemExit) as exc:
        trace.main(args)
    assert exc.value.code == 2 and destination.read_bytes() == b"keep"


def test_two_resealed_swapped_hash_blocks_are_invalid(sample):
    rows = sample["rows"]
    rows[2]["hashes"], rows[3]["hashes"] = rows[3]["hashes"], rows[2]["hashes"]
    with pytest.raises(ValueError, match="wrong head"):
        trace.compare(seal(sample), deepcopy(sample))


@pytest.mark.parametrize("key", ["head", "root", "checkpoint", "tour"])
def test_parent_is_observed_not_just_an_index(sample, key):
    sample["rows"][5]["pre"][key] = "d" * 64
    with pytest.raises(ValueError, match="broken parent"):
        trace.compare(seal(sample), sample)


@pytest.mark.parametrize(
    ("index", "key"),
    [
        (0, "rng"),
        (9, "rng"),
        (1, "command"),
        (4, "step_canonical"),
        (5, "head"),
        (5, "branch"),
        (5, "identity"),
        (1, "run"),
        (9, "result"),
        (10, "root"),
        (8, "preview"),
        (5, "receipt_raw"),
        (2, "receipt_canonical"),
        (4, "receipt_link"),
    ],
)
def test_contradiction_inside_either_trace(sample, index, key):
    sample["rows"][index]["hashes"][key] = "f" * 64
    with pytest.raises(ValueError, match="wrong|broken"):
        trace.compare(seal(sample), sample)


def test_disordered_slot_cannot_establish_a_score_change(sample):
    other = deepcopy(sample)
    other["rows"][-1]["hashes"].update(match_identity="d" * 64, sport="e" * 64, rng="f" * 64)
    diff = trace.compare(sample, seal(other))
    assert diff["status"] == "different" and diff["sport_comparable"] is False
    assert set(diff["first"]["hashes"]) == {"match_identity", "sport", "rng"}


@pytest.mark.parametrize(("key", "value"), [("machine", "aarch64"), ("python", "0.0")])
def test_impossible_target(sample, key, value):
    sample["manifest"]["build"].update(os="Windows")
    sample["manifest"]["build"][key] = value
    with pytest.raises(ValueError, match="unsupported platform"):
        trace.validate(seal(sample))


def test_interrupted_capture_keeps_only_verified_prefix(sample, tmp_path, monkeypatch, capsys):
    def interrupted():
        yield from sample["rows"][:7]
        raise ValueError("secret text or path")

    monkeypatch.setattr(trace, "capture", lambda _: trace.collect(sample["manifest"], interrupted()))
    output = tmp_path / "failed"
    assert trace.main(["capture", str(output), "--writer-build", "GCC 14.2.0 -O3 C++17"]) == 2
    partial = trace.read_trace(output)
    trace.validate(partial, partial=True)
    assert partial["schema"] == trace.PARTIAL and partial["complete"] is False
    assert partial["rows"] == sample["rows"][:7]
    assert partial["failure"] == {"index": 7, "expected": "native-portfolio:decide:3:1", "reason": "contract"}
    assert "secret" not in output.read_text() + capsys.readouterr().err
    with pytest.raises(SystemExit) as exc:
        trace.main(["compare", str(output), str(output)])
    assert exc.value.code == 2
    partial["failure"]["index"] = 2
    with pytest.raises(ValueError, match="boundary"):
        trace.validate(partial, partial=True)


@pytest.mark.parametrize("mode", ["optimized", "cwd", "foreign_namespace"])
def test_capture_refuses_uncontrolled_launch(tmp_path, mode):
    helper = tmp_path / "tools" / "gen2_benchmark_memory.py"
    helper.parent.mkdir()
    helper.write_text("raise RuntimeError('executed foreign helper')")
    paths = [str(trace.ROOT / "src"), str(trace.ROOT)]
    if mode == "foreign_namespace":
        paths.insert(0, str(tmp_path))
    out = tmp_path / "trace"
    cmd = [
        sys.executable,
        *(["-O"] if mode == "optimized" else []),
        "-m",
        "tools.gen2_determinism_trace",
        "capture",
        str(out),
        "--writer-build",
        "GCC 14.2.0 -O3 C++17",
    ]
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("G2_", "BETA_ENGINE_", "SQUASH_GEN2_", "PYTHONOPTIMIZE"))
    }
    result = subprocess.run(
        cmd,
        cwd=tmp_path if mode == "cwd" else trace.ROOT,
        env={**env, **trace.FLAGS, "PYTHONPATH": os.pathsep.join(paths), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert result.returncode == 2 and not out.exists()
    assert "executed foreign helper" not in result.stderr
    assert {
        "optimized": "optimized Python",
        "cwd": "repository root",
        "foreign_namespace": "foreign tools namespace",
    }[mode] in result.stderr


@pytest.mark.parametrize(
    "name", ["beta_engine.experiment_gen2.native_creation", "tools.gen2_benchmark_memory", trace.WRITER]
)
def test_foreign_module_even_when_name_matches(name, tmp_path):
    with pytest.raises(ValueError, match="foreign"):
        trace.verify_module(name, tmp_path / "foreign.py", {})


def test_unknown_or_dirty_helper_is_not_trusted():
    name = "tools.gen2_benchmark_memory"
    with pytest.raises(ValueError, match="untracked"):
        trace.verify_module(name, trace.ROOT / trace.MEMORY, {})
    with pytest.raises(ValueError, match="uncommitted"):
        trace.verify_module(name, trace.ROOT / trace.MEMORY, {trace.MEMORY: "0" * 40})
