"""Only generated careers. Usage: python -m experiments.phase2_x_storage proof"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from . import bench, snapshot
from .store import EMPTY, Store, check, file_hash


def proof(case, blobs, meta, directory):
    from . import abnormal, corpus, projection

    source = file_hash(case.path)
    result = {}
    for name, width, segment in (("whole", 0, 0), ("single", 1, 0), ("pack16", 1, 16)):
        path = directory / name
        with Store(path, width=width, segment_mib=segment) as writer:
            pin = writer.put("full", EMPTY, blobs)
        with Store(path) as reader:
            count = reader.verify(pin)
            revisions = snapshot.compare(case, reader, meta)
            result[name] = dict(pin=pin, objects=count, checked_revisions=revisions)
            if name == "single":
                result["index"] = projection.exercise(case, reader, directory)
                sample = next(row for v in case.views for row in v["matches"])
                result["components"] = abnormal.run(directory, slot_bytes=reader.get(sample["digest"]))
            if name == "pack16":
                target = directory / "rematerialized.sqlite"
                _, result["rebuild"] = bench.measure(lambda: snapshot.materialize(reader, meta, target))
                result["continuation"] = corpus.prove_copy(case, target)
    check(source == file_hash(case.path), "frozen source changed")
    result["source_unchanged"] = True
    return result


def _git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def execute(task, directory, weeks, repeats):
    evidence = dict(task=task, git=_git("rev-parse", "HEAD"), tree=_git("rev-parse", "HEAD^{tree}"),
                    dirty=bool(_git("status", "--porcelain", "--untracked-files=all")),
                    command=f"python -m experiments.phase2_x_storage {task} --weeks {weeks} --repeats {repeats}")
    if task == "faults":
        from . import crash
        return dict(evidence, faults=crash.run())
    from . import corpus
    check(bench.memory()[1] >= 1 << 30 and shutil.disk_usage(directory).free >= 2 << 30,
          "insufficient available resources for local corpus")
    case = corpus.generate(directory, weeks)
    blobs, meta, inventory = snapshot.extract(case)
    evidence.update(corpus=case.report, inventory=inventory)
    if task == "proof":
        evidence["proof"] = proof(case, blobs, meta, directory)
    if task in ("bench", "measure"):
        evidence["bench"] = bench.run(case, blobs, directory / "matrix", repeats)
    if task in ("scale", "measure"):
        from . import scale
        evidence["scale"] = scale.run(case, blobs, directory / "growth")
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("proof", "faults", "bench", "scale", "measure"))
    parser.add_argument("--weeks", type=int, choices=(52, 61), default=52)
    parser.add_argument("--repeats", type=int, choices=range(2, 11), default=2)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="x-2489-") as directory:
        report = execute(args.task, Path(directory), args.weeks, args.repeats)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
