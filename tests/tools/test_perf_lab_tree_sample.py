"""Linux diagnostics use an optional observer dependency. This suite does not require it."""

import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from tools.gen2_perf_lab import tree_sample as tree

MODULE = "tests.support.ordinary_template_season_runner"
SEGMENT = ["py", "-m", MODULE, "file", "run", "source", "branch", "53", "78", "head"]


def _process(pid, argv, rss, pss, born=1):
    return SimpleNamespace(
        pid=pid,
        cmdline=lambda: argv,
        create_time=lambda: born,
        memory_full_info=lambda: SimpleNamespace(rss=rss * 1024, pss=pss * 1024),
        cpu_times=lambda: SimpleNamespace(user=3.0, system=0.25),
    )


def test_stages_do_not_log_paths_or_ids_and_have_independent_high_water_marks():
    root = _process(1, ["py", "-m", "pytest"], 50, 25)
    child = _process(2, SEGMENT, 300, 240)
    spawn = _process(
        3, ["py", "-c", "spawn_main(...)", "--multiprocessing-fork"], 80, 60
    )
    gone = _process(4, SEGMENT, 1000, 1000)
    gone.memory_full_info = Mock(side_effect=ProcessLookupError)
    root.children = lambda recursive: [child, spawn, gone]
    probe = SimpleNamespace(Process=lambda pid: root, NoSuchProcess=ProcessLookupError)
    stages = {}
    assert tree._sample(probe, 1, 0.1, stages) == (3, 1, 430, 325)
    child = _process(2, SEGMENT, 295, 255)
    assert tree._sample(probe, 1, 0.4, stages) == (3, 1, 425, 340)
    assert list(stages.values()) == [
        {
            "stage": "play-53-78",
            "samples": 2,
            "first_s": 0.1,
            "last_s": 0.4,
            "rss_kib": 300,
            "pss_kib": 255,
            "cpu_process_s": 3.25,
            "tree_rss_kib": 430,
            "tree_pss_kib": 340,
        }
    ]
    child = _process(
        2,
        ["py", "-m", "beta_engine.experiment_gen2.internal", "audit", "file"],
        270,
        245,
        born=2,
    )
    tree._sample(probe, 1, 12, stages)
    assert [row["stage"] for row in stages.values()] == ["play-53-78", "audit"]


@pytest.mark.parametrize(
    "argv",
    [
        [],
        [*SEGMENT, "extra"],
        SEGMENT[:-1],
        [*SEGMENT[:7], "file", "78", "head"],
        [*SEGMENT[:7], "123456", "78", "head"],
        ["py", "-m", "different", "audit"],
    ],
)
def test_ambiguous_stages_are_unlabelled(argv):
    assert tree._stage(argv) is None


def test_vanished_owner_is_a_zero_sample():
    probe = SimpleNamespace(
        Process=Mock(side_effect=ProcessLookupError), NoSuchProcess=ProcessLookupError
    )
    assert tree._sample(probe, 5, 0.2, {}) == (0, 0, 0, 0)


def test_refuse_to_overwrite_a_report(tmp_path, monkeypatch):
    path = tmp_path / "report.json"
    path.write_text("before", encoding="utf-8")
    monkeypatch.setattr(
        sys, "argv", ["tree_sample", "--json-out", str(path), "--", "command"]
    )
    with pytest.raises(FileExistsError):
        tree.main()
    assert path.read_text(encoding="utf-8") == "before"


@pytest.mark.parametrize("args", [[], ["--", "argument"]])
def test_fresh_observer_required_before_launch(monkeypatch, args):
    monkeypatch.setattr(sys, "platform", "linux")
    previous = SimpleNamespace(
        getrusage=lambda _: SimpleNamespace(ru_maxrss=1), RUSAGE_CHILDREN=1
    )
    monkeypatch.setitem(sys.modules, "resource", previous)
    monkeypatch.setitem(sys.modules, "psutil", SimpleNamespace())
    with pytest.raises(RuntimeError if args else ValueError):
        tree.observe(args)


def test_early_stop_reaps_the_command_and_keeps_the_capacity_error(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    before = SimpleNamespace(
        getrusage=lambda _: SimpleNamespace(ru_maxrss=0), RUSAGE_CHILDREN=1
    )
    monkeypatch.setitem(sys.modules, "resource", before)
    monkeypatch.setitem(sys.modules, "psutil", SimpleNamespace())
    child = Mock(pid=66, returncode=None)
    child.poll.return_value = None
    monkeypatch.setattr(tree.subprocess, "Popen", Mock(return_value=child))
    monkeypatch.setattr(tree, "_sample", Mock(return_value=(1, 0, 300, 270)))
    stop = Mock()
    monkeypatch.setattr(tree, "_stop", stop)
    observer = Mock(side_effect=MemoryError("guard"))
    with pytest.raises(MemoryError, match="guard"):
        tree.observe(["child"], on_sample=observer)
    observer.assert_called_once()
    stop.assert_called_once_with(child)


@pytest.mark.skipif(sys.platform != "linux", reason="A Linux process group")
def test_stop_sends_both_group_signals_before_reaping(monkeypatch):
    events = []
    child = Mock(pid=66, wait=lambda: events.append("wait"))
    monkeypatch.setattr(tree.os, "killpg", lambda pg, sig: events.append((pg, sig)))
    monkeypatch.setattr(tree.time, "sleep", lambda delay: events.append("grace"))
    tree._stop(child)
    assert events == [
        (66, tree.signal.SIGTERM),
        "grace",
        (66, tree.signal.SIGKILL),
        "wait",
    ]


def test_sigterm_during_start_stops_owned_group_and_restores_handler(monkeypatch):
    child = Mock(pid=57, returncode=None)
    previous = tree.signal.getsignal(tree.signal.SIGTERM)

    def launch(args, *, start_new_session):
        assert start_new_session
        tree.signal.getsignal(tree.signal.SIGTERM)(tree.signal.SIGTERM, None)
        return child

    monkeypatch.setattr(tree.subprocess, "Popen", launch)
    stop = Mock()
    monkeypatch.setattr(tree, "_stop", stop)
    with (
        pytest.raises(SystemExit) as exc,
        tree._command(["child"]) as (owned, interrupted),
    ):
        assert owned is child and interrupted
    assert exc.value.code == 128 + tree.signal.SIGTERM
    assert tree.signal.getsignal(tree.signal.SIGTERM) == previous
    stop.assert_called_once_with(child)
