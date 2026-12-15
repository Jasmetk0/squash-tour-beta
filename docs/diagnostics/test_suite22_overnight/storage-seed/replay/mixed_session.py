"""Measure retained W6 and W52 images in one real pytest session and reject an unrelated input."""

import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from probe_context import describe, digest, finish, parser, rss, save, start
from run_contracts import PLAN, Observer, pytest_args, reconcile, run

from beta_engine.api import deps
from tests.support.sqlite_seed import SQLiteSeed
from tests.support.storage_faults import compact_copy

W6 = "storage_fault_seed"
W52 = "prepared_slots_w52"
ADAPTER = "prepared_slots"
GLOBAL = [
    "tests/api/test_calendar_global_slots.py::test_save_reuses_only_an_unchanged_authenticated_sporting_component",
    ["tmp_path_factory", ADAPTER, "tmp_path", "request", "monkeypatch"],
    ["pr_critical", "smoke"],
]


class Simultaneous(Observer):
    def __init__(self, directory):
        super().__init__(directory)
        self.seeds = {}
        self.stages = []

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_fixture_setup(self, fixturedef, request):
        name = fixturedef.argname
        if name not in (W6, W52, ADAPTER):
            return (yield)
        initial = rss()
        started = time.monotonic()
        value = yield
        stats = {
            "name": name,
            "seconds": time.monotonic() - started,
            "before_kib": initial,
            "after_kib": rss(),
            "scope": fixturedef.scope,
        }
        self.stages.append(stats)
        if name == ADAPTER:
            assert value is self.seeds[W52]
            return value
        seed = value[0] if name == W52 else value
        assert name not in self.seeds and isinstance(seed, SQLiteSeed)
        self.seeds[name] = seed
        if name == W6:
            self.inputs.append(stats)
        return value


def check_inputs(observer, directory):
    assert [s["name"] for s in observer.stages] == [W6, W52, ADAPTER]
    small, large = observer.seeds[W6], observer.seeds[W52]
    assert small is not large and small.digest != large.digest
    right = directory / "right.db"
    wrong = directory / "wrong.db"
    compact_copy(small, right)
    try:
        compact_copy(large, wrong)
    except AssertionError as exc:
        assert "W6 calendar" in str(exc)
    else:
        raise AssertionError("The unrelated W52 image reached the storage-fault guard")
    assert describe(right)["calendar"]["weeks_per_year"] == 6
    assert describe(wrong)["calendar"]["weeks_per_year"] == 52
    for seed in observer.seeds.values():
        seed.verify()
    return {
        "images": {
            name: {"sha256": seed.digest.hex(), "bytes": len(seed.image)} for name, seed in observer.seeds.items()
        },
        "simultaneously_retained_bytes": len(small.image) + len(large.image),
        "wrong_calendar": "rejected",
        "prepared_slots_identity": W52,
    }


def main():
    args = parser(("mixed",)).parse_args()
    info = start(args)
    source = Path(__file__)
    info["mixed_script_sha256"] = digest(source)
    original = deps.uuid4
    expected = [PLAN["rows"][PLAN["modes"]["single"][0]], GLOBAL]
    observer = Simultaneous(args.output)
    with TemporaryDirectory(dir=args.output) as scratch:
        root = Path(scratch)
        info.update(run(observer, pytest_args(args, root / "pytest", expected)))
        if info["status"] == 0:
            reconcile(observer, expected)
            assert deps.uuid4 is original
            info["mixed_setup"] = observer.stages
            info.update(check_inputs(observer, root))
            info["verified"] = True
    finish(info)
    assert digest(source) == info["mixed_script_sha256"]
    save(args.output / "result.json", info)
    return info["status"]


if __name__ == "__main__":
    sys.exit(main())
