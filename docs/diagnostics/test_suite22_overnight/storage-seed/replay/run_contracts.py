"""Measure real tests without substituting any fixture, operation, API or database."""

import json
import shutil
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from probe_context import (
    HERE,
    cost,
    describe,
    digest,
    finish,
    parser,
    rss,
    save,
    start,
    timestamp,
    usage,
)

PLAN = json.loads((HERE / "selection.json").read_text(encoding="utf-8"))
BOUNDED = set(PLAN["bounded_tmpfs_skips_run_49381009552"])


def shared(source):
    if isinstance(source, Path):
        return source.name == "base.db" and source.parent.name.startswith("storage-faults")
    return type(source).__name__ == "SQLiteSeed"


class Observer:
    def __init__(self, directory):
        self.directory = directory
        self.rows = []
        self.selected = []
        self.inputs = []
        self.received = None
        self.active = None
        self.copies = {}

    def sqlite_open(self, event, args):
        if event != "sqlite3.connect":
            return
        frame = sys._getframe(1)
        if frame.f_code.co_name != "compact_copy":
            return
        if not frame.f_code.co_filename.endswith("tests/support/storage_faults.py"):
            return
        source = frame.f_locals["source"]
        target = Path(frame.f_locals["target"])
        row = self.copies.setdefault(
            target,
            {
                "node": self.active,
                "target": target.name,
                "source": type(source).__name__,
                "shared": shared(source),
                "opens": 0,
            },
        )
        row["opens"] += 1

    def pytest_runtest_logstart(self, nodeid, location):
        self.active = nodeid

    def pytest_collection_finish(self, session):
        self.selected = [
            [t.nodeid, list(t.fixturenames), [m.name for m in t.iter_markers()]] for t in session.items
        ]
        save(self.directory / "selected.json", self.selected)

    def pytest_runtest_logreport(self, report):
        row = {
            "node": report.nodeid,
            "phase": report.when,
            "status": report.outcome,
            "xfail": hasattr(report, "wasxfail"),
            "seconds": report.duration,
        }
        if report.skipped:
            row["bounded_tmpfs"] = "cannot mount a bounded tmpfs" in str(report.longrepr)
        self.rows.append(row)
        with (self.directory / "phases.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row) + "\n")

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_fixture_setup(self, fixturedef, request):
        if fixturedef.argname != "storage_fault_seed":
            return (yield)
        initial = rss()
        start_time = time.monotonic()
        value = yield
        elapsed = time.monotonic() - start_time
        self.received = value
        self.inputs.append(
            {
                "type": type(value).__name__,
                "seconds": elapsed,
                "scope": fixturedef.scope,
                "rss_before_kib": initial,
                "rss_after_kib": rss(),
            }
        )
        return value

    def preserve(self, directory):
        if self.received is None:
            return None
        saved = directory / "input.db"
        if isinstance(self.received, Path):
            for suffix in ("-wal", "-journal"):
                side = Path(str(self.received) + suffix)
                assert not side.exists() or side.stat().st_size == 0
            initial = digest(self.received)
            with self.received.open("rb") as source, saved.open("xb") as output:
                shutil.copyfileobj(source, output)
        else:
            initial = self.received.digest.hex()
            self.received.clone(saved)
        assert digest(saved) == initial
        return describe(saved)


def reconcile(observer, expected):
    assert expected and observer.selected == expected
    assert len({r[0] for r in expected}) == len(expected)
    assert len(observer.inputs) == int(any("storage_fault_seed" in row[1] for row in expected))
    assert len(observer.rows) == 3 * len(expected)
    for node, _, _ in expected:
        check_phases(observer, node)


def check_phases(observer, node):
    phases = [event for event in observer.rows if event["node"] == node]
    assert not any(event["xfail"] for event in phases)
    assert [event["phase"] for event in phases] == ["setup", "call", "teardown"]
    assert phases[0]["status"] == phases[-1]["status"] == "passed"
    if phases[1]["status"] == "skipped":
        assert node in BOUNDED and phases[1]["bounded_tmpfs"]
    else:
        assert phases[1]["status"] == "passed"


def run(observer, command):
    sys.addaudithook(observer.sqlite_open)
    initial = usage()
    start_time = time.monotonic()
    status = int(pytest.main(command, plugins=[observer]))
    elapsed = time.monotonic() - start_time
    current = usage()
    return {
        "status": status,
        "finished_utc": timestamp(),
        "wall_s": elapsed,
        "process": cost(initial[0], current[0]),
        "children": cost(initial[1], current[1]),
        "setup": observer.inputs,
        "copies": list(observer.copies.values()),
        "selected": observer.selected,
        "phases": observer.rows,
        "nonpass": [row for row in observer.rows if row["status"] != "passed"],
    }


def pytest_args(args, folder, expected):
    assert not folder.exists() and not folder.is_symlink()
    return [
        "-o",
        "addopts=",
        "-o",
        "cache_dir=" + str((args.output / "cache").resolve()),
        "-o",
        "tmp_path_retention_policy=failed",
        "--basetemp",
        str(folder.resolve()),
        "-vv",
        "-rs",
        "--durations=10",
        *(row[0] for row in expected),
    ]


def main():
    cli = parser(PLAN["modes"])
    cli.add_argument("--literal", action="store_true", help="Include # in the pytest temporary directory")
    cli.add_argument("--keep-input", action="store_true", help="Retain a generated donor for later probes")
    args = cli.parse_args()
    info = start(args)
    expected = [PLAN["rows"][index] for index in PLAN["modes"][args.mode]]
    info["target_semantics"] = "literal" if args.literal else "plain"
    info["kept_input_requested"] = args.keep_input
    print("BEGIN", args.output.name, args.mode, info["started_utc"], flush=True)
    observer = Observer(args.output)
    with TemporaryDirectory(dir=args.output) as scratch:
        folder = Path(scratch) / ("pytest#literal" if args.literal else "pytest")
        info.update(run(observer, pytest_args(args, folder, expected)))
        if info["status"] == 0:
            reconcile(observer, expected)
            info["input"] = observer.preserve(args.output if args.keep_input else Path(scratch))
            info["verified"] = True
    finish(info)
    save(args.output / "result.json", info)
    print("END", args.output.name, info["status"], len(observer.selected), info["wall_s"], flush=True)
    return info["status"]


if __name__ == "__main__":
    sys.exit(main())
