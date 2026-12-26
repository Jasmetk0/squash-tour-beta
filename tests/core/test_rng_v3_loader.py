"""Optional combined writer is loaded in a fresh process, never into the test runner."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from beta_engine.core.portable_rng_v3 import PortableRngV3
from beta_engine.experiment_gen2 import match_rng_v3 as gate


def test_replay_and_missing_writer(monkeypatch):
    load = Mock(side_effect=ImportError)
    monkeypatch.setattr(gate, "native_module", load)
    assert gate.candidate_factory(replay=True) is PortableRngV3
    load.assert_not_called()
    assert gate.candidate_factory() is PortableRngV3


@pytest.mark.parametrize(
    "change",
    [
        {"MATCH_RNG_V3_API": True},
        {"MATCH_RNG_V3_API": 2},
        {"PY_MINOR": -1},
        {"match_rng_v3": None},
        {"match_rng_v3": Mock(side_effect=RuntimeError)},
    ],
)
def test_abi(monkeypatch, change):
    module = SimpleNamespace(PY_MINOR=sys.version_info.minor, match_rng_v3=Mock(side_effect=PortableRngV3))
    monkeypatch.setattr(gate, "native_module", lambda: module)
    assert gate.candidate_factory() is PortableRngV3
    module.MATCH_RNG_V3_API = 1
    assert gate.candidate_factory() is module.match_rng_v3
    vars(module).update(change)
    assert gate.candidate_factory() is PortableRngV3


def test_wrong_draw(monkeypatch):
    class Wrong(PortableRngV3):
        def uniform(self, a, b):
            return 0.0

    module = SimpleNamespace(PY_MINOR=sys.version_info.minor, MATCH_RNG_V3_API=1, match_rng_v3=Wrong)
    monkeypatch.setattr(gate, "native_module", lambda: module)
    assert gate.candidate_factory() is PortableRngV3


CHECK = """
import sys
from pathlib import Path
import beta_engine
beta_engine.__path__.insert(0,sys.argv[1])
from beta_engine import experiment_gen2
assert Path(experiment_gen2.__file__).parent.parent == Path(sys.argv[1])
experiment_gen2.__path__.append(str(Path(beta_engine.__file__).parent / "experiment_gen2"))
from beta_engine.experiment_gen2 import native_module, match_rng_v3 as gate
from beta_engine.experiment_gen2.native_target import supported_target
from beta_engine.core.types import Seed
factory = gate.candidate_factory()
if sys.argv[2] == "valid" and supported_target():
    assert factory is native_module.native_module().match_rng_v3, native_module.native_status()
else:
    assert factory is gate.PortableRngV3
    assert not hasattr(experiment_gen2,"_g2_canonical")
assert gate._check_stream(factory)
assert factory(Seed(42)).random().hex() == "0x1.4762f307200c5p-1"
if sys.argv[2] == "valid":
    from beta_engine.core.rng import match_rng_source
    from scripts import benchmark_match_engine as bench
    for make in (factory, gate.candidate_factory(replay=True)):
        token = match_rng_source.set(make)
        try:
            result = bench.production_match(*bench.match_set()[0])
        finally:
            match_rng_source.reset(token)
        assert bench.digest([result]) == "1143bf9abe0770a4f2a8edbc05d6338b8d1c486f414053822023352932d13857"
"""


@pytest.mark.skipif(os.environ.get("TEST_RNG_V3_LOADER") != "1", reason="requires --loader")
@pytest.mark.parametrize("case", ["valid", "off", "source", "record"])
def test_checked_writer(tmp_path, case):
    folder = Path(__file__).resolve().parents[2] / "build/rng-v3/loader/experiment_gen2"
    copy = shutil.copytree(folder, tmp_path / "experiment_gen2")
    if case == "source":
        (copy / "match_rng_v3.hpp").write_text("// changed", encoding="utf-8")
    if case == "record":
        (copy / "_g2_canonical.build.json").write_text("{}", encoding="utf-8")
    env = dict(os.environ, SQUASH_GEN2_NATIVE="0" if case == "off" else "1")
    subprocess.run([sys.executable, "-c", CHECK, str(tmp_path), case], env=env, check=True)
