"""A/B control plane. Child exit, trace coverage and oracle verdict are separate."""

import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

from .build import WORK, child_env, snapshot
from .compare import compare, decode, digest, encode, sealed
from .supervisor import run_process
from .scenario import CHAIN

MODULE = "experiments.phase2_y_differential"
FAULTS = (
    "none",
    "command",
    "result",
    "rally",
    "order",
    "rng",
    "ranking",
    "event",
    "revision",
    "normalization",
    "reread",
    "incomplete",
    "crash",
    "timeout",
)


def file_digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def classify(run, complete):
    if run["reason"] in ("timeout", "cancel"):
        return "INCONCLUSIVE"
    if run["reason"] != "exit":
        return "INFRA ERROR"
    if run["exit_code"] == 0:
        return "PASS" if complete else "INCONCLUSIVE"
    if run["exit_code"] == 3 and "ORACLE " in run["excerpt"]:
        return "FAIL"
    return "UNSUPPORTED" if run["exit_code"] == 4 else "INFRA ERROR"


def execute(folder, root, case, build, fault, limits):
    folder.mkdir()
    (folder / "case.json").write_bytes(encode(case))
    argv = [sys.executable, "-B", "-P", "-S", "-m", MODULE + ".worker", fault]
    env = child_env(root, folder, build["profile"])
    if setting := build.get("disable"):
        env["SQUASH_GEN2_" + setting] = "0"
    env["Y_TRACE_LIMIT"] = str(limits["disk_limit"])
    run = run_process(argv, cwd=folder, env=env, **limits)
    if (
        run["reason"] == "exit"
        and run["exit_code"] == 6
        and "TRACE LIMIT" in run["excerpt"]
    ):
        run["reason"] = "disk"
    run["command"] = ["python", *argv[1:]]
    samples = []
    trace = folder / "trace"
    complete = False
    try:
        with (folder / "samples").open("rb") as file:
            for index, op in enumerate(case["operations"]):
                sample = decode(file.readline(4096))
                if (
                    not isinstance(sample, dict)
                    or type(sample.get("index")) is not int
                    or sample["index"] != index
                    or sample.get("operation") != op
                    or any(
                        type(sample.get(k)) not in (int, float) or sample[k] < 0
                        for k in (
                            "wall_s",
                            "cpu_s",
                            "capture_s",
                            "db_bytes",
                            "matches",
                            "rallies",
                            "slots",
                            "observation_bytes",
                        )
                    )
                ):
                    raise ValueError("bad timing sample")
                required = (
                    {"command", "preview", "payload", "execute", "save"}
                    if op in CHAIN[1:]
                    else set()
                )
                if (
                    not isinstance(sample.get("phases"), dict)
                    or sample["phases"].keys() != required
                ):
                    raise ValueError("incomplete phase timing")
                samples.append(sample)
            complete = not file.read(1) and sealed(
                trace, digest(case), case["operations"]
            )
    except (OSError, ValueError):
        pass
    run.update(samples=samples, status=classify(run, complete))
    if trace.exists():
        run.update(trace_bytes=trace.stat().st_size, trace_sha256=file_digest(trace))
    return run


def diagnose(a, b, runs, case, *, eager=False):
    for run in runs:
        if run["status"] != "PASS":
            cause = run["reason"]
            if cause == "exit":
                cause = (
                    "incomplete trace or telemetry"
                    if run["exit_code"] == 0
                    else f"worker exit {run['exit_code']}"
                )
            result = dict(status=run["status"], reason=cause, first=None)
            if result["status"] == "FAIL":
                index = len(run["samples"])
                operation = (
                    case["operations"][index]
                    if index < len(case["operations"])
                    else "integrity"
                )
                result["signature"] = dict(
                    oracle=run["excerpt"].strip(), operation=operation, after=index
                )
                result["first"] = dict(
                    index=index, operation=operation, oracle=run["excerpt"].strip()
                )
            return result
    delta = compare(a, b, digest(case), case["operations"], eager=eager)
    if first := delta["first"]:
        delta["signature"] = {
            k: first[k] for k in ("operation", "path", "expected", "actual", "missing")
        }
    return delta


class Lab:
    def __init__(self, context):
        self.context = context

    def __enter__(self):
        WORK.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="run-", dir=WORK)
        self.parent = Path(self.temp.name)
        try:
            self.roots = {
                side: snapshot(self.context[side]["sha"], self.parent) for side in "AB"
            }
        except BaseException:
            self.temp.cleanup()
            raise
        return self

    def __exit__(self, *_):
        self.temp.cleanup()

    def pair(self, case, reverse=False, diff_bench=False):
        with tempfile.TemporaryDirectory(dir=self.parent) as tmp:
            directory = Path(tmp)
            order = "BA" if reverse else "AB"
            runs = {}
            for side in order:
                limits = self.context["limits"]
                if shutil.disk_usage(directory).free < limits["disk_limit"]:
                    runs[side] = dict(status="INFRA ERROR", reason="disk")
                else:
                    runs[side] = execute(
                        directory / side,
                        self.roots[side],
                        case,
                        self.context[side],
                        self.context["fault"] if side == "B" else "none",
                        limits,
                    )
                if runs[side]["status"] != "PASS":
                    break
            paths = [directory / side / "trace" for side in "AB"]
            started = time.perf_counter()
            delta = diagnose(*paths, runs.values(), case)
            delta["diff_s"] = time.perf_counter() - started
            if diff_bench and delta["status"] == "PASS":
                measurements = {"one": [], "two": []}
                for key in ("two", "one", "one", "two") * 2:
                    started = time.perf_counter()
                    check = diagnose(*paths, runs.values(), case, eager=key == "two")
                    measurements[key].append(time.perf_counter() - started)
                    if check["status"] != "PASS":
                        raise ValueError("differential validation modes disagree")
                delta["decode_benchmark_s"] = measurements
            for side in "AB":
                runs.setdefault(side, dict(status="NOT RUN"))
            return dict(**delta, runs=runs, order=order, case_sha256=digest(case))


def save(path, data):
    raw = encode(data)
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(raw)
    os.replace(tmp.name, path)


def load(path):
    return json.loads(path.read_bytes())
