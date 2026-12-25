"""Reconcile the four path-copy cohorts and controls on a complete experiment checkout."""

import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(os.environ["STORAGE_REPLAY"]).resolve(strict=True)))

from probe_context import digest, finish, parser, save, start
from run_contracts import PLAN, Observer, pytest_args, reconcile, run

SCRIPT = Path(__file__).resolve()
REFERENCE = SCRIPT.with_name("expected.json")
EXPECTED = json.loads(REFERENCE.read_text(encoding="utf-8"))


def evidence_files():
    return {path.name: digest(path) for path in (SCRIPT, REFERENCE)}


def storage_frame(frame):
    if frame.f_code.co_name == "_backup_live":
        frame = frame.f_back
    if frame.f_code.co_name == "compact_copy" and frame.f_code.co_filename.endswith(
        "tests/support/storage_faults.py"
    ):
        return frame.f_locals
    return None


class Openings(Observer):
    """Observe test helpers only. SQLite and the API run unchanged."""

    def __init__(self, directory, mode):
        super().__init__(directory)
        self.mode = mode
        self.openings = {}

    def sqlite_open(self, event, args):
        if event != "sqlite3.connect" or self.mode == "controls":
            return
        caller = sys._getframe(1)
        if caller.f_code.co_name not in ("_open_copy", "read_only_database"):
            return
        values = storage_frame(caller.f_back)
        if values is None:
            return
        target = values["target"]
        source = values["source"]
        row = self.openings.setdefault(
            target, (self.active, type(source).__name__, source if isinstance(source, Path) else None, [])
        )
        row[3].append(args[0])

    def check_targets(self):
        if self.mode == "controls":
            return None
        nodes = [node for node, _, _ in self.selected]
        rows = [validate(nodes, target, row) for target, row in self.openings.items()]
        assert rows == EXPECTED["copies"][self.mode]
        return {
            "all_targets_in_original_order": True,
            "sealed_rw": sum(row[3] for row in rows),
            "path_ro_rw_rw": sum(not row[3] for row in rows),
        }


def validate(nodes, target, row):
    node, source_type, path, openings = row
    writable = target.resolve().as_uri() + "?mode=rw"
    expected = [writable]
    if path is not None:
        expected = [path.resolve().as_uri() + "?mode=ro", writable, writable]
    assert openings == expected
    return [nodes.index(node), target.name, source_type, path is None, len(openings)]


def main():
    args = parser([*EXPECTED["copies"], "controls"]).parse_args()
    info = start(args)
    assert args.pin == EXPECTED["C"] and info["scripts"] == EXPECTED["files"]
    info["review_files"] = evidence_files()
    expected = EXPECTED["controls"]
    if args.mode != "controls":
        expected = [PLAN["rows"][i] for i in PLAN["modes"][args.mode]]
    observer = Openings(args.output, args.mode)
    with TemporaryDirectory(dir=args.output) as scratch:
        info.update(run(observer, pytest_args(args, Path(scratch) / "pytest", expected)))
        if info["status"] == 0:
            reconcile(observer, expected)
            info["target_validation"] = observer.check_targets()
            info["input"] = observer.preserve(Path(scratch))
            info["verified"] = True
    finish(info)
    assert info["review_files"] == evidence_files()
    save(args.output / "result.json", info)
    print("END", args.mode, info["status"], len(observer.selected), info["wall_s"], flush=True)
    return info["status"]


if __name__ == "__main__":
    sys.exit(main())
