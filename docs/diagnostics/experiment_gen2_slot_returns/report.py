"""Audit archived samples against #2096 and #2092. No engine or local database needed."""

import gzip
import json
from hashlib import sha256
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parents[2] / "scripts"
PIN = "0204a1223a40f356238dca708c7b4cf1b5cf2dba"
LATE = "91d56ec6813b292da949c08152e0cc44b50d5ad981765309d66dff659d7cecb3"
ARMS = {"D": "batch", "E": "ready"}
FLAGS = {
    "G2_L5": "1",
    "G2_INCR": "1",
    "G2_SHARE": "1",
    "G2_K27": "1",
    "G2_PARALLEL": "4",
    "G2_PARALLEL_INPUT": "compact",
    "G2_PARALLEL_TRANSFER": "json",
    "G2_SLOT_RANKING": "1",
}
PROFILES = {
    "profile1": "3b2f73639836c2e82fdaf006977a56fb9addd7dc",
    "batch": "17c08f03d22a33b1143c2657cc92b4accc01f75a",
    "ready": "17c08f03d22a33b1143c2657cc92b4accc01f75a",
    "life-batch": "745338a49a4069d4227379ec2135da69f88f99ad",
    "life-ready": "745338a49a4069d4227379ec2135da69f88f99ad",
}


def rows(label):
    return [
        json.loads(line) for line in (HERE / f"{label}.jsonl").read_text().splitlines()
    ]


def matrix(plan):
    with gzip.open(
        HERE.parent / "experiment_gen2_slot_matrix" / f"{plan}.jsonl.gz"
    ) as f:
        return [json.loads(line) for line in f]


def previous(plan, sample):
    prior = matrix("late" if plan == "late" else "weeks")
    proof = prior[2]["proof"]
    indices = [i for i, v in enumerate(proof) if v[0] == "slot"]
    if plan == "semi":
        assert rows("prep-semi")[0]["sha"] == prior[0]["sha"]
        assert sample[0]["state"] == proof[indices.pop(0) + 2][1:]
    else:
        assert sample[0]["state"] == prior[1]["state"]
        old = rows("../experiment_gen2_slot_ranking/proof-A")
        assert sample[-1]["state"] == [
            old[5][k] for k in ("head", "root", "cp", "tour")
        ]
    for pos, index in enumerate(indices):
        wire, matches, saved = sample[1:4] if not pos else sample[-3:]
        _, _, snapshot, projected, chunks, results = proof[index]
        assert [snapshot, projected] == [matches["snapshot"], wire["input"][1]]
        assert chunks == [wire["ids"][i::4] for i in range(4)]
        assert sorted(results) == [[mid, h] for mid, _, h in matches["results"]]
        assert saved["state"] == proof[index + 2][1:]


def verify_pool(pool, n):
    assert (
        pool["slots"] == 1
        and pool["matches"] == n
        and pool["worker_input"] == "compact"
    )
    assert (
        pool["parent_fallback"] == pool["restarts"] == 0 and pool["worker_hwm_mb"] > 0
    )
    return {k: v for k, v in pool.items() if k not in ("seconds", "worker_hwm_mb")}


def profile(label, proof):
    init, data = rows(label)
    assert init["pin"] == PROFILES[label] and init["sha"] == LATE
    assert init["flags"] == (
        FLAGS
        if label == "profile1"
        else dict(FLAGS, G2_PARALLEL_DECODE=label.split("-")[-1])
    )
    assert (
        data["before"] == proof[0]["state"]
        and [data["cp"], data["tour"]] == proof[3]["state"][2:]
    )
    assert data["results"] == [[mid, h] for mid, _, h in proof[2]["results"]]
    assert verify_pool(data["pool"], 64) == verify_pool(proof[3]["pool"], 64)
    t = data["trace"]
    batches = t["batches"]
    assert len({b["worker"]["pid"] for b in batches}) == len(batches) == 4
    assert sum(b["size"] for b in batches) == proof[1]["output_bytes"]
    assert all(len(b["ids"]) == b["worker"]["calls"] == 16 for b in batches)
    decodes = (
        [(d["start"], d["stop"]) for d in t["decodes"]]
        if "decodes" in t
        else [(t["decode_start"], t["decode_end"])]
    )
    assert len(decodes) == (4 if label.endswith("ready") else 1)
    if "decodes" in t:
        assert sorted(d["ids"] for d in t["decodes"]) == sorted(
            b["ids"] for b in batches
        )
    assert t["decoded"] == 64
    late = max(batches, key=lambda b: b["received"][0])
    worker = late["worker"]
    print(
        label,
        "pool",
        round(data["pool"]["seconds"], 4),
        "workers MiB",
        data["pool"]["worker_hwm_mb"],
    )
    for k, metric in enumerate(("wall", "cpu")):

        def diff(end, start, key=k):
            return (end[key] - start[key]) / 1e9

        def span(end, start):
            return diff(t[end], t[start])

        decode = sum(diff(stop, start) for start, stop in decodes)
        wait = span("collected", "dispatch") - (decode if "decodes" in t else 0)
        overhead = span("accept", "enter") - wait - decode
        accept = span("end", "accept")
        outside = diff(data["stop"], data["start"]) - span("end", "enter")
        print(
            metric,
            "parent wait, decode, other pool, accept, other slot, total",
            *[
                round(v, 5)
                for v in (
                    wait,
                    decode,
                    overhead,
                    accept,
                    outside,
                    diff(data["stop"], data["start"]),
                )
            ],
        )
        keys = ("engine", "serialize", "other_match")
        print(
            metric,
            "workers engine, serialize, other match, total (sum)",
            *[
                round(sum(b["worker"][metric][key] for b in batches) / 1e9, 5)
                for key in keys
            ],
            round(
                sum(diff(b["worker"]["finish"], b["worker"]["start"]) for b in batches),
                5,
            ),
        )
        if k == 0:
            print(
                "last reply path: dispatch to start, input, engine, serialize, other, loop, return",
                *[
                    round(v, 5)
                    for v in (
                        diff(worker["start"], t["dispatch"]),
                        diff(worker["ready"], worker["start"]),
                        *(worker[metric][key] / 1e9 for key in keys),
                        diff(worker["finish"], worker["ready"])
                        - sum(worker[metric].values()) / 1e9,
                        diff(late["received"], worker["finish"]),
                    )
                ],
            )
            print(
                "arrival spread",
                round(diff(late["received"], min(b["received"] for b in batches)), 5),
            )
    print(
        "parent RSS MiB enter, first decode, last decode, accept end, step HWM",
        *[
            round(s[2] / 1024, 2)
            for s in (t["enter"], decodes[0][0], decodes[-1][1], t["end"])
        ],
        round(data["stop"][3] / 1024, 2),
    )
    if label.startswith("life"):
        assert (
            init["script"]
            == sha256(
                (SCRIPTS / "experiment_gen2_slot_return_profile.py").read_bytes()
            ).hexdigest()
        )
        # D's dict still holds the same strings after the Future lists die.
        releases = [t.get("texts_freed", b["list_freed"])[0] for b in batches]
        live = [
            [
                b
                for b, end in zip(batches, releases, strict=True)
                if b["received"][0] <= stamp < end
            ]
            for stamp in [b["received"][0] for b in batches]
        ]
        print(
            "peak raw matches, bytes",
            max(len(x) for x in live) * 16,
            max(sum(b["size"] for b in x) for x in live),
        )
    return t


def metrics(trial):
    opened, first, restarted, _, _, second = trial["records"]
    part = first["through_close"]
    return {
        "pool": first["pool"]["seconds"],
        "slot": first["slot"]["wall"],
        "save": first["save"]["wall"],
        "open": opened["timing"]["wall"],
        "restart": restarted["timing"]["wall"],
        "total": trial["through_restart"],
        "following": second["slot"]["wall"],
        "through_next": trial["through_next"],
        "slot_cpu": first["slot"]["cpu"],
        "cpu": part["cpu"] + restarted["timing"]["cpu"],
        "slot_mib": first["slot"]["hwm_kib"] / 1024,
        "parent_mib": part["hwm_kib"] / 1024,
        "restart_mib": restarted["timing"]["hwm_kib"] / 1024,
        "workers_mib": first["pool"]["worker_hwm_mb"],
    }


def check(plan, n, following):
    init, *log = rows(plan)
    assert (
        init["pin"] == PIN
        and init["script"]
        == sha256(
            (SCRIPTS / "experiment_gen2_slot_returns.py").read_bytes()
        ).hexdigest()
    )
    if plan == "late":
        assert init["sha"] == LATE
    else:
        prep, out = rows("prep-" + plan)
        assert (
            prep["pin"] == PIN
            and out["sha"] == init["sha"]
            and out["after"] == log[1]["records"][0]["state"]
        )
    labels = ["proof-1D", "proof-2E"]
    if plan != "partial2":
        labels += [f"clean-{i}{arm}" for i, arm in enumerate("DEED", 1)]
    assert len(log) == 2 * len(labels)
    proof = log[1]["records"]
    assert [r["op"] for r in proof] == [
        "open",
        "wire",
        "matches",
        "save",
        "open",
        "matches",
        "wire",
        "matches",
        "save",
    ]
    assert (
        proof[5]["reopened"] and not proof[2]["reopened"] and not proof[7]["reopened"]
    )
    assert proof[2]["snapshot"] == proof[5]["snapshot"]
    assert [s[0] for s in proof[2]["results"]] == [s[0] for s in proof[5]["results"]]
    for wire, matches, saved in [proof[1:4], proof[-3:]]:
        ids = wire["ids"]
        assert (
            set(ids) <= {s[0] for s in matches["results"]}
            and len(set(ids)) == saved["pool"]["matches"]
        )
        assert wire["output_bytes"] == sum(
            size for mid, size, _ in matches["results"] if mid in ids
        )
        assert (
            wire["input"][0] * min(4, len(ids)) == saved["pool"]["input_transfer_bytes"]
        )
        assert (
            wire["output_bytes"] + saved["pool"]["input_transfer_bytes"]
            == saved["pool"]["transfer_bytes"]
        )
    for row in (proof[2], proof[5], proof[7]):
        mids = [s[0] for s in row["results"]]
        assert mids == sorted(set(mids))
    if plan != "partial2":
        previous(plan, proof)
    else:
        assert len(proof[2]["results"]) == n + 1
    samples = {}
    for label, start, run in zip(labels, log[::2], log[1::2], strict=True):
        assert label == start["label"] == run["label"] and run["op"] == "verified"
        assert run["flags"] == dict(
            FLAGS, PYTHONHASHSEED="0", G2_PARALLEL_DECODE=ARMS[label[-1]]
        )
        clean = label.startswith("clean")
        records = run["records"]
        expected = [proof[i] for i in (0, 3, 4, 5, 7, 8)] if clean else proof
        for r, ref in zip(records, expected, strict=True):
            if r["op"] in {"open", "save"}:
                assert r["op"] == ref["op"] and r["state"] == ref["state"]
                if r["op"] == "save":
                    count = following if r is records[-1] else n
                    assert verify_pool(r["pool"], count) == verify_pool(
                        ref["pool"], count
                    )
            else:
                assert r == ref
        if clean:
            samples[label[-2:]] = metrics(run)
    assert proof[3]["state"] == proof[4]["state"]
    if samples:
        print(plan, *samples["1D"])
        means = {
            arm: {
                k: mean(v[k] for label, v in samples.items() if label.endswith(arm))
                for k in samples["1D"]
            }
            for arm in "DE"
        }
        for label, sample in (samples | means).items():
            print(label, *(round(v, 4) for v in sample.values()))
        for d, e in (("1D", "2E"), ("4D", "3E"), ("D", "E")):
            all_rows = samples | means
            print(
                f"{e}/{d} %",
                *(
                    round(100 * (all_rows[e][k] / v - 1), 2)
                    for k, v in all_rows[d].items()
                ),
            )
    return proof


def warm(proof):
    init, *runs = rows("warm")
    assert init["engine"] == PIN and init["sha"] == LATE
    assert init["script"] == sha256((HERE / "warm.py").read_bytes()).hexdigest()
    assert len(runs) == 16
    expected = sha256(json.dumps(proof[2]["results"]).encode()).hexdigest()
    measures = {"D": [], "E": []}
    for i, arm in enumerate("DEED"):
        samples = []
        for j, run in enumerate(runs[4 * i : 4 * i + 4]):
            assert (
                run["arm"] == arm and run["index"] == j and run["results"] == expected
            )
            assert run["op"] == ("sample" if j else "warmup")
            stats = run["stats"]
            assert (
                stats["matches"] == 64 * (j + 1)
                and not stats["restarts"]
                and not stats["parent_fallback"]
            )
            for key in ("input_transfer_bytes", "transfer_bytes"):
                assert stats[key] == (j + 1) * proof[3]["pool"][key]
            if j:
                samples.append(run["timing"]["wall"])
        measures[arm].extend(samples)
        print(
            "warm",
            i + 1,
            arm,
            *[round(t, 4) for t in samples],
            "mean",
            round(mean(samples), 4),
        )
    print("warm D, E means", *(round(mean(values), 4) for values in measures.values()))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    check("partial2", 3, 2)
    late_proof = check("late", 64, 32)
    check("semi", 32, 16)
    warm(late_proof)
    for name in PROFILES:
        profile(name, late_proof)
