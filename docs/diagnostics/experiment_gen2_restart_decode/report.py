"""Audit D/G evidence and recompute matched pairs. Standard library only, no database needed."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
from statistics import mean, median

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parents[2] / "scripts"
PROFILE_D = "9d1e97a32c83d0fa5aa92bef831d3081ce21890f"
PROFILE_G = "f538d3223a09d33b4a10da510cc0eab020505257"
PILOT = "1a28e4cf6e029f4d90c29dd0e36529a238914c8e"
SERIES = "cfb5fbb34f178e91ed1175d3e7539c48539ab425"
FLAGS = {
    "G2_L5": "1", "G2_INCR": "1", "G2_SHARE": "1", "G2_K27": "1", "G2_PARALLEL": "4",
    "G2_PARALLEL_INPUT": "compact", "G2_PARALLEL_TRANSFER": "json", "G2_SLOT_RANKING": "1", "PYTHONHASHSEED": "0",
}
SOURCES = {
    "late": "91d56ec6813b292da949c08152e0cc44b50d5ad981765309d66dff659d7cecb3",
    "semi": "2b83873f56aea12e4f13d0b35a57dc8459519b32cc1ce9b94488360dceb5a41f",
    "partial": "08ec1d0fc16b014e417a15ebc76d2e04ad63893d85ffb6cfb5f1a66dca85b15a"
}
SAVED = {
    "late": "794a713cfd543c8fdff5122d5e2a82f4041d2b8ebcacd5b8e022be2cfd17a57a",
    "semi": "0c187a9457d484f00cb754ddec4e61fe8325de62115d7d0c08e73846900cfa66",
    "partial": "0b9f7df87eb031787a387e46429262b8346ed96399c17e902ef6e1683f33fb7e"
}
# SHA-256 of the common observations in proof-1D in the #2112 archive.
PREVIOUS = {
    "late": "68012ac399e2fddc87dc80144b29071b5248dd346615338ef07e19ca900cd687",
    "semi": "92bfbe41b24d8d9494c3b40fa48d68193fa05e27e125e2b6e36e69bf665a6b30",
    "partial": "d9d98f15c1048ddf625222d91e4d6a79868a498246390b5238c98de72774cfe0"
}


def rows(label, folder=HERE):
    return [json.loads(line) for line in (folder / f"{label}.jsonl").read_text().splitlines()]


def prior_evidence(rows):
    a, first_wire, first, saved, reopened, old, next_wire, following, final = rows

    def phase(start, wire, matches, stop):
        return [start["state"], stop["accepted"], stop["state"], stop["preview_fp"], stop["result_sha"],
                wire["input"], wire["ids"], wire["output_bytes"], matches["snapshot"], matches["canonical"],
                matches["results"]]

    return [phase(a, first_wire, first, saved), old["results"], phase(reopened, next_wire, following, final)]


def proof_evidence(pair):
    def phase(record):
        event = record["evidence"][-1]
        wire = event["wire"]
        return [record["open"]["state"], record["accepted"], record["saved"], record["preview"], record["result"],
                wire["input"], wire["ids"], wire["output_bytes"], event["snapshot"], event["event"], event["matches"]]

    return [phase(pair["first"]), pair["next"]["evidence"][0]["matches"], phase(pair["next"])]


def signature(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def metrics(row):
    first, following = row["first"], row["next"]
    restart = following["open"]
    return {
        "open": first["open"]["timing"]["wall"], "slot": first["slot"]["wall"],
        "save": first["save"]["wall"], "semantic": restart["semantic"],
        "restart": restart["timing"]["wall"], "restart_cpu": restart["timing"]["cpu"],
        "restart_MiB": restart["timing"]["hwm_kib"] / 1024, "through_restart": row["through_restart"],
        "from_open": restart["opened_at"] - first["open"]["opened_at"],
        "next_slot": following["slot"]["wall"], "next_cpu": following["slot"]["cpu"],
        "next_save": following["save"]["wall"], "next_MiB": following["slot"]["hwm_kib"] / 1024,
        "incl_next": row["through_restart"] + following["slot"]["wall"] + following["save"]["wall"],
        "with_hash": row["through_restart"] + following["finished_at"] - restart["opened_at"],
    }


def pairs(values):
    for i in range(0, len(values), 4):
        d1, g1, g2, d2 = values[i:i + 4]
        yield d1, g1
        yield d2, g2


def stats(series):
    for key in series[0]:
        grouped = list(pairs([v[key] for v in series]))
        d, g = zip(*grouped, strict=True)
        changes = [100 * (y / x - 1) for x, y in grouped]
        yield key, mean(d), mean(g), 100 * (mean(g) / mean(d) - 1), median(changes), changes


def check_profile(plan, pair):
    meta, prep = rows(plan + "-prep")
    assert meta["pin"] == PROFILE_D and meta["sha"] == SOURCES[plan] and meta["flags"] == FLAGS
    assert meta["plan"] == plan and meta["mode"] == "prepare" and prep["op"] == "prepared"
    assert meta["script"] == "9ac75d9f903dc9440d1c2a03adb67855ddee984a5bf39c1f9dc70d190d0c380d"
    assert prep["before"] == pair["first"]["open"]["state"] and prep["state"] == pair["first"]["saved"]
    assert prep["sha"] == SAVED[plan]
    prior = None
    strict_counts = None
    for suffix in ("spans", "calls", "g-spans", "g-calls"):
        tagged = suffix.startswith("g-")
        header, data = rows(plan + "-" + suffix)
        assert header["mode"] == suffix.split("-")[-1] and data["op"] == "profile"
        assert header["plan"] == plan and header["pin"] == (PROFILE_G if tagged else PROFILE_D)
        assert header["flags"] == (dict(FLAGS, G2_CP_TAGGED="1") if tagged else FLAGS)
        expected = (sha256((SCRIPTS / "experiment_gen2_restart_profile.py").read_bytes()).hexdigest()
                    if tagged else meta["script"])
        assert header["script"] == expected and header["sha"] == prep["sha"] and data["state"] == prep["state"]
        if prior is not None:
            assert data["events"] == prior["events"] and data["io"] == prior["io"]
        prior = data
        latest = data["events"][-1]
        assert [latest["bytes"], latest["key"]] == pair["first"]["evidence"][0]["event"]
        assert latest["result_bytes"] == pair["first"]["evidence"][0]["wire"]["output_bytes"]
        counts = len(data["events"])
        if suffix.endswith("calls"):
            calls = data["calls"]

            def count(fragment, table=calls):
                return sum(v[0] for k, v in table.items() if fragment in k)

            assert count("__init__.py:299:loads") == (0 if tagged else counts)
            slots = [e for e in data["events"] if e["type"] == "GlobalSlot"]
            assert count("rallies.py:441:validate_event") == sum(e["rallies"] for e in slots)
            n = sum(e["ranking_models"] for e in slots)
            assert len({sha for e in slots for sha in e["rankings"]}) == 1
            assert count("calendar_tour.py:203:validate_sources") == n
            assert count("calendar_global_slots.py:639:canonical_evidence") == len(slots)
            assert count("calendar_official.py:110:validate_snapshot") == n
            assert count("calendar_official.py:151:<lambda>") == n * 3
            assert count("ranking_snapshot_authority.py:67:_fingerprint") == n * 4
            matches = sum(e["matches"] for e in slots)
            assert count("rallies.py:905:validate_chain") == count("stamina.py:721:validate_chain") == matches
            checks = ("rallies.py:198:validate_transition", "timeline.py:49:validate_event_hash",
                      "stamina.py:340:validate_transition", "'validate_json'", "'validate_python'")
            observed = tuple(count(k) for k in checks)
            assert all(observed) and observed[1] == observed[2]
            if tagged:
                assert strict_counts == observed
            strict_counts = observed
        else:
            assert not data["calls"]
            spans = data["spans"]
            assert sum(s["name"] == "check.identity" for s in spans) == 1
            assert sum(s["name"] == "loads" for s in spans) == (0 if tagged else counts)
            assert sum(s["name"] == ("tagged_strict" if tagged else "strict") for s in spans) == counts
            total, = [s for s in spans if s["name"] == "decode_cp"]
            print(plan, suffix, "decode_cp", round(total["wall"], 5), "open", round(data["opened"]["wall"], 5))


def profile_metrics(data):
    def total(*names):
        return sum(span["wall"] for span in data["spans"] if span["name"] in names)

    dispatch = total("loads", "select", "release")
    validation = total("strict", "tagged_strict", "adapter")
    cp = total("decode_cp")
    k24 = total("cp_fingerprint")
    wall = data["opened"]["wall"]
    return {
        "loads": total("loads"), "dispatch": dispatch, "validation": validation,
        "other_cp": cp - dispatch - validation, "decode_cp": cp, "k24": k24,
        "tour_decode": total("decode_tour"), "tour_validate": total("validate_tour"),
        "outside_cp_k24": wall - cp - k24, "profiled_open": wall,
    }


def repeated_profiles(plan, *, gc=False):
    series = rows(plan + ("-gc" if gc else "-paired"))
    baseline = rows(plan + "-spans")[1]
    blocks, stride = (1, 4) if gc else (2, 3)
    expected = [f"{i}-{j}{arm}" for i in range(1, blocks + 1) for j, arm in enumerate("DGGD", 1)]
    assert len(series) == stride * len(expected)
    for index, label in enumerate(expected):
        offset = index * stride
        start, meta, data = series[offset:offset + 3]
        assert start["op"] == "start" and start["label"] == label
        assert meta["op"] == "input" and meta["plan"] == plan and meta["pin"] == SERIES
        assert meta["mode"] == "spans" and meta["sha"] == SAVED[plan]
        assert meta["script"] == sha256((SCRIPTS / "experiment_gen2_restart_profile.py").read_bytes()).hexdigest()
        tagged = label.endswith("G")
        assert meta["flags"] == dict(FLAGS, G2_CP_TAGGED=str(int(tagged)))
        assert data["op"] == "profile" and not data["calls"]
        assert all(data[k] == baseline[k] for k in ("state", "events", "io"))
        names = [s["name"] for s in data["spans"]]
        n = len(data["events"])
        assert names.count("loads") == names.count("strict") == (0 if tagged else n)
        assert names.count("tagged_strict") == (n if tagged else 0)
        assert names.count("decode_cp") == names.count("cp_fingerprint") == names.count("check.identity") == 1
        yield label, data, series[offset + 3] if gc else None


def gc_overlaps(data, report):
    assert report["op"] == "gc2" and report["threshold"] == [700, 10, 10]
    assert report["observer_sha"] == sha256((HERE / "observe_gc.py").read_bytes()).hexdigest()
    intervals = report["intervals"]
    assert all(t["end"] >= t["start"] for t in intervals)
    for span in data["spans"]:
        start = span["at"]
        end = start + span["wall"]
        overlap = sum(max(0, min(t["end"], end) - max(t["start"], start)) for t in intervals)
        assert 0 <= overlap <= span["wall"] + 1e-8
        yield span["name"], span["wall"], overlap


def phase_totals(data, report=None):
    spans = {s["name"]: s for s in data["spans"]}
    tour = spans["decode_tour"]
    begin = tour["at"] + tour["wall"]
    end = spans["cp_fingerprint"]["at"]
    region = end - begin
    totals = {"cp": spans["decode_cp"]["wall"], "region": region, "tour": spans["validate_tour"]["wall"]}
    if report:
        overlaps = list(gc_overlaps(data, report))
        events = [t for t in report["intervals"] if begin <= t["start"] and t["end"] <= end]
        gc_time = sum(t["end"] - t["start"] for t in events)
        cp_gc = sum(t for name, _, t in overlaps if name == "decode_cp")
        loads = sum(wall for name, wall, _ in overlaps if name == "loads")
        loads_gc = sum(t for name, _, t in overlaps if name == "loads")
        totals.update(loads=loads, loads_gc=loads_gc, cp_gc=cp_gc, cp_other=totals["cp"] - cp_gc,
                      region_gc=gc_time, collections=len(events), region_other=region - gc_time)
    return totals


def check_repeated_profile(plan):
    for track in (False, True):
        sample = {k: phase_totals(data, obs) for k, data, obs in repeated_profiles(plan, gc=track)}
        for arm in "DG":
            selected = [v for k, v in sample.items() if k.endswith(arm)]
            print(plan, "GC2" if track else "spans", arm,
                  *(f"{k}={mean(row[k] for row in selected):.5f}" for k in selected[0]))
    for label, data, report in repeated_profiles(plan, gc=True):
        print(plan, label, "GC2 overlap/elapsed",
              *(f"{name} {gc:.4f}/{wall:.4f}" for name, wall, gc in gc_overlaps(data, report)
                if gc or name in {"decode_cp", "validate_tour"}))
    values = [profile_metrics(data) for _, data, _ in repeated_profiles(plan)]
    print(plan, "profiled D/G/G/D", len(values))
    for k, d, g, delta, mid, changes in stats(values):
        print(f"{k:16} {d:9.4f} {g:9.4f} {g - d:+8.4f}s  {delta:+7.2f}%  median {mid:+7.2f}%  "
              + " ".join(f"{n:+.2f}" for n in changes))


def check_trials(plan, previous=None):
    meta, *raw = rows(plan)
    repeats = 0 if plan == "partial" else 3
    assert meta["pin"] == (PILOT if plan == "partial" else SERIES)
    assert meta["script"] == sha256((SCRIPTS / "experiment_gen2_restart.py").read_bytes()).hexdigest()
    assert meta["sha"] == SOURCES[plan] and meta["plan"] == plan and meta["flags"] == FLAGS
    assert meta["repeats"] == repeats and len(raw) == 4 + 8 * repeats
    labels = [f"{i}-{j}{arm}" for i in range(repeats + 1)
              for j, arm in enumerate("DGGD" if i else "DG", 1)]
    baseline = raw[1]
    expected = proof_evidence(baseline)
    assert signature(expected) == PREVIOUS[plan]
    if previous:
        assert expected == prior_evidence(rows(plan, previous)[2]["records"])
    for label, start, row in zip(labels, raw[::2], raw[1::2], strict=True):
        assert label == start["label"] == row["label"] and start["op"] == "start" and row["op"] == "verified"
        proof = label.startswith("0-")
        assert row["next"]["open"]["sqlite"] == SAVED[plan]
        assert row["first"]["saved"] == row["next"]["open"]["state"]
        for phase in ("first", "next"):
            observed, ref = row[phase], baseline[phase]
            assert observed["open"]["state"] == ref["open"]["state"]
            assert observed["open"]["io"] == ref["open"]["io"]
            assert observed["open"]["io"]["blobs_written"] == 0
            assert observed["open"]["opened_at"] < observed["finished_at"]
            assert row["first"]["finished_at"] < row["next"]["open"]["opened_at"]
            assert observed["accepted"][2:] == observed["saved"][2:]
            assert all(observed[k] == ref[k] for k in ("accepted", "saved", "request", "result", "preview"))
            pool = observed["pool"]
            assert pool["restarts"] == pool["parent_fallback"] == 0 and pool["slots"] == 1
            assert pool["worker_input"] == "compact"
            ev = ref["evidence"]
            wire = ev[-1]["wire"]
            ids = wire["ids"]
            assert wire["chunks"] == [ids[i::4] for i in range(4) if ids[i::4]]
            assert pool["matches"] == len(ids)
            assert pool["input_transfer_bytes"] == len(wire["chunks"]) * wire["input"][0]
            assert pool["transfer_bytes"] == pool["input_transfer_bytes"] + wire["output_bytes"]
            if proof:
                assert observed["evidence"] == ev
            else:
                assert observed["evidence"] == ([{**e, "wire": None} for e in ev] if phase == "next" else [])
        assert row["next"]["evidence"][0]["event"] == baseline["first"]["evidence"][0]["event"]
    print(plan, "verified", *labels)
    if repeats:
        check_profile(plan, baseline)
        check_repeated_profile(plan)
        trials = [metrics(r) for r in raw[5::2]]
        for k, d, g, delta, mid, changes in stats(trials):
            print(f"{k:16} {d:9.4f} {g:9.4f} {delta:+7.2f}%  median {mid:+7.2f}%  "
                  + " ".join(f"{n:+.2f}" for n in changes))


def check_trace():
    saved = (HERE / "trace-d.jsonl").read_bytes()
    assert saved == (HERE / "trace-g.jsonl").read_bytes()
    assert sha256(saved).hexdigest() == "632990536f013b866f412161fe81af7f0a3a83afe282d0c29267a5d68283bfb0"
    trace = rows("trace-d")
    assert len(trace) == 64 and sum(row["op"] == "step" for row in trace) == 25
    assert sum(row.get("action") == "season-transition" for row in trace) == 1
    assert sum(row.get("action") == "transition" for row in trace) == 4
    assert [r["head"] for r in trace if r["op"] == "restart"][-2:] == ["restore-0", "restore-1"]
    assert sum(row["op"] == "isolation" for row in trace) == 1
    assert [(r["pointer"], r["audit"]["steps"]) for r in trace if r["op"] == "replay"] == [
        ("branch", 30), ("alternate", 22)]
    print("trace D/G: 64 identical records including restore and replay of both pointers")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", type=Path, help="Optional directory of original #2112 records")
    options = parser.parse_args()
    if not __debug__:
        parser.error("Use assertions")
    check_trace()
    for plan in ("partial", "late", "semi"):
        check_trials(plan, options.previous)
