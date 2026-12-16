"""Offline cost calibration from pinned, complete Fast CI telemetry.

Run with python -m tools.critical_costs. Never called by CI to choose tests.
The only proposed CI input is the JSON of per-module timing hints.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
from itertools import chain
from math import isclose, isfinite
from pathlib import Path
from statistics import mean, median, pstdev

from tools.run_pr_critical_shard import (
    SHARED_SETUP_SECONDS,
    assign_modules,
    module_ids_digest,
)
from tools.verify_critical_matrix import verify


@dataclass(frozen=True)
class Module:
    cases: int
    ids: str
    shard: int
    phase_seconds: float


@dataclass
class Capture:
    modules: dict[str, Module]
    setups: dict[str, list[tuple[str, float]]]

    def exclusive(self) -> dict[str, float]:
        """Charge a paid session fixture once, outside its first consumer."""
        costs = {path: row.phase_seconds for path, row in self.modules.items()}
        for path, duration in chain.from_iterable(self.setups.values()):
            costs[path] -= duration
            if costs[path] < 0:
                raise ValueError(f"Fixture charge exceeds the observed phases in {path}")
        return costs

    def case_counts(self):
        return Counter({name: row.cases for name, row in self.modules.items()})

    def paid_setups(self):
        """One observed mean per fixture, regardless of parallel jobs."""
        return {key: mean(value for _, value in entries) for key, entries in self.setups.items()}

    def add_shard(self, path, pin, groups, reference):
        summary, events = read_telemetry(path, pin)
        totals, charges = shard_costs(events, summary, groups)
        nodes = events[0]["node_ids"]
        ordered = [node for node in reference if module_of(node) in totals]
        if self.modules.keys() & totals.keys() or nodes != ordered:
            raise ValueError(f"Module split, reordered or omitted in {path.name}")
        for name, charge in charges.items():
            self.setups[name].append(charge)
        for module, ids in per_module(nodes).items():
            self.modules[module] = Module(len(ids), module_ids_digest(ids), summary["partition"], totals[module])


def per_module(nodes):
    modules = defaultdict(list)
    for node in nodes:
        modules[module_of(node)].append(node)
    return modules


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def seconds(row):
    value = row["seconds"]
    if type(value) not in (int, float):
        raise ValueError("Invalid elapsed time")
    if not isfinite(value) or value < 0:
        raise ValueError("Invalid elapsed time")
    return value


def module_of(node):
    return node.split("::", 1)[0]


class ShardCosts:
    """Match reviewed session setups to the next consuming pytest phase."""

    def __init__(self, groups):
        self.groups = groups
        self.pending = {}
        self.charges = {}
        self.phases = Counter()
        self.modules = Counter()

    def fixture(self, row):
        source, name = row["fixture"].rsplit("::", 1)
        if name not in self.groups:
            return
        if row["scope"] != "session" or source.rsplit(":", 1)[0] != "tests/api/conftest.py":
            raise ValueError(f"Unexpected shared fixture provider for {name}")
        if name in self.pending or name in self.charges:
            raise ValueError(f"Duplicate shared fixture {name}")
        self.pending[name] = seconds(row)

    def phase(self, row):
        path = module_of(row["node_id"])
        duration = seconds(row)
        self.phases[row["phase"]] += duration
        self.modules[path] += duration
        if self.pending:
            self.assign_setups(row["phase"], path, duration)

    def assign_setups(self, phase, path, duration):
        if phase != "setup" or sum(self.pending.values()) > duration:
            raise ValueError("Cannot attribute fixture cost to setup")
        for name, elapsed in self.pending.items():
            if path not in self.groups[name]:
                raise ValueError(f"Unreviewed consumer {path} of {name}")
            self.charges[name] = path, elapsed
        self.pending.clear()

    def validate(self, published):
        expected = {key for key, paths in self.groups.items() if self.modules.keys() & paths}
        if self.pending or self.charges.keys() != expected:
            raise ValueError("Incomplete shared setup evidence")
        check_phase_totals(self.phases, published)


def check_phase_totals(observed, published):
    if observed.keys() != published.keys():
        raise ValueError("Missing or unexpected phases")
    for key, value in observed.items():
        if not isclose(value, published[key], abs_tol=1e-6):
            raise ValueError("Observed phases differ from the published totals")


def shard_costs(events, summary, groups):
    """Use complete phase reports. Attribute only reviewed, outer session setups."""
    shard = ShardCosts(groups)
    for row in events:
        if row["kind"] == "fixture_setup":
            shard.fixture(row)
        elif row["kind"] == "phase":
            shard.phase(row)
    shard.validate(summary["phase_seconds"])
    return shard.modules, shard.charges


def capture_digest(directory: Path) -> str:
    """Bind all summaries, events and outcomes, including the reported timings."""
    digest = sha256()
    for path in sorted(directory.glob("*/*")):
        name = path.relative_to(directory).as_posix().encode("utf-8")
        digest.update(name + b"\0" + sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def expected_reports(directory, attempt, partitions):
    names = ["collection", *(f"shard-{i}" for i in partitions)]
    paths = [directory / f"pytest-{name}-attempt-{attempt}" for name in names]
    if set(directory.glob("pytest-*-attempt-*")) != set(paths):
        raise ValueError("Expected one complete isolated attempt per capture")
    return paths


def verify_outcomes(directory, pin, partitions):
    results = verify(directory, str(pin["run"]), pin["head"], partitions)
    encoded = json.dumps(results, sort_keys=True, separators=(",", ":")).encode()
    report = directory / f"critical-results-attempt-{pin['attempt']}" / "results.json"
    if encoded != report.read_bytes() or sha256(encoded).hexdigest() != pin["results_sha256"]:
        raise ValueError("Outcomes do not match the pinned report")


def verified_paths(directory: Path, pin):
    partitions = list(range(pin["shards"]))
    paths = expected_reports(directory, pin["attempt"], partitions)
    if capture_digest(directory) != pin["input_sha256"]:
        raise ValueError(f"Unreviewed telemetry in {directory.name}")
    verify_outcomes(directory, pin, partitions)
    return paths


def check_run(summary, pin, name):
    ci = summary["ci"]
    if ci["sha"] != pin["checkout"] or ci["run_attempt"] != str(pin["attempt"]):
        raise ValueError(f"Wrong checkout or attempt for {name}")
    environment = pin["environment"]
    if {key: summary[key] for key in environment} != environment:
        raise ValueError(f"Wrong environment for {name}")


def read_telemetry(path, pin):
    summary = read_json(path / "summary.json")
    check_run(summary, pin, path.name)
    with (path / "events.jsonl").open(encoding="utf-8") as stream:
        events = list(map(json.loads, stream))
    if not events or events[0]["kind"] != "selection":
        raise ValueError("Expected the original selection before any phases")
    return summary, events


def read_capture(directory: Path, pin, groups) -> Capture:
    """Verify one archived v1 attempt, independent of all other runs."""
    collection, *shards = verified_paths(directory, pin)
    _, reference = read_telemetry(collection, pin)
    observed = Capture({}, defaultdict(list))
    for path in shards:
        observed.add_shard(path, pin, groups, reference[0]["node_ids"])
    if observed.setups.keys() != groups.keys():
        raise ValueError("Missing fixture evidence")
    return observed


def training_samples(training):
    """Only runs with matching ordered IDs may contribute to a module."""
    samples = defaultdict(list)
    for capture in training:
        for path, elapsed in capture.exclusive().items():
            samples[path, capture.modules[path].ids].append(elapsed)
    return samples


def setup_offset(path, groups):
    # measured_batches will subtract this scheduling offset for all
    # but one consumer. The actual paid charge was already removed.
    return sum(SHARED_SETUP_SECONDS[key] for key, paths in groups.items() if path in paths)


def calibrate(reference, training, groups):
    samples = training_samples(training)
    hints = {}
    for path, expected in sorted(reference.modules.items()):
        values = samples.get((path, expected.ids))
        if values:
            standalone = median(values) + setup_offset(path, groups)
            hints[path] = (expected.cases, max(0.001, round(standalone, 3)), expected.ids)
    return hints


def matching_hints(modules, hints):
    return {path: (count, value) for path, (count, value, ids) in hints.items()
            if path in modules and modules[path].ids == ids}


def replay(capture, partitions, hints, groups):
    """Scenario only. Preserve every module, account for one setup per used shard."""
    cases = capture.case_counts()
    matching = matching_hints(capture.modules, hints)
    plan = assign_modules(cases, partitions, measured=matching, consumers=groups)
    if sum(map(len, plan)) != len(cases) or set().union(*plan) != cases.keys():
        raise ValueError("Incomplete or overlapping schedule")
    costs = capture.exclusive()
    setup = capture.paid_setups()
    loads = [batch_cost(batch, costs, setup, groups) for batch in plan]
    return describe(loads) | {"matched": len(matching), "cases": sum(cases.values())}


def batch_cost(batch, costs, setup, groups):
    work = sum(costs[path] for path in sorted(batch))
    shared = sum(setup[key] for key, paths in groups.items() if paths & batch)
    return work + shared


def describe(loads):
    return {"phases_s": round(sum(loads), 3), "maximum_s": round(max(loads), 3),
            "stddev_s": round(pstdev(loads), 3), "loads_s": [round(x, 3) for x in loads]}


def observed_load(capture):
    actual = Counter()
    for module in capture.modules.values():
        actual[module.shard] += module.phase_seconds
    return describe([actual[p] for p in sorted(actual)])


def write_hints(path, sources, hints):
    entries = [f"    {json.dumps(name)}: {json.dumps(value)}" for name, value in sorted(hints.items())]
    header = {"schema_version": 2, "sources": sources,
              "fields": ["cases", "seconds_including_one_setup_offset", "ordered_ids_sha256"]}
    text = json.dumps(header, indent=2).removesuffix("\n}") + ',\n  "measurements": {\n'
    path.write_text(text + ",\n".join(entries) + "\n  }\n}\n", encoding="utf-8")


def write_samples(path, captures):
    """Retain the complete cost inputs after the Actions artifacts expire."""
    samples = defaultdict(dict)
    for run, capture in captures.items():
        for name, row in capture.modules.items():
            samples[name, row.cases, row.ids][run] = [row.shard, row.phase_seconds]
    with path.open("w", encoding="utf-8") as stream:
        for (name, count, ids), data in sorted(samples.items()):
            row = {"module": name, "cases": count, "ids_sha256": ids, "samples": data}
            print(json.dumps(row, separators=(",", ":")), file=stream)


def retained_bytes(directory: Path, study, name: str) -> bytes:
    data = (directory / name).read_bytes()
    if sha256(data).hexdigest() != study.get("retained_sha256", {}).get(name):
        raise ValueError(f"Unreviewed retained evidence in {name}")
    return data


def replay_samples(directory, study):
    """Reconstruct historical costs after the hosted job artifacts expire.

    Local samples can reproduce a forecast, never a successful CI result.
    """
    report = json.loads(retained_bytes(directory, study, "replay.json"))
    rows = retained_bytes(directory, study, "module-samples.jsonl").splitlines()
    runs = {pin["run"]: Capture({}, report[str(pin["run"])]["setups"]) for pin in study["captures"]}
    for record in map(json.loads, rows):
        add_samples(runs, record)
    if any(observed_load(data) != report[str(run)]["observed"] for run, data in runs.items()):
        raise ValueError("Cost samples do not reproduce the original loads")
    return runs


def add_samples(runs, record):
    path = record["module"]
    for key, (shard, duration) in record["samples"].items():
        modules = runs[int(key)].modules
        if path in modules:
            raise ValueError(f"Duplicate module sample in run {key}: {path}")
        modules[path] = Module(record["cases"], record["ids_sha256"], shard, duration)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path, help="reviewed run pins and session fixture consumers")
    parser.add_argument("root", type=Path, help="parent of <run>/unpacked/pytest-*-attempt-* directories")
    parser.add_argument("out", type=Path, help="new directory for offline proposals")
    parser.add_argument("--samples", action="store_true", help="read retained costs instead of raw artifacts")
    return parser.parse_args()


def valid_source_id(value):
    # JSON booleans and integer-looking floats can compare equal to integers.
    return type(value) is int and value > 0


def source_ids(runs):
    if not isinstance(runs, list) or not runs:
        raise ValueError("Expected a non-empty run list")
    if not all(map(valid_source_id, runs)):
        raise ValueError("Expected positive integer run IDs")
    if len(set(runs)) != len(runs):
        raise ValueError("Duplicate source run")
    return set(runs)


def validate_sources(study):
    """Check training membership before opening any raw archive or sample."""
    available = source_ids([p["run"] for p in study["captures"]])
    training = source_ids(study["training"])
    reference = source_ids([study["reference"]])
    if not (training | reference) <= available:
        raise ValueError("Every training and reference run must have a capture")


def load_captures(args, study, groups):
    validate_sources(study)
    if args.samples:
        return replay_samples(args.root, study)
    return {p["run"]: read_capture(args.root / str(p["run"]) / "unpacked", p, groups)
            for p in study["captures"]}


def scenario_table(capture, hints, groups):
    by_width = {n: replay(capture, n, hints, groups) for n in range(9, 16)}
    return {"observed": observed_load(capture), "setups": capture.setups, "scenarios": by_width}


def training_sources(study):
    fields = ("run", "head", "checkout", "attempt", "results_sha256")
    return [{key: pin[key] for key in fields}
            for pin in study["captures"] if pin["run"] in study["training"]]


def main():
    args = parse_args()
    study = read_json(args.study)
    groups = {name: set(paths) for name, paths in study["consumers"].items()}
    captures = load_captures(args, study, groups)
    training = study["training"]
    hints = calibrate(captures[study["reference"]], [captures[key] for key in training], groups)
    scenarios = {key: scenario_table(c, hints, groups) for key, c in captures.items()}
    args.out.mkdir(parents=True)
    write_samples(args.out / "module-samples.jsonl", captures)
    (args.out / "replay.json").write_text(json.dumps(scenarios, indent=2) + "\n", encoding="utf-8")
    sources = training_sources(study)
    write_hints(args.out / "fast_ci_observed_module_seconds.json", sources, hints)


if __name__ == "__main__":
    main()
