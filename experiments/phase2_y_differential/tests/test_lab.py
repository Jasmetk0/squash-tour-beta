"""Protocol tests and end-to-end CLI checks. No external directories or live careers."""

import json
import os
import subprocess
import sys

import pytest

from experiments.phase2_y_differential import __main__ as cli
from experiments.phase2_y_differential.build import BASE, LAB, REPO, build
from experiments.phase2_y_differential.compare import digest
from experiments.phase2_y_differential.performance import summarize
from experiments.phase2_y_differential.runner import MODULE, classify, diagnose, save
from experiments.phase2_y_differential.scenario import generate, valid


@pytest.mark.parametrize("size", ["quick", "medium", "replay"])
def test_from_seed_in_fresh_processes(size):
    for seed in range(100):
        assert valid(generate(seed, size))
    cmd = [sys.executable, "-B", "-m", MODULE, size, "--generate", "87", "--print-case"]
    for salt in ("0", "9784"):
        env = dict(os.environ, PYTHONHASHSEED=salt)
        assert json.loads(subprocess.check_output(cmd, cwd=REPO, env=env)) == generate(
            87, size
        )


@pytest.mark.parametrize(
    "patch",
    [
        {"version": True},
        {"extra": 1},
        {"rng": "unknown"},
        {"players": 4},
        {"weeks": 53},
        {"operations": []},
        {"operations": ["create", "final"]},
        {"operations": ["create", "week2"]},
        {"operations": ["create", "fork"]},
        {"operations": ["create", "restore-draw"]},
        {"operations": ["create", "create"]},
        {"operations": ["create"] + ["read"] * 80},
    ],
)
def test_dependency_failures(patch):
    assert not valid({**generate(1, "medium"), **patch})


@pytest.mark.parametrize(
    "args",
    [
        ["quick", "--b", "fast-verify"],
        ["quick", "--a-ref", "HEAD"],
        ["quick", "--name", ".."],
        ["quick", "--fault", "rally"],
        ["quick", "--shrink", "0"],
        ["quick", "--timeout", "121"],
    ],
)
def test_unsupported_exit_and_json(args, capsys):
    assert cli.main(args) == 3
    assert json.loads(capsys.readouterr().out)["status"] == "UNSUPPORTED"


@pytest.mark.parametrize(
    "reason,code,complete,verdict",
    [
        ("exit", 0, True, "PASS"),
        ("exit", 0, False, "INCONCLUSIVE"),
        ("exit", 73, False, "INFRA ERROR"),
        ("exit", 3, False, "INFRA ERROR"),
        ("exit", 4, False, "UNSUPPORTED"),
        ("timeout", 0, True, "INCONCLUSIVE"),
        ("cancel", 0, True, "INCONCLUSIVE"),
        ("disk", 0, True, "INFRA ERROR"),
        ("error", None, False, "INFRA ERROR"),
    ],
)
def test_abnormal_exit(reason, code, complete, verdict):
    assert (
        classify(dict(reason=reason, exit_code=code, excerpt=""), complete) == verdict
    )


def test_bad_cache_or_missing_step(tmp_path):
    case = dict(operations=["create"])
    entry = tmp_path / "pair.json"
    ok = dict(
        status="PASS", exit_code=0, reason="exit", samples=[{"operation": "create"}]
    )
    pair = dict(
        status="PASS",
        compared=1,
        case_sha256=digest(case),
        order="AB",
        runs=dict(A=ok, B=ok),
    )

    def write():
        save(entry, dict(pair=pair, seal=digest(["key", pair])))

    write()
    assert cli.restore_pair(entry, "key", case, "AB") == pair
    assert not cli.restore_pair(entry, "key", case, "BA")
    assert not cli.restore_pair(entry, "key2", case, "AB")
    ok["samples"].clear()
    write()
    assert not cli.restore_pair(entry, "key", case, "AB")
    entry.write_bytes(entry.read_bytes()[:-2])
    assert not cli.restore_pair(entry, "key", case, "AB")


def test_only_complete_matching_repeats_count(tmp_path):
    class Drift:
        def pair(self, *_, reverse, **kwargs):
            sample = dict(trace_sha256="changed" if reverse else "same")
            return dict(status="PASS", runs=dict(A=sample, B=sample))

    result = cli.series(
        Drift(), {}, cli.parse(["quick", "--pairs", "2"]), tmp_path, "key"
    )
    assert result["status"] == "INCONCLUSIVE" and "performance" not in result


def test_signal_requires_both_orders():
    def run(slow):
        return dict(
            metrics=dict.fromkeys(
                (
                    "wall_s",
                    "tree_cpu_s",
                    "tree_peak_rss_bytes",
                    "tree_peak_commit_bytes",
                    "read_bytes",
                    "write_bytes",
                    "sample_wall_s",
                    "processes_total",
                ),
                1,
            ),
            samples=[
                dict(
                    operation=name,
                    wall_s=value,
                    cpu_s=1,
                    capture_s=1,
                    db_bytes=0,
                    observation_bytes=3,
                )
                for name, value in [("create", 0.03), ("reopen", slow)]
            ],
        )

    ab = dict(order="AB", runs=dict(A=run(0.01), B=run(0.05)), diff_s=0.01)
    assert summarize([ab])["first_slow"] is None
    assert summarize([ab, dict(ab, order="BA")])["first_slow"]["index"] == 1


@pytest.mark.parametrize(
    "reason,code,verdict,detail",
    [
        ("exit", 0, "INCONCLUSIVE", "incomplete trace or telemetry"),
        ("exit", 73, "INFRA ERROR", "worker exit 73"),
        ("timeout", 1, "INCONCLUSIVE", "timeout"),
        ("disk", None, "INFRA ERROR", "disk"),
    ],
)
def test_failure_reason_in_console_and_report(tmp_path, reason, code, verdict, detail):
    class Aborted:
        def pair(self, *_, **kwargs):
            run = dict(status=verdict, reason=reason, exit_code=code)
            return diagnose(None, None, [run], {})

    report = cli.series(Aborted(), {}, cli.parse(["quick"]), tmp_path, "key")
    assert report["status"] == verdict
    assert report["reason"] == detail


def test_pinned_input():
    assert (
        build(BASE, "off")["tree"]
        == subprocess.check_output(
            ["git", "rev-parse", BASE + "^{tree}"], cwd=REPO, text=True
        ).strip()
    )


def invoke(*args):
    env = dict(
        os.environ, SQUASH_GEN2_DATABASE="foreign.sqlite", G2_CRASH="save_before_commit"
    )
    result = subprocess.run(
        [sys.executable, "-B", "-m", MODULE, *args],
        cwd=REPO,
        text=True,
        capture_output=True,
        env=env,
        timeout=140,
    )
    summary = json.loads(result.stdout)
    path = REPO / summary["report"]
    assert path.is_relative_to(LAB / "work")
    return result.returncode, json.loads(path.read_bytes())


def test_real_cli_sqlite_and_resume():
    args = ("medium", "--b", "fast", "--name", "test-match")
    code, report = invoke(*args)
    assert code == 0 and report["status"] == "PASS", report
    current = report["pairs"][0]
    assert current["runs"]["A"]["trace_sha256"] == current["runs"]["B"]["trace_sha256"]
    last = current["runs"]["B"]["samples"][-1]
    assert last["matches"] == 3 and last["rallies"] > 0 and last["db_bytes"] > 0
    code, other = invoke(*args, "--resume")
    assert code == 0 and other["reused"] == [0] and other["pairs"] == [current]


def test_real_cli_mutated_observation():
    code, report = invoke("medium", "--fault", "rng", "--name", "test-rng")
    assert code == 1 and report["status"] == "FAIL"
    first = report["pairs"][0]["first"]
    assert first["operation"] == "semis" and first["path"].endswith(
        "/events/1/rally_seed"
    )
    assert first["expected"] != first["actual"]
