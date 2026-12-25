"""A native module that is missing, damaged, foreign or outdated costs speed, never a career."""

import json
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import native_encoding, native_module, native_target
from beta_engine.experiment_gen2.match_rng import FLAG as RNG_FLAG, configured_match_rng

PACKAGE = Path(native_module.__file__).parent
BUILT = sorted(PACKAGE.glob("_g2_canonical.*.pyd" if os.name == "nt" else "_g2_canonical.*.so"))
built = pytest.mark.skipif(not BUILT, reason="Compiled extension is not built")


@pytest.fixture(autouse=True)
def forgotten(monkeypatch):
    monkeypatch.setattr(native_module, "_judged", None)
    monkeypatch.delenv(native_module.FLAG, raising=False)


def _use(monkeypatch, module):
    from beta_engine import experiment_gen2

    monkeypatch.setattr(experiment_gen2, "_g2_canonical", module, raising=False)


def _copy(**changes):
    from beta_engine.experiment_gen2 import _g2_canonical as real

    values = {name: getattr(real, name) for name in (*native_module.FUNCTIONS, "WRITER_API", "MODEL_API", "PY_MINOR")}
    return SimpleNamespace(**(values | changes))


@built
def test_the_current_build_is_used():
    assert native_module.native_status().startswith("native module in use")


@built
@pytest.mark.parametrize("changes, reason", [
    ({"WRITER_API": 2}, "another version"),
    ({"PY_MINOR": 9}, "another version"),
    ({"content_bytes": None}, "lacks content_bytes"),
    ({"encode": lambda value: b"{}"}, "does not repeat"),
    ({"match_rng": lambda seed: None}, "check failed"),
])
def test_an_unsuitable_build_leaves_the_work_to_python(monkeypatch, caplog, changes, reason):
    _use(monkeypatch, _copy(**changes))
    monkeypatch.setenv("G2_CPP_CANONICAL", "on")
    monkeypatch.setenv(RNG_FLAG, "1")
    with caplog.at_level(logging.WARNING):
        assert native_encoding.configured_writer(SimpleNamespace(serial_encoding_stats={})) is None
        assert configured_match_rng() is None
    assert reason in native_module.native_status()
    assert len(caplog.records) == 1  # said once, not at every use
    monkeypatch.setenv(RNG_FLAG, "verify")
    with pytest.raises(RuntimeError, match="requires the compiled extension"):
        configured_match_rng()


@built
def test_the_switch_leaves_out_a_good_build(monkeypatch):
    monkeypatch.setenv(native_module.FLAG, "0")
    with pytest.raises(ImportError, match="switched off"):
        native_module.native_module()
    monkeypatch.delenv(native_module.FLAG)
    native_module.native_module()


def test_every_source_change_changes_the_digest(tmp_path):
    assert native_target.source_digest(tmp_path) is None  # a packaged application
    for path in (*PACKAGE.glob("*.cpp"), *PACKAGE.glob("*.hpp")):
        shutil.copyfile(path, tmp_path / path.name)
    digest = native_target.source_digest(tmp_path)
    assert digest == native_target.source_digest(PACKAGE)
    with (tmp_path / "match_rng.hpp").open("ab") as stream:
        stream.write(b"\n")
    assert native_target.source_digest(tmp_path) != digest


def _one_bit(target, _):
    content = bytearray(target.read_bytes())
    content[len(content) // 2] ^= 1
    target.write_bytes(content)


def _other_sources(target, _):
    with (target.parent / "match_rng.hpp").open("ab") as stream:
        stream.write(b"\n")


def _refused(target, record):
    """Recorded as built, and still unusable on this computer."""
    target.write_bytes(b"not a library " * 500)
    sources = native_target.source_digest(target.parent)
    record.write_text(json.dumps(native_target.build_record(target, sources)), encoding="utf-8")


DAMAGE = {
    "missing": lambda target, _: target.unlink(missing_ok=True),
    "empty": lambda target, _: target.write_bytes(b""),
    "half": lambda target, _: target.write_bytes(target.read_bytes()[:target.stat().st_size // 2]),
    "one bit": _one_bit,
    "no record": lambda _, record: record.unlink(),
    "other sources": _other_sources,
    "refused": _refused,
}


@pytest.mark.parametrize("damage, reason", [
    ("missing", "not installed"), ("empty", "differs from the one"), ("half", "differs from the one"),
    ("one bit", "differs from the one"), ("no record", "nothing says"), ("other sources", "other sources"),
    ("refused", "the system refused it"), (None, None)])
def test_a_real_file_in_a_fresh_process(tmp_path, damage, reason):
    """The operating system meets the file itself. Half of a library ends a process that loads it."""
    if damage != "missing" and not BUILT:
        pytest.skip("Compiled extension is not built")
    source = tmp_path / "src"
    shutil.copytree(PACKAGE.parents[1], source, ignore=shutil.ignore_patterns("__pycache__"))
    package = source / "beta_engine/experiment_gen2"
    record, target = package / native_target.RECORD, package / (BUILT[0].name if BUILT else "_")
    if damage is not None:
        DAMAGE[damage](target, record)
    program = ("from beta_engine.experiment_gen2.native_module import native_status\n"
               "from beta_engine.experiment_gen2.match_rng import configured_match_rng\n"
               "print(native_status()); print(configured_match_rng() is not None)")
    done = subprocess.run([sys.executable, "-c", program], capture_output=True, text=True, timeout=120, check=False,
                          env={**os.environ, "PYTHONPATH": str(source), RNG_FLAG: "1"})
    assert done.returncode == 0, done.stderr
    status, generator = done.stdout.splitlines()
    assert (status.startswith("native module in use"), generator) == ((True, "True") if damage is None else (False, "False"))
    assert reason is None or reason in status
