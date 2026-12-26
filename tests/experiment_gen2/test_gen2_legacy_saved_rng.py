"""Cross-release L5 witnesses. pytest reads frozen bytes and never creates an opening."""

import gzip
import json
import os
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests/fixtures/gen2_legacy_rng"
MODES = ("checkpoint.v1", "logical-week.v2")
BASE = "c0adda32e6f395b9d2a374657316fba438ca16db"


def _run(phase, path, mode, *owners):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "SQUASH_GEN2_"))}
    env.update(PYTHONPATH=str(ROOT / "src"), PYTHONHASHSEED="0", BETA_ENGINE_MATCH_WORKERS="0")
    output = subprocess.check_output(
        [sys.executable, "-m", "tests.support.gen2_legacy_rng", phase, str(path), mode, *owners],
        cwd=ROOT,
        env=env,
        timeout=120,
    )
    return json.loads(output)


def _compare_mapping(expected, actual, path):
    assert expected.keys() == actual.keys(), f"{path}: {expected.keys() ^ actual.keys()}"
    # Gameplay changes can propagate into several unrelated-looking digests.
    priority = ("matches", "turn_pro_w4", "development", "ranking") if path.endswith(".sport") else ()
    for key in dict.fromkeys((*priority, *expected)):
        if key in expected:
            _compare(expected[key], actual[key], f"{path}.{key}")


def _compare(expected, actual, path):
    """Report a specific sporting field before cascading hash/root changes."""
    if type(expected) is not type(actual):
        raise AssertionError(f"{path}: expected {expected!r}, got {actual!r}")
    if isinstance(expected, dict):
        _compare_mapping(expected, actual, path)
    elif isinstance(expected, list):
        assert len(expected) == len(actual), path
        for i, (a, b) in enumerate(zip(expected, actual, strict=True)):
            _compare(a, b, f"{path}[{i}]")
    elif expected != actual:
        raise AssertionError(f"{path}: expected {expected!r}, got {actual!r}")


def _exercise(tmp_path, mode, raw, owner):
    path = tmp_path / "career.sqlite"
    path.write_bytes(raw)
    owners = owner["run"], owner["source"]
    initial = _run("source", path, mode, *owners)
    restored = _run("child", path, mode, *owners)
    _compare(initial["sport"], restored, mode + ".restored")
    final = _run("verify", path, mode, *owners)
    return {"draw": initial, "source": final[owner["source"]], "restored_child": final["cup-child"]}


def _fixture(mode):
    expected = json.loads((FIXTURES / f"{mode}.json").read_bytes())
    raw = gzip.decompress((FIXTURES / f"{mode}.sqlite.gz").read_bytes())
    assert expected["baseline"] == BASE
    assert sha256(raw).hexdigest() == expected["sqlite_sha256"]
    return expected, raw


@pytest.mark.smoke
@pytest.mark.parametrize("mode", MODES)
def test_legacy_saved_rng(tmp_path, mode):
    expected, raw = _fixture(mode)
    actual = _exercise(tmp_path, mode, raw, expected["owner"])
    for stage in ("draw", "source", "restored_child"):
        for field in ("sport", "audit", "revisions"):
            _compare(expected[stage][field], actual[stage][field], f"{mode}.{stage}.{field}")
    source = actual["source"]["sport"]
    child = actual["restored_child"]["sport"]
    assert (source["development"] == child["development"]) == (mode == "logical-week.v2")

    # A changed outcome must fail independently of the signed roots.
    final = actual["source"]["sport"]["matches"]["native-cup:final"]
    last_set = final["sets"][-1]
    assert final["winner"] == last_set["winner_player_id"]
    final["winner"] = last_set["loser_player_id"]
    with pytest.raises(AssertionError, match=r"source\.sport\.matches\.native-cup:final\.winner"):
        _compare(expected["source"], actual["source"], "source")


@pytest.mark.smoke
@pytest.mark.parametrize("mode", MODES)
def test_legacy_replay_rejects_mutation(tmp_path, mode):
    expected, raw = _fixture(mode)
    path = tmp_path / "original.sqlite"
    path.write_bytes(raw)
    owner = expected["owner"]
    _run("corrupt", path, mode, owner["run"], owner["source"])
    assert path.read_bytes() == raw


def _record(directory):
    """Manual baseline capture to a NEW directory only, never a test fallback."""
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if head != BASE:
        raise RuntimeError(f"Capture requires the original engine at {BASE}")
    subprocess.run(
        ["git", "diff", "--exit-code", BASE, "--", "src", "config", "tests/support/gen2_native.py"],
        cwd=ROOT,
        check=True,
    )
    directory.mkdir()
    for mode in MODES:
        with TemporaryDirectory() as work:
            folder = Path(work)
            snapshot = folder / "original.sqlite"
            owner = _run("freeze", snapshot, mode)
            raw = snapshot.read_bytes()
            evidence = _exercise(folder, mode, raw, owner)
            manifest = dict(baseline=BASE, sqlite_sha256=sha256(raw).hexdigest(), owner=owner, **evidence)
            (directory / f"{mode}.sqlite.gz").write_bytes(gzip.compress(raw, mtime=0))
            (directory / f"{mode}.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    _, destination = sys.argv
    _record(Path(destination))
