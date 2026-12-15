"""CLI argument boundaries and MatchEngine benchmark subprocess contracts."""

import json
import sys
from pathlib import Path

import pytest

from scripts import ab_match_engine as paired
from scripts import benchmark_match_engine as benchmark
from scripts import edition_entry_timing_browser as entry

pytestmark = pytest.mark.pr_critical


@pytest.fixture
def no_process(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Invalid arguments reached a child process")

    monkeypatch.setattr(paired.subprocess, "Popen", forbidden)


@pytest.mark.parametrize("scenario", ["unknown", "--help", "single set"])
def test_pair_rejects_non_scenarios_before_even_the_first_sample(scenario, no_process):
    with pytest.raises(SystemExit) as exc:
        paired.main(["--a", ".", "--b", ".", "--", "single", scenario])
    assert exc.value.code == 2
    with pytest.raises(ValueError, match="scenario"):
        paired._sample(Path("."), scenario)


@pytest.mark.parametrize("value", ["0", "-1", "1.5", "one"])
def test_counts_must_be_positive_integers(value, no_process):
    with pytest.raises(SystemExit) as exc:
        paired.main(["--a", ".", "--b", ".", "single", "--rounds", value])
    assert exc.value.code == 2
    with pytest.raises(SystemExit) as exc:
        benchmark.main(["all", "--repeats", value])
    assert exc.value.code == 2


@pytest.mark.parametrize("option", ["--api-port", "--web-port"])
@pytest.mark.parametrize("value", ["0", "-1", "65536", "bad"])
def test_port_errors_precede_fixture_creation(option, value, no_process):
    with pytest.raises(SystemExit) as exc:
        entry.main(["--root", "invalid-outside-work", option, value])
    assert exc.value.code == 2


def test_ports_include_both_endpoints():
    assert entry._port("1") == 1
    assert entry._port("65535") == 65535


def test_pair_uses_worktree_as_cwd_and_keeps_interpreter_arguments_fixed(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "source tree"
    (root / "scripts").mkdir(parents=True)
    (root / "scripts" / "benchmark_match_engine.py").write_text(
        "import json, os, sys\n"
        "print(json.dumps([sys.argv[1:], os.environ['PYTHONHASHSEED']]))\n",
        encoding="utf-8",
    )
    for source in (root, root.relative_to(tmp_path)):
        assert paired._sample(source, "single") == [["single", "--repeats=1", "--in-process"], "0"]


def test_all_dispatches_known_scenarios_only(monkeypatch):
    calls = []

    def record(command, *, check, cwd, env):
        assert check and cwd == benchmark.ROOT
        assert env["PYTHONHASHSEED"] == "0"
        assert command[:3] == [sys.executable, "--", str(Path(benchmark.__file__).resolve())]
        assert command[4:] == ["--repeats=2", "--in-process"]
        calls.append(command[3])

    monkeypatch.setattr(benchmark.subprocess, "run", record)
    benchmark.main(["all", "--repeats", "2"])
    assert calls == list(benchmark.SCENARIOS)


def test_pair_all_compares_each_scenario_in_abba_order(monkeypatch, capsys):
    calls = []

    def sample(root, scenario):
        calls.append((root, scenario))
        return {
            "fingerprint": scenario, "wall_seconds": [1], "cpu_seconds": [1],
            "engine_seconds_last": 1, "infrastructure_seconds_last": 0, "peak_rss_mb": 1,
        }

    monkeypatch.setattr(paired, "_sample", sample)
    paired.main(["--a", "A", "--b", "B", "--rounds", "1", "all"])
    assert calls == [(Path(side), name) for name in benchmark.SCENARIOS for side in "ABBA"]
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [row["scenario"] for row in rows] == list(benchmark.SCENARIOS)
    assert all(row["n"] == 2 for row in rows)
