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


def test_witness_is_the_shortest_legal_final_prefix():
    from experiments.phase2_y_differential.build import LAB
    from experiments.phase2_y_differential.scenario import valid

    case = cli.get_case(cli.parse([str(LAB / "corpus" / "y2_final.json")]))
    medium = cli.get_case(cli.parse(["medium"]))
    ops = case["operations"]
    assert case == dict(medium, operations=medium["operations"][:9])
    assert ops[-1] == "final" and valid(case)
    # All earlier commands are prerequisites. Deleting the last loses the event.
    for index in range(len(ops) - 1):
        assert not valid(dict(case, operations=ops[:index] + ops[index + 1 :]))


@pytest.mark.parametrize("damage", ["missing", "foreign", "changed"])
def test_real_child_refuses_an_invalid_native_leg_before_opening_sqlite(damage):
    from experiments.phase2_y_differential.runner import Lab, execute
    from experiments.phase2_y_differential.compare import encode
    import hashlib

    source = build(BASE, "off")
    selection = build(BASE, "fast", engine="zig")
    limits = dict(timeout=30, disk_limit=16 << 20)
    # This fixture is *only* for expected rejection. No executable code is
    # supplied. The actual configured worker must refuse it before importing.
    with Lab(dict(A=source, B=source)) as lab:
        root = lab.roots["B"]
        package = root / native.PACKAGE
        suffix = sysconfig.get_config_var("EXT_SUFFIX")
        binary = package / ("_g2_canonical" + suffix)
        payload = b"inert-negative-control"
        binary.write_bytes(payload)
        import runpy

        spec = runpy.run_path(str(package / "native_target.py"))
        record = spec["build_record"](binary, spec["source_digest"](package))
        (package / spec["RECORD"]).write_bytes(encode(record))
        selection["artifact"] = {
            "files": {
                "record": record,
                "abi": suffix,
                "target": native.sha(package / "native_target.py"),
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
        }
        if damage == "missing":
            binary.unlink()
        elif damage == "foreign":
            binary.rename(package / "_g2_canonical.cp999-win_amd64.pyd")
        else:
            binary.write_bytes(payload + b"!")
        folder = lab.parent / "refused"
        result = execute(
            folder, root, cli.get_case(cli.parse(["quick"])), selection, "none", limits
        )
        assert result["status"] == "NOT RUN" and result["exit_code"] == 7, result
        assert result["samples"] == [] and "activation" not in result
        assert not (folder / "cup.sqlite").exists() and not (folder / "trace").exists()


@pytest.mark.parametrize("switch", ["NATIVE_MATCH_RNG", "CPP_CANONICAL"])
def test_one_native_component_removed_from_both_workers_off_control(switch):
    with pytest.raises(ValueError):
        build(BASE, "fast", disable=switch, engine="python")
    with pytest.raises(ValueError):
        build(BASE, "off", engine="zig", without_pool=True)
    with pytest.raises(ValueError):
        build(BASE, "fast", disable="MATCH_WORKERS", engine="zig", without_pool=True)
    config, run, case = fake_leg()
    config.update(without_pool=True, disable=switch)
    row = run["samples"][0]
    row.update(writer_calls=int(switch != "CPP_CANONICAL"), worker_children=0)
    activation = run["activation"]
    activation["selection"] = digest(config)
    activation["effective"].update(
        {"SQUASH_GEN2_" + switch: "0", "SQUASH_GEN2_MATCH_WORKERS": "0"}
    )
    verify_telemetry(config, run, case)
    row["worker_children"] = 1
    with pytest.raises(ValueError, match="worker"):
        verify_telemetry(config, run, case)
    row["worker_children"] = 0
    row["writer_calls"] = 1 - row["writer_calls"]
    with pytest.raises(ValueError, match="writer"):
        verify_telemetry(config, run, case)
