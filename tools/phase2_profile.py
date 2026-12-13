"""One-off recalibration using verified GitHub pytest events, without rerunning the suite."""

from collections import Counter, defaultdict
from pathlib import Path
import json
from statistics import mean

import pytest

from tools.verify_critical_matrix import verify
from tools.run_pr_critical_shard import assign_modules


def sample(run, head):
    root = Path("evidence") / run
    verified = verify(root, run, head, list(range(9)))
    counts = Counter(node.split("::")[0] for node in verified)
    seconds, setups = Counter(), Counter()
    for path in sorted(root.glob("pytest-shard-*-attempt-1")):
        owner = None
        for line in (path / "events.jsonl").read_text().splitlines():
            row = json.loads(line)
            if row["kind"] == "phase":
                seconds[row["node_id"].split("::")[0]] += row["seconds"]
            elif row["kind"] == "fixture_setup" and row["seconds"] > 5:
                key = row["fixture"]
                if "test_storage_fault_resilience_http.py:" in key or "conftest.py:" in key:
                    print("SETUP", run, path.name, key, round(row["seconds"], 3))
                setups[key] += row["seconds"]
    print("SAMPLE", run, len(verified), len(counts), round(sum(seconds.values()), 3))
    return counts, seconds


class Probe:
    def pytest_collection_finish(self, session):
        self.counts = Counter()
        self.groups = defaultdict(set)
        for item in session.items:
            module = item.nodeid.split("::")[0]
            self.counts[module] += 1
            for key in ["prepared_slots", "prepared_slots_v2", "storage_fault_seed"]:
                if key in getattr(item, "fixturenames", ()):
                    self.groups[key].add(module)


if __name__ == "__main__":
    samples = [sample("49136437274", "3914f0d3c239bd16797fcfc39da8bdd9bde4e414"), sample("49137787578", "b7b197b6d7003c5e768ef814ab436bdd4fac9474")]
    probe = Probe()
    result = pytest.main(["-o", "addopts=", "--collect-only", "-qq", "-m", "pr_critical"], plugins=[probe])
    if result:
        raise SystemExit(result)
    print("GROUPS", json.dumps({key: sorted(g) for key, g in probe.groups.items()}))
    print("CURRENT", len(probe.counts), sum(probe.counts.values()))
    durations = {}
    for module, count in sorted(probe.counts.items()):
        observed = [times[module] for counts, times in samples if counts[module] == count]
        if observed:
            durations[module] = [count, round(mean(observed), 3)]
        else:
            print("FALLBACK", module, count)
    for part in range(0, len(durations), 40):
        print("WEIGHTS", json.dumps(dict(list(durations.items())[part:part + 40])))
