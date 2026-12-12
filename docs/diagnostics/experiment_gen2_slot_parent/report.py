"""Audit all archived measurements and print paired D/F differences. Only stdlib required."""
import gzip
import json
from hashlib import sha256
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parents[2] / "scripts"
PROFILE = "7fd9a993d3d6bc0a7f3262796717bf8f1a0bf83f"
HANDOFF = "9f8efdf0d2c2ce54b1c908be9695b28571ca4936"
SERIES = "a580448050aa804d989feae7c6bd5cecfb0fff1c"
FLAGS = {
    "G2_L5": "1", "G2_INCR": "1", "G2_SHARE": "1", "G2_K27": "1", "G2_PARALLEL": "4",
    "G2_PARALLEL_INPUT": "compact", "G2_PARALLEL_TRANSFER": "json", "G2_SLOT_RANKING": "1", "PYTHONHASHSEED": "0",
}
INPUTS = {
    "late": "91d56ec6813b292da949c08152e0cc44b50d5ad981765309d66dff659d7cecb3",
    "semi": "2b83873f56aea12e4f13d0b35a57dc8459519b32cc1ce9b94488360dceb5a41f",
    "partial": "08ec1d0fc16b014e417a15ebc76d2e04ad63893d85ffb6cfb5f1a66dca85b15a"
}
# reference(proof-1D["records"]) in #2106 (partial2, late, semi).
PREVIOUS = {
    "late": "44defa715870555c65766ab5ac0f67b6f4ec4a1b737575da7f795b06214511a4",
    "semi": "f7949093c2fa0edb646453f81858d4fd9f715023a856813fc5c1911086cb4693",
    "partial": "8fd3252e8cfdef84543704fcafedde8971ca4f43381146e9380bdcfa9a41b752"
}


def rows(stem):
    path = HERE / (stem + ".jsonl")
    data = path.read_bytes() if path.exists() else gzip.decompress(path.with_suffix(".jsonl.gz").read_bytes())
    return [json.loads(line) for line in data.splitlines()]


def comparable(records):
    for row in records:
        if row["op"] in {"wire", "matches"}:
            yield {k: v for k, v in row.items() if k not in {"canonical", "frozen"}}
        else:
            yield row["op"], row["state"]
            if row["op"] == "save":
                yield {k: v for k, v in row["pool"].items() if k not in {"seconds", "worker_hwm_mb"}}


def reference(records):
    body = json.dumps(list(comparable(records)), sort_keys=True, separators=(",", ":"))
    return sha256(body.encode()).hexdigest()


def check_profile(plan, name, proof):
    meta, opened, preview, execute, boundary, save, saved, restart, reopened = rows(f"{plan}-{name}")
    assert meta["pin"] == (HANDOFF if name == "f" else PROFILE)
    assert meta["script"] == sha256((SCRIPTS / "experiment_gen2_parent_profile.py").read_bytes()).hexdigest()
    assert meta["mode"] == ("calls" if name == "calls" else "spans")
    assert meta["plan"] == plan and meta["sha"] == INPUTS[plan]
    assert meta["flags"] == dict(FLAGS, G2_SLOT_TEXT=str(int(name == "f")))
    assert opened["state"] == proof[0]["state"] and saved["state"] == reopened["state"] == proof[3]["state"]
    assert boundary["frozen"] == proof[1]["frozen"] and boundary["canonical"] == proof[2]["canonical"]
    assert boundary["preview"] == proof[3]["preview_fp"]
    assert boundary["same_text_object"] == (name == "f")
    assert [r[:2] for r in boundary["matches"]] == [r[:2] for r in proof[2]["results"]]
    assert sum(m[1] for m in boundary["matches"]) == proof[1]["output_bytes"]
    assert boundary["pool"]["matches"] == len(boundary["matches"])
    assert boundary["pool"]["input_transfer_bytes"] == 4 * proof[1]["input"][0]
    assert boundary["pool"]["transfer_bytes"] == 4 * proof[1]["input"][0] + proof[1]["output_bytes"]
    assert all(m[2] and m[3] for m in boundary["matches"])
    for phase in (preview, execute, save, restart):
        assert bool(phase["calls"]) == (name == "calls")
        spans = phase["spans"]
        for field in ("wall", "cpu"):
            assert abs(sum(s["self_" + field] for s in spans) - spans[0][field]) < 1e-6
    pre, exe = preview["spans"][0], execute["spans"][0]
    pool, = [s for s in execute["spans"] if s["name"] == "pool.accept_slot"]
    event, = [s for s in execute["spans"] if s["name"] == "event_text.GlobalSlot"]
    stage, = [s for s in execute["spans"] if s["name"] == "digest_slot.new"]
    assert event["at"] + event["wall"] <= stage["at"]
    assert sum(s["name"] == "decode.GlobalSlot" for s in execute["spans"]) == 2
    print(plan, name, "outside pool (wall, CPU), event, staging",
          *(round(pre[k] + exe[k] - pool[k], 5) for k in ("wall", "cpu")), round(event["wall"], 5),
          round(stage["wall"], 5))


def observable(records):
    for row in records:
        if row["op"] in {"matches", "wire"}:
            yield row
        else:
            yield row["op"], row["state"]
            if row["op"] == "save":
                yield row["accepted"], row["preview_fp"], row["result_sha"]
                yield {k: v for k, v in row["pool"].items() if k not in {"seconds", "worker_hwm_mb"}}


def metrics(sample):
    opened, step, restart, _, _, _ = sample["records"]
    pool = step["pool"]["seconds"]
    slot = step["slot"]["wall"]
    assert slot > pool and abs(step["preview"]["wall"] + step["execute"]["wall"] - slot) < 1e-6
    return {
        "open": opened["timing"]["wall"], "preview": step["preview"]["wall"], "execute": step["execute"]["wall"],
        "pool": pool, "slot-pool": slot - pool, "slot": slot, "save": step["save"]["wall"],
        "slot+save": slot + step["save"]["wall"], "restart": restart["timing"]["wall"],
        "from_open": restart["opened_at"] - opened["opened_at"], "through_restart": sample["through_restart"],
        "cpu": step["slot"]["cpu"], "rss": step["slot"]["hwm_kib"] / 1024,
        "workers": step["pool"]["worker_hwm_mb"], "restart_rss": restart["timing"]["hwm_kib"] / 1024,
    }


def audit(plan, previous=None):
    meta, *raw = rows(plan)
    assert meta["pin"] == (HANDOFF if plan == "partial" else SERIES)
    assert meta["script"] == sha256((SCRIPTS / "experiment_gen2_slot_parent.py").read_bytes()).hexdigest()
    assert meta["plan"] == plan and meta["sha"] == INPUTS[plan]
    labels = ["proof-1D", "proof-2F"]
    if plan != "partial":
        labels += ["clean-1D", "clean-2F", "clean-3F", "clean-4D"]
    assert len(raw) == 2 * len(labels)
    proof = raw[1]["records"]
    assert reference(proof) == PREVIOUS[plan]
    if previous:
        filename = ("partial2" if plan == "partial" else plan) + ".jsonl"
        before = json.loads((previous / filename).read_text().splitlines()[2])["records"]
        assert list(comparable(before)) == list(comparable(proof))
    assert proof[2]["canonical"] == proof[5]["canonical"]
    for wire, matches, save in ((proof[1], proof[2], proof[3]), (proof[6], proof[7], proof[8])):
        pool = save["pool"]
        ids = [row[0] for row in matches["results"]]
        assert ids == sorted(set(ids)) and wire["ids"] == [mid for mid in ids if mid in wire["ids"]]
        assert pool["matches"] == len(wire["ids"])
        assert pool["input_transfer_bytes"] == min(len(wire["ids"]), 4) * wire["input"][0]
        assert pool["transfer_bytes"] == pool["input_transfer_bytes"] + wire["output_bytes"]
    clean = [proof[i] for i in (0, 3, 4, 5, 7, 8)]
    times = []
    for label, start, sample in zip(labels, raw[::2], raw[1::2], strict=True):
        assert start["op"] == "start" and sample["op"] == "verified" and start["label"] == sample["label"] == label
        assert sample["flags"] == dict(FLAGS, G2_SLOT_TEXT=str(int(label.endswith("F"))))
        records = sample["records"]
        reference_rows = proof if label.startswith("proof") else clean
        assert list(observable(records)) == list(observable(reference_rows)), (plan, label)
        saves = [r for r in records if r["op"] == "save"]
        assert saves[0]["state"] == [r for r in records if r["op"] == "open"][1]["state"]
        for save in saves:
            pool = save["pool"]
            assert pool["restarts"] == pool["parent_fallback"] == 0 and pool["slots"] == 1
            assert save["accepted"][2:] == save["state"][2:]
        if label.startswith("clean"):
            times.append(metrics(sample))
    print(plan, "verified", *labels)
    if times:
        for name in ("spans", "calls", "f"):
            check_profile(plan, name, proof)
        for key in times[0]:
            a, b, c, d = (item[key] for item in times)
            baseline, trial = mean((a, d)), mean((b, c))
            print(f"{key:16} {baseline:9.4f} {trial:9.4f}  {100 * (trial / baseline - 1):+7.2f}%  "
                  f"pairs {100 * (b / a - 1):+7.2f}% {100 * (c / d - 1):+7.2f}%")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", type=Path, help="Optional #2106 diagnostics directory for direct comparisons")
    arguments = parser.parse_args()
    if not __debug__:
        parser.error("Use assertions")
    for plan in ("partial", "late", "semi"):
        audit(plan, arguments.previous)
