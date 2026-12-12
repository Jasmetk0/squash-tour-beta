"""EXPERIMENT — DO NOT MERGE. Verify the archived matrix without the engine or SQLite fixtures."""

import gzip
import json
from hashlib import sha256
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
PILOT = "dbde3c484c57979239aa2263631f9a2ca0f22977"
ENGINE = "8ffc74717d9ef7533d3d45313e1db08b192e55f7"
SCRIPT = sha256((HERE.parents[2] / "scripts/experiment_gen2_slot_matrix.py").read_bytes()).hexdigest()
SCENARIOS = {
    "short": ("eb52a61c3c026fb89b51ca0fdf4bd3bc8c9efaffa0c29d09bffd545cd7862065", 2, [4, 2], 24, 16),
    "weeks": ("c4939b8538841f65e53650adfea32e67e45b9c390c8f01ea737be709589c7c73", 3, [64, 32, 16], 252, 156),
    "late": ("91d56ec6813b292da949c08152e0cc44b50d5ad981765309d66dff659d7cecb3", 1, [64], 1, 1),
}


def state(row):
    return [row[k] for k in ("head", "root", "cp", "tour")]


def cross_check(plan, states, wire):
    if plan == "late":
        path = HERE.parent / "experiment_gen2_slot_ranking/proof-A.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        assert rows[0]["fixture"] == SCENARIOS[plan][0]
        assert states == [state(rows[1]), state(rows[3])]
        assert wire[0][:2] == rows[3]["fields"]["worker_input"]
    if plan == "weeks":
        with gzip.open(HERE.parent / "experiment_gen2_k27/bench1040.jsonl.gz") as f:
            rows = [json.loads(line) for line in f]
        assert rows[0]["sha256"] == SCENARIOS[plan][0]
        baseline = [state(r) for r in rows if r.get("trial") == "2B" and r["op"] in ("open", "week")]
        assert states == baseline[:4]


def trial(plan, arm, rows, pin):
    fixture, count, sizes, commands, saves = SCENARIOS[plan]
    mode = "compact" if arm in "CD" else "full"
    assert [r["op"] for r in rows] == ["input", "open", *(["part", "restart"] * count), "complete"]
    initial, opened, *_, end = rows
    assert (initial["engine"], initial["script"], initial["sha"]) == (pin, SCRIPT, fixture)
    assert (initial["plan"], initial["arm"]) == (plan, arm)
    assert initial["flags"] == {
        "G2_INCR": "1", "G2_SHARE": "1", "G2_L5": "1", "G2_K27": "1",
        "G2_PARALLEL": "4", "G2_PARALLEL_TRANSFER": "json", "G2_PARALLEL_INPUT": mode,
        "G2_SLOT_RANKING": str(int(arm in "BD")),
    }
    parts, restarts = rows[2:-1:2], rows[3:-1:2]
    states, wires, total_input = [opened["state"]], [], 0
    for i, (part, restart) in enumerate(zip(parts, restarts, strict=True)):
        proof = part["proof"]
        steps = [p for p in proof if p[0] == "step"]
        slots = [p for p in proof if p[0] == "slot"]
        saved = [p for p in proof if p[0] == "save"]
        assert part["index"] == i and len(steps) == part["commands"] and len(saved) == part["saves"]
        assert proof[-1] == ["end", *restart["state"]] and saved[-1][1:] == restart["state"]
        assert steps[-1][-2:] == restart["state"][-2:]
        assert steps[-1][1] == ("next-slot" if plan == "late" else "transition")
        assert [len(p[-1]) for p in slots] == sizes
        for slot, wire in zip(slots, part["wire"], strict=True):
            _, _, snapshot, projected, chunks, results = slot
            ids = [r[0] for r in results]
            assert len(ids) == len(set(ids)) and len(snapshot) == len(projected) == 64
            assert chunks == [ids[j::4] for j in range(min(4, len(ids)))]
            assert all(len(value) == 64 for _, value in results)
            assert len(chunks) == wire[2] and (mode != "compact" or wire[1] == projected)
            total_input += wire[0] * wire[2]
            wires.append(wire)
        states.append(restart["state"])
        pool = part["pool"]
        assert pool["input_transfer_bytes"] == total_input and pool["worker_input"] == mode
        assert pool["matches"] == (i + 1) * sum(sizes) and pool["slots"] == (i + 1) * len(sizes)
        assert not pool["restarts"] and not pool["parent_fallback"]
    assert end["pool"] == pool
    for key, expected in (("commands", commands), ("saves", saves), ("wall", end["wall"]), ("cpu", end["cpu"])):
        assert sum(p[key] for p in parts) == expected
    metrics = {k: end[k] for k in ("wall", "inclusive_wall", "cpu", "inclusive_cpu")}
    metrics.update({k: sum(p[k] for p in parts) for k in ("slots", "save", "transition", "observation")})
    metrics.update(open=opened["wall"], restart=sum(r["wall"] for r in restarts),
                   parent=end["hwm_kib"] / 1024, workers=pool["worker_hwm_mb"],
                   sent=total_input, total=pool["transfer_bytes"], received=pool["transfer_bytes"] - total_input)
    return states, [p["proof"] for p in parts], wires, metrics


def check_cold(reference):
    with gzip.open(HERE / "resume.jsonl.gz") as f:
        rows = [json.loads(line) for line in f]
    assert len(rows) == 15
    for i in range(3):
        case = rows[i * 5:(i + 1) * 5]
        assert [r["op"] for r in case] == ["input", "open", "part", "restart", "complete"]
        init, start, part, reopened, end = case
        for key in ("engine", "script", "arm", "flags"):
            assert init[key] == reference[0][key]
        assert start["state"] == reference[1 + i * 2]["state"]
        for key in ("proof", "wire", "saves", "commands"):
            assert part[key] == reference[2 + i * 2][key]
        assert reopened["state"] == reference[3 + i * 2]["state"]
        assert end["pool"]["matches"] == 112 and not end["pool"]["restarts"] and not end["pool"]["parent_fallback"]


def check(plan, pin, prefix):
    order = "ABCD" if plan == "short" else "ABCDDCBA"
    with gzip.open(HERE / f"{prefix}{plan}.jsonl.gz") as f:
        rows = [json.loads(line) for line in f]
    size = 3 + SCENARIOS[plan][1] * 2
    assert len(rows) == size * len(order)
    reference, wires, samples = None, {}, {a: [] for a in "ABCD"}
    for i, arm in enumerate(order):
        states, proof, wire, metrics = trial(plan, arm, rows[i * size:(i + 1) * size], pin)
        if pin == ENGINE and i == 3 and plan == "weeks":
            check_cold(rows[i * size:(i + 1) * size])
        mode = "compact" if arm in "CD" else "full"
        assert wires.setdefault(mode, wire) == wire
        if reference is None:
            reference = states, proof, metrics["received"]
            cross_check(plan, states, wire)
            print(prefix + plan, *metrics)
        assert reference == (states, proof, metrics["received"]), (plan, i, arm)
        samples[arm].append(metrics)
        print(f"{i + 1}{arm}", *(round(v, 3) for v in metrics.values()))
    means = {arm: {k: mean(s[k] for s in sample) for k in sample[0]} for arm, sample in samples.items()}
    for arm, values in means.items():
        print(arm, *(round(v, 3) for v in values.values()))
    for arm in "ABC":
        print(f"D/{arm} %", *(round(100 * (means["D"][k] / v - 1), 2) if v else "-" for k, v in means[arm].items()))

    return reference, wires


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    for scenario in SCENARIOS:
        assert check(scenario, PILOT, "pilot-") == check(scenario, ENGINE, "")
