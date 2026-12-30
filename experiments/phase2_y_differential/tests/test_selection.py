"""Cold activation boundaries, selection and cache checks. No external build required."""

import json
import sys
import sysconfig
from types import ModuleType

import pytest

from experiments.phase2_y_differential import __main__ as cli
from experiments.phase2_y_differential import native
from experiments.phase2_y_differential.build import BASE, build, child_env
from experiments.phase2_y_differential.compare import digest
from experiments.phase2_y_differential.runner import classify, save, verify_telemetry


def test_no_abi_suffix(tmp_path, monkeypatch):
    monkeypatch.setattr(sysconfig, "get_config_var", lambda _: None)
    with pytest.raises(native.NativeUnavailable, match="ABI"):
        native.checked_files(tmp_path)


@pytest.mark.parametrize(
    "switch", ["MATCH_WORKERS", "STEP_GC_PAUSE", "DRAW_PLAN_REUSE", "FINALS_AHEAD"]
)
def test_only_disable_a_supported_fast_switch(switch):
    assert build(BASE, "fast", disable=switch)["disable"] == switch
    with pytest.raises(ValueError):
        build(BASE, "off", disable=switch)


def test_no_inherited_experiments(tmp_path, monkeypatch):
    monkeypatch.setenv("SQUASH_GEN2_READ_V2", "1")
    monkeypatch.setenv("SQUASH_GEN2_NATIVE", "1")
    monkeypatch.setenv("SQUASH_GEN2_MATCH_WORKERS", "0")
    monkeypatch.setenv("CL", "/broken")
    env = child_env(tmp_path, tmp_path, "fast")
    assert env["SQUASH_GEN2_NATIVE"] == "0"
    assert "SQUASH_GEN2_READ_V2" not in env and "SQUASH_GEN2_MATCH_WORKERS" not in env
    assert "CL" not in native._build_env(tmp_path)
    with pytest.raises(ValueError):
        build(BASE, "fast", disable="READ_V2")


def test_no_silent_fallback_if_tool_missing(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("Y_ZIG", raising=False)
    monkeypatch.setattr(cli, "WORK", tmp_path)
    assert cli.main(["medium", "--b-engine", "zig", "--resume"]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "NOT RUN"
    report = json.loads(next(tmp_path.rglob("report.json")).read_bytes())
    assert report["status"] == "NOT RUN"
    assert "performance" not in report and "pairs" not in report


def test_no_preloaded_extension_or_downgrade(tmp_path, monkeypatch):
    # A hostile earlier import is refused before the local loader is asked.
    pkg = ModuleType("beta_engine")
    pkg.experiment_gen2 = ModuleType("beta_engine.experiment_gen2")
    monkeypatch.setitem(sys.modules, "beta_engine", pkg)
    monkeypatch.setenv("SQUASH_GEN2_NATIVE", "0")
    assert native.activate(tmp_path, None) is None
    with pytest.raises(native.NativeUnavailable, match="selection"):
        native.activate(tmp_path, {})
    monkeypatch.setenv("SQUASH_GEN2_NATIVE", "1")
    with pytest.raises(native.NativeUnavailable, match="missing"):
        native.activate(tmp_path, {})
    pkg.experiment_gen2._g2_canonical = object()
    with pytest.raises(native.NativeUnavailable, match="already"):
        native.activate(tmp_path, {})
    assert (
        classify(dict(reason="exit", exit_code=7, excerpt="NATIVE UNAVAILABLE"), True)
        == "NOT RUN"
    )


def fake_leg():
    config = build(BASE, "fast", engine="zig")
    config["artifact"] = {"files": {"sha256": "expected"}}
    activation = dict(
        selection=digest(config),
        imported_sha256="expected",
        effective={"SQUASH_GEN2_MATCH_WORKERS": "1"},
    )
    sample = dict(
        index=0,
        operation="final",
        wall_s=1,
        cpu_s=1,
        capture_s=0,
        capture_cpu_s=0,
        writer_calls=1,
        db_bytes=1,
        observation_bytes=1,
        matches=3,
        slots=2,
        rallies=10,
        phases={
            p: dict(wall_s=0, cpu_s=0)
            for p in ("command", "preview", "payload", "execute", "save")
        },
    )
    leg = dict(
        status="PASS",
        reason="exit",
        exit_code=0,
        samples=[sample],
        activation=activation,
    )
    return config, leg, {"operations": ["final"]}


@pytest.mark.parametrize(
    "fault",
    ["wrong-file", "fallback", "empty", "missing-phase", "selection", "wrong-override"],
)
def test_no_partial_or_resealed_native_evidence(tmp_path, fault):
    config, run, case = fake_leg()
    verify_telemetry(config, run, case)
    if fault == "wrong-file":
        run["activation"]["imported_sha256"] = "other"
    elif fault == "fallback":
        run["samples"][0]["writer_calls"] = 0
    elif fault == "empty":
        run["activation"]["effective"] = {}
    elif fault == "missing-phase":
        del run["samples"][0]["phases"]["preview"]
    elif fault == "selection":
        config["sha"] = "another"
    else:
        config["disable"] = "MATCH_WORKERS"
        run["activation"]["selection"] = digest(config)
    with pytest.raises(ValueError):
        verify_telemetry(config, run, case)
    pair = dict(
        status="PASS",
        compared=1,
        case_sha256=digest(case),
        order="AB",
        runs=dict(A=run, B=run),
    )
    save(tmp_path / "pair", dict(pair=pair, seal=digest(["key", pair])))
    assert not cli.restore_pair(
        tmp_path / "pair", "key", case, "AB", dict(A=config, B=config)
    )


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ({}, {}, 0),
        ({1: 1, 2: 2}, {1: 3, 2: 4}, 4e-7),
        (None, {}, None),
        ({}, None, None),
        ({1: 3}, {1: 2}, None),
        ({1: 3}, {2: 3}, None),
        ({1: 3}, {}, None),
        ({}, {1: 3}, None),
    ],
)
def test_overlap_refuses_unmatched_lifetimes(a, b, expected):
    from experiments.phase2_y_differential.overlap import delta

    assert delta(a, b) == expected
