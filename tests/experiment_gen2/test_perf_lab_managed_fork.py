"""Exercise the diagnostic on disposable copies of both original Saved formats."""

import asyncio
import os
import subprocess
import sys
from contextlib import closing, contextmanager, nullcontext
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools import bench_gen2_recovery as probe
from tools.gen2_perf_lab import fork_review


@pytest.mark.parametrize(
    "extra",
    [
        {"mode": "profile"},
        {"age": -1},
        {"restore_phases": True},
        {"open_only": True},
        {"replay": True},
        {"fork": True},
    ],
)
def test_incompatible_modes_do_not_copy_the_source(monkeypatch, tmp_path, extra):
    monkeypatch.setattr(probe.bench, "configure_benchmark_runtime", lambda: None)
    settings = {"mode": "time", "managed_fork": True, "age": 0, "replay": False}
    settings.update(extra)
    with pytest.raises(ValueError, match="Managed Fork"):
        asyncio.run(probe.run(SimpleNamespace(**settings), tmp_path / "copy"))
    assert not list(tmp_path.iterdir())


def test_bad_phase_sequence_or_interrupted_write_cannot_pass():
    rt = SimpleNamespace(_verify_ancestor=lambda *a, **k: None, _clean_branch_write=nullcontext)
    before = vars(rt).copy()
    target = ("ancestor", "root")
    with (
        pytest.raises(RuntimeError, match="phases"),
        fork_review._timers(rt, nullcontext, target),
        rt._clean_branch_write(),
    ):
        pass
    with pytest.raises(RuntimeError, match="semantic"), fork_review._timers(rt, nullcontext, target):
        rt._verify_ancestor(target, semantic=False)
    with pytest.raises(RuntimeError, match="another ancestor"), fork_review._timers(rt, nullcontext, target):
        rt._verify_ancestor(("other", "root"), semantic=True)
    with pytest.raises(OSError), fork_review._timers(rt, nullcontext, None), rt._clean_branch_write():
        raise OSError("persistence")
    assert vars(rt) == before


def test_native_fork_rechecks_durable_identity_and_retry(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "SQUASH_GEN2_"))}
    env.update(PYTHONHASHSEED="0", SQUASH_GEN2_CPP_CANONICAL="off", BETA_ENGINE_MATCH_WORKERS="0")
    subprocess.run(
        [sys.executable, "-m", "tests.experiment_gen2.test_perf_lab_managed_fork", str(tmp_path)],
        env=env, cwd=Path(__file__).resolve().parents[2], check=True, timeout=120,
    )


def _exercise(tmp):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from tests.experiment_gen2.test_gen2_legacy_saved_rng import MODES, _fixture

    for mode in MODES:
        baseline, data = _fixture(mode)
        run, branch = (baseline["owner"][k] for k in ("run", "source"))
        for age in (0, 1):
            path = tmp / f"{mode}-{age}.sqlite"
            path.write_bytes(data)
            events = []

            @contextmanager
            def measured(stage, events=events):
                events.append(stage)
                yield
                events.append("/" + stage)

            with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as rt:
                source = probe._identity(rt)
                with pytest.raises(ValueError, match="lineage"):
                    fork_review.execute(rt, len(rt.ancestors()), measured)
                evidence = fork_review.execute(rt, age, measured)
                assert evidence["changes"] == 2 and evidence["blobs_written"] == 0
                assert evidence["context"]["hash_seed"] == "0"
                assert source == probe._identity(rt)
                assert events == [
                    "preview", "/preview", "execute",
                    *(["verify_ancestor", "/verify_ancestor"] if age else []),
                    "persistence", "/persistence", "/execute", "repeat", "/repeat",
                ]
            child_id = evidence["receipt"]["branch_id"]
            with (
                closing(L5Store(path, run_id=run)) as store,
                closing(L5Runtime.open(store, run, branch, pointer=child_id)) as child,
            ):
                fork_review.check_child(child, evidence)
                if not age:
                    after = probe._identity(child)
                    assert all(after[k] == source[k] for k in source.keys() - {"lineage", "head"})
                for group, key in (
                    ("receipt", "root"),
                    ("parent", "tour_fingerprint"),
                    ("parent", "checkpoint_fingerprint"),
                    ("parent", "summary"),
                    ("parent", "components"),
                    ("preview", "preview_fingerprint"),
                    ("preview", "branch_id"),
                ):
                    bad = deepcopy(evidence)
                    bad[group][key] = "changed"
                    with pytest.raises(ValueError, match="restart drift"):
                        fork_review.check_child(child, bad)
                with pytest.raises(ValueError, match="restart drift"):
                    fork_review.check_child(child, {**evidence, "parent_lineage": "changed"})


if __name__ == "__main__":
    _exercise(Path(sys.argv[1]))
