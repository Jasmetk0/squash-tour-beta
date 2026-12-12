"""Audit the G/H archive against #2114 and print the measurements. Python 3.11+, standard library."""
import json
from hashlib import sha256
from pathlib import Path
from statistics import mean, median

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "experiment_gen2_restart_decode"
SCRIPTS = HERE.parents[2] / "scripts"
PRE = "5f279dd4c8a608716bdcc4ef748e1e082605ca42"
OPT = "f24b9b491e2fc2c902c1fef5512c643ce16f1aca"
MEASURE = "128aacf960fcc96067955f8a480e23cad0b228aa"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def rows(name, folder=HERE):
    return [json.loads(line) for line in (folder / f"{name}.jsonl").read_text().splitlines()]


def metrics(row):
    first, following = row["first"], row["next"]
    restart = following["open"]
    stages = (first["open"]["timing"], first["slot"], first["save"], restart["timing"])
    return {
        "open": stages[0]["wall"], "slot": stages[1]["wall"], "save": stages[2]["wall"],
        "semantic": restart["semantic"], "restart": stages[3]["wall"],
        "restart_cpu": stages[3]["cpu"], "restart_MiB": stages[3]["hwm_kib"] / 1024,
        "through_restart": row["through_restart"],
        "phase_cpu": sum(t["cpu"] for t in stages),
        "peak_MiB": max(t["hwm_kib"] for t in stages) / 1024,
        "from_open": restart["opened_at"] - first["open"]["opened_at"],
        "next_slot": following["slot"]["wall"], "next_cpu": following["slot"]["cpu"],
        "next_pool": following["pool"]["seconds"],
        "next_other": following["slot"]["wall"] - following["pool"]["seconds"],
        "next_save": following["save"]["wall"], "next_MiB": following["slot"]["hwm_kib"] / 1024,
        "incl_next": row["through_restart"] + following["slot"]["wall"] + following["save"]["wall"],
        "incl_cpu": sum(t["cpu"] for t in (*stages, following["slot"], following["save"])),
        "incl_MiB": max(t["hwm_kib"] for t in (*stages, following["slot"], following["save"])) / 1024,
        "incl_hash": row["through_restart"] + following["finished_at"] - restart["opened_at"],
    }


def pairs(values):
    for i in range(0, len(values), 4):
        g1, h1, h2, g2 = values[i:i + 4]
        yield g1, h1
        yield g2, h2


def stats(series):
    for key in series[0]:
        grouped = list(pairs([v[key] for v in series]))
        g, h = zip(*grouped, strict=True)
        changes = [100 * (y / x - 1) for x, y in grouped]
        yield key, mean(g), mean(h), 100 * (mean(h) / mean(g) - 1), median(changes), changes


def baseline(plan):
    data = rows(plan, OLD)
    assert data[4]["label"] == "0-2G" and data[4]["op"] == "verified"
    return data[0], data[4]


def check_trials(plan):
    meta, *raw = rows(plan)
    old, proof_g = baseline(plan)
    blocks = 0 if plan == "partial" else 4
    assert meta["pin"] == (OPT if not blocks else MEASURE)
    assert meta["repeats"] == blocks and meta["sha"] == old["sha"] and meta["plan"] == plan
    assert meta["prior"] == digest(OLD / f"{plan}.jsonl")
    assert meta["flags"] == dict(old["flags"], G2_CP_TAGGED="1")
    assert meta["script"] == digest(SCRIPTS / "experiment_gen2_validation.py")
    assert meta["child"] == old["script"] == digest(SCRIPTS / "experiment_gen2_restart.py")
    labels = [f"{i}-{j}{a}" for i in range(blocks + 1) for j, a in enumerate("GHHG" if i else "GH", 1)]
    verified = []
    for label, start, trial in zip(labels, raw[::2], raw[1::2], strict=True):
        assert start["op"] == "start" and start["label"] == trial["label"] == label
        assert start["G2_CP_RANKING"] == str(int(label.endswith("H"))) and trial["op"] == "verified"
        proof = label.startswith("0-")
        assert trial["first"]["saved"] == trial["next"]["open"]["state"]
        assert trial["next"]["open"]["sqlite"] == proof_g["next"]["open"]["sqlite"]
        for phase in ("first", "next"):
            current, expected = trial[phase], proof_g[phase]
            assert current["open"]["state"] == expected["open"]["state"]
            assert current["open"]["io"] == expected["open"]["io"]
            assert current["accepted"][2:] == current["saved"][2:]
            assert all(current[k] == expected[k] for k in ("accepted", "saved", "request", "result", "preview"))
            assert all(current["pool"][k] == v for k, v in expected["pool"].items()
                       if k not in {"seconds", "worker_hwm_mb"})
            assert current["pool"]["restarts"] == current["pool"]["parent_fallback"] == 0
            evidence = expected["evidence"]
            if not proof:
                evidence = [dict(e, wire=None) for e in evidence] if phase == "next" else []
            assert current["evidence"] == evidence
        if not proof:
            verified.append(trial)
    print(plan, "verified", *labels)
    return verified


def profile_stats(data):
    calls = data["calls"]

    def func(substring):
        entry, = [v for k, v in calls.items() if substring in k]
        return entry

    def edge(callee, owner):
        values, = [v for k, v in func(callee)[4].items() if owner in k]
        return values[3]

    snap = "calendar_official.py:151:<lambda>"
    bind = "ranking_snapshot_authority.py:67:_fingerprint"
    results = {}
    for kind, parent, source in [("snapshot", snap, "calendar_official.py:23:_hash"), ("binding", bind, bind)]:
        results[kind] = [func(parent)[0], func(parent)[3], edge("main.py:427:model_dump", parent),
                         edge("__init__.py:183:dumps", source), edge("_hashlib.openssl_sha256", source)]
    actual = len(data["rankings"]["sha"])
    assert data["calendars"] == data["rankings"]["objects"] == data["bindings"]["objects"] == actual
    assert data["rankings"]["contents"] == 1 and data["bindings"]["contents"] == 16
    assert func("calendar_official.py:149:fingerprint")[0] == 3 * actual
    assert func("ranking_snapshot_authority.py:61:fingerprint")[0] == 4 * actual
    results["checks"] = {name: [func(name)[0], func(name)[3]] for name in (
        "calendar_official.py:110:validate_snapshot", "calendar_official.py:77:validate_local_consistency",
        "ranking_snapshot_authority.py:34:validate_scope_and_week", "calendar_tour.py:203:validate_sources",
        "calendar_global_slots.py:639:canonical_evidence", "rallies.py:441:validate_event",
        "rallies.py:198:validate_transition", "timeline.py:49:validate_event_hash",
        "stamina.py:340:validate_transition", "stamina.py:721:validate_chain",
        "rallies.py:905:validate_chain", "method 'validate_json' of 'pydantic_core")}
    results["exclusive"] = {k: func(k)[2] for k in (
        "method 'validate_json' of 'pydantic_core", "method 'to_python' of 'pydantic_core",
        "encoder.py:205:iterencode", "_hashlib.openssl_sha256")}
    return results


def check_profiles(plan):
    old, proof = baseline(plan)
    prior = signatures = None
    for arm in "GH":
        for mode in ("clock", "calls", "memory"):
            header, data = rows(f"{plan}-{arm}-{mode}")
            assert header["pin"] == (PRE if arm == "G" else OPT)
            assert header["mode"] == mode and header["arm"] == arm and header["plan"] == plan
            assert header["script"] == digest(SCRIPTS / "experiment_gen2_validation_profile.py")
            assert header["sha"] == proof["next"]["open"]["sqlite"]
            assert header["flags"] == dict(old["flags"], G2_CP_TAGGED="1", G2_CP_RANKING=str(int(arm == "H")))
            assert data["state"] == proof["first"]["saved"]
            observed = [data[k] for k in ("rankings", "bindings", "keys", "calendars")]
            assert prior is None or prior == observed
            prior = observed
            detail = data["detail"]
            assert abs(detail["outside_gc"] + sum(r[2] for r in detail["gc"]) - detail["cp"]["wall"]) < 1e-6
            assert bool(data["calls"]) == (mode == "calls")
            if mode == "calls":
                result = profile_stats(data)
                n = data["rankings"]["objects"]
                assert result["snapshot"][0] == n * (3 if arm == "G" else 1)
                assert result["binding"][0] == n * (4 if arm == "G" else 1)
                counts = {name: v[0] for name, v in result["checks"].items()}
                assert signatures is None or counts == signatures
                signatures = counts
                print(plan, arm, mode, json.dumps(result))
            else:
                print(plan, arm, mode, json.dumps(detail))


def blocks(trials):
    """Report the four individual block effects and sensitivity to omitting any one block."""
    assert len(trials) == 16

    def change(items):
        g, h = zip(*items, strict=True)
        return 100 * (mean(h) / mean(g) - 1)

    for name in ("restart", "through_restart", "next_slot", "incl_next"):
        paired = list(pairs([metrics(r)[name] for r in trials]))
        effects = [change(paired[i:i + 2]) for i in range(0, 8, 2)]
        rest = [change(paired[:i] + paired[i + 2:]) for i in range(0, 8, 2)]
        yield name, effects, min(rest), max(rest)


def check_continuation(plan):
    previous, proof = baseline(plan)
    expected = proof["next"]
    raw = rows(f"{plan}-continuation")
    labels = [f"{i}-{j}{a}" for i in (1, 2) for j, a in enumerate("GHHG", 1)]
    series = []
    for label, meta, trial in zip(labels, raw[0::2], raw[1::2], strict=True):
        arm = label[-1]
        assert meta["op"] == "input" and meta["pin"] == MEASURE
        assert meta["observer"] == digest(HERE / "continuation.py")
        assert meta["sha"] == expected["open"]["sqlite"]
        assert meta["flags"] == dict(previous["flags"], G2_CP_TAGGED="1", G2_CP_RANKING=str(int(arm == "H")))
        assert meta["plan"] == plan and meta["label"] == label
        assert trial["op"] == "verified" and trial["arm"] == arm
        assert trial["before"] == expected["open"]["state"]
        assert trial["accepted"] == expected["accepted"] and trial["after"] == expected["saved"]
        assert all(trial["pool"][k] == v for k, v in expected["pool"].items()
                   if k not in {"seconds", "worker_hwm_mb"})
        for key in ("opening", "slot", "save"):
            obs = trial[key]
            assert 0 <= sum(obs["gc"]) <= obs["wall"]
            assert abs(sum(v for _, v in obs["full"]) - obs["gc"][2]) < 1e-6
        opening, slot = trial["opening"], trial["slot"]
        series.append({
            "restart": opening["wall"], "restart_GC": sum(opening["gc"]),
            "restart_no_GC": opening["wall"] - sum(opening["gc"]),
            "decode_GC2": sum(t for k, t in opening["full"] if k == "_decode_cp"),
            "decode_count": sum(k == "_decode_cp" for k, t in opening["full"]),
            "freeze_count": sum(k == "_freeze_heap" for k, t in opening["full"]),
            "other_count": sum(k == "other" for k, t in opening["full"]),
            "pool_count": sum(k == "pool" for k, t in slot["full"]),
            "step_decode_count": sum(k == "_decode_cp" for k, t in slot["full"]),
            "step": slot["wall"], "step_CPU": slot["cpu"], "step_MiB": slot["hwm_kib"] / 1024,
            "step_GC": sum(slot["gc"]), "step_no_GC": slot["wall"] - sum(slot["gc"]),
            "step_GC2": slot["gc"][2], "step_pool": trial["pool"]["seconds"],
            "step_other": slot["wall"] - trial["pool"]["seconds"],
            "pool_GC2": sum(t for k, t in slot["full"] if k == "pool"),
            "save": trial["save"]["wall"],
        })
    print(plan, "continuation verified", *labels)
    return series


def check_trace():
    trace = (HERE / "trace-h.jsonl").read_bytes()
    assert trace == (HERE / "trace-g.jsonl").read_bytes() == (OLD / "trace-g.jsonl").read_bytes()
    assert sha256(trace).hexdigest() == "632990536f013b866f412161fe81af7f0a3a83afe282d0c29267a5d68283bfb0"
    print("G/H trace matches #2114 including both restores and both replay audits")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    check_trace()
    check_trials("partial")
    for plan in ("late", "semi"):
        check_profiles(plan)
        trials = check_trials(plan)
        for key, g, h, delta, mid, shifts in stats([metrics(t) for t in trials]):
            print(f"{key:16} {g:9.4f} {h:9.4f} {delta:+7.2f}%  median {mid:+7.2f}%  "
                  + " ".join(f"{n:+.2f}" for n in shifts))
        for name, changes, low, high in blocks(trials):
            print(f"blocks {name:16} " + " ".join(f"{n:+.2f}" for n in changes)
                  + f" omitting one block [{low:+.2f}, {high:+.2f}]")
        series = check_continuation(plan)
        for key in series[0]:
            g, h = zip(*pairs([r[key] for r in series]), strict=True)
            print(f"continuation {key:16} {mean(g):9.4f} {mean(h):9.4f}  "
                  + " ".join(f"{n:.4f}" for n in (r[key] for r in series)))
