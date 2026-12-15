"""Compare two clean controlled probes and group their observed requests."""

import json
import sys
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent


def unique_keys(items):
    values = dict(items)
    if len(values) != len(items):
        raise ValueError("Duplicate field in W2 evidence")
    return values


def load(path):
    return json.loads(path.read_text(), object_pairs_hook=unique_keys)


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def verify_case(report, traces, timings, node, warm):
    records = traces[node]
    case = report["cases"][node]
    assert case["http_sha256"] == digest(records)
    assert case["http_statuses"] == [row[4] for row in records]
    assert case["http_operations"] == len(records)
    assert report["server_boundaries"][node]["warm_post"] is warm
    assert [row[:2] for row in report["phases"][node]] == [
        [name, "passed"] for name in ["setup", "call", "teardown"]
    ]
    assert case["revisions"] == len(case["payload_sha256"]) == 9
    assert len(set(case["revision_ids_sha256"])) == 9
    assert {422, 409, 200, 201} <= set(case["http_statuses"])
    followup = [[m, p, s] for section, m, p, s, *_ in timings[node] if section == "followup"]
    assert followup == [[row[0], row[1], row[4]] for row in records]


def category(path):
    if path.endswith("/health"):
        return "health"
    if "/initial-world" in path or path.endswith("/working-draft"):
        return "population"
    if "/calendar-opening-knockout" in path:
        return "opening"
    if "/calendar-sporting-week" in path:
        return "advance"
    if "/knockouts/simulate" in path:
        return "follow-up command"
    if path.endswith("/calendar-continuation"):
        return "inspection"
    if path.endswith("/calendar-continuation/save"):
        return "save"
    if path.endswith("/replay"):
        return "replay"
    if path.endswith(("/restore", "/restore-preflight")):
        return "restore"
    raise ValueError(f"Unclassified HTTP path {path}")


def expected_protocol(scored):
    """Hand-enumerated from the original tests and Save, week and Restore helpers."""
    command = ("POST", "follow-up command", 201)
    first = [("POST", "follow-up command", code) for code in (422, 409, 201, 201)]
    view = ("GET", "inspection", 200)
    save = [view, ("POST", "save", 201)]
    advance = [view, ("POST", "advance", 200), ("POST", "advance", 201), *save]
    restart = [("GET", "health", 200), view]
    restore = [("GET", "restore", 200), ("POST", "restore", 201), view]
    replay = [("GET", "replay", 200)] * (3 if scored else 7)
    if scored:
        return [*first, view, *save, command, *advance, *restart, *replay, command, *restore, *restore]
    blocked = ("POST", "follow-up command", 409)
    return [*first, view, blocked, *save, command, *replay, *advance, command,
            *restart, *replay, command, *restore, *restore]


def restore_targets(records, ids, scored):
    calls = [(method, path) for method, path, *_ in records if category(path) == "restore"]
    expected = [6 if scored else 5, 7]
    for number, position in enumerate(expected):
        preflight, execution = calls[2 * number:2 * number + 2]
        assert preflight == ("GET", execution[1] + "-preflight")
        assert execution[0] == "POST" and execution[1].endswith("/restore")
        assert digest(execution[1].split("/")[-2]) == ids[position - 1]
    return expected


def protocol(node, case, records):
    scored = "followup_scored_knockout_flow" in node
    sequence = [(m, category(path), status) for m, path, _, _, status, _ in records]
    assert sequence == expected_protocol(scored), node
    replay = [record for record in records if category(record[1]) == "replay"]
    paths = [record[1] for record in replay]
    assert len(set(paths)) == (3 if scored else 7)
    if not scored:
        assert replay[:7] == replay[7:]
    commands = [r for r in records if category(r[1]) == "follow-up command" and r[4] == 201]
    assert all(row == commands[0] for row in commands)
    return {
        "operations": len(sequence),
        "successful_submissions_of_same_request": len(commands),
        "distinct_success_response_hashes": len({r[5] for r in commands}),
        "distinct_replay_paths": len(set(paths)),
        "replay_reads": len(paths),
        "distinct_replay_response_hashes": len({r[5] for r in replay}),
        "restore_target_sequences": restore_targets(records, case["revision_ids_sha256"], scored),
    }


def challenges(records):
    """Corrupt copies of the diagnostic trace, leaving the captured exchanges untouched."""
    replay = [i for i, row in enumerate(records) if category(row[1]) == "replay"]
    commands = [i for i, row in enumerate(records) if category(row[1]) == "follow-up command" and row[4] == 201]
    restores = [i for i, row in enumerate(records) if category(row[1]) == "restore"]
    first, second, last = replay[0], replay[1], commands[-1]
    yield "accepted invalid command", {0: {4: 201}}
    yield "stale submit input", {last: {3: "0" * 64}}
    yield "changed idempotent response", {last: {5: "0" * 64}}
    yield "duplicate replay path", {second: {1: records[first][1]}}
    yield "both Restores target W3", {
        restores[0]: {1: records[restores[2]][1]},
        restores[1]: {1: records[restores[3]][1]},
    }
    if len(replay) == 14:
        yield "reordered replay bodies after restart", {
            replay[7]: {5: records[replay[8]][5]},
            replay[8]: {5: records[replay[7]][5]},
        }


def checked_protocol(node, case, records):
    result = protocol(node, case, records)
    rejected = []
    for name, changes in challenges(records):
        altered = [list(row) for row in records]
        for i, fields in changes.items():
            for field, value in fields.items():
                assert value != altered[i][field]
                altered[i][field] = value
        try:
            protocol(node, case, altered)
        except AssertionError:
            rejected.append(name)
        else:
            raise AssertionError(f"Protocol check missed {name}")
    return {**result, "rejected_same_count_trace_mutations": rejected}


def costs(timings):
    groups = defaultdict(list)
    for rows in timings.values():
        for section, method, path, status, wall, cpu in rows:
            assert section in {"setup", "followup"}
            assert wall >= 0 and cpu >= 0
            group = " ".join([section, method, category(path), str(status)])
            groups[group].append((wall, cpu))
    return cost_summary(groups)


def cost_summary(groups):
    return {
        key: {
            "requests": len(rows),
            "wall_s": round(sum(t[0] for t in rows), 6),
            "process_cpu_s": round(sum(t[1] for t in rows), 6),
            "longest_s": max(t[0] for t in rows),
        }
        for key, rows in sorted(groups.items())
    }


def command_costs(timings):
    # All rows begin at the first follow-up POST. Count only successful
    # continuation Saves. The single subsequent health reply marks reopen.
    groups = defaultdict(list)
    stages = {0: "pending", 1: "saved W2", 2: "saved W3"}
    for rows in timings.values():
        seen = reopened = False
        saves = 0
        for section, _method, path, status, wall, cpu in rows:
            if section != "followup":
                continue
            action = category(path)
            if action == "health":
                reopened = True
            elif action == "save" and status == 201:
                saves += 1
            elif action == "follow-up command" and status == 201:
                stage = "after reopen" if reopened else stages[saves]
                groups[stage if seen else "first"].append((wall, cpu))
                seen = True
        assert seen and reopened and saves == 2
    result = cost_summary(groups)
    assert {k: v["requests"] for k, v in result.items()} == {
        "first": 4, "pending": 4, "saved W2": 4, "saved W3": 2, "after reopen": 4,
    }
    return result


def observe(directory, pin, nodes, warm):
    report = load(directory / "report.json")
    assert report["commit"] == pin and report["exit_code"] == 0
    assert report["probe_sha256"] == sha256((HERE / "compare_history.py").read_bytes()).hexdigest()
    traces = load(directory / "details.json")
    timings = load(directory / "timings.json")
    assert list(report["cases"]) == list(traces) == list(timings) == nodes
    for node in nodes:
        verify_case(report, traces, timings, node, warm)
    case_rows = report.pop("cases")
    report["costs"] = costs(timings)
    report["successful_tournament_posts"] = command_costs(timings)
    report["trace_sha256"] = sha256((directory / "details.json").read_bytes()).hexdigest()
    return report, case_rows, traces


def compare(left, right):
    assert left.resolve() != right.resolve()
    pins = load(HERE / "contracts.json")["pins"]
    nodes = load(HERE / "benchmark.json")["nodes"][::-1]
    control, a, trace = observe(left, pins["control"], nodes, True)
    guard, b, recorded = observe(right, pins["final"], nodes, False)
    assert a == b and trace == recorded
    assert control["trace_sha256"] == guard["trace_sha256"]
    assert len({r["revision_ids_sha256"][2] for r in a.values()}) == 2
    return {
        "method": "Controlled UUIDv4 streams per calendar through W2 and per node afterwards. "
                  "Reverse order, fresh pytest interpreter per arm, private real HTTP and SQLite. "
                  "The guard reuses only its own W2 setup.",
        "scope": "Timings include tracing in the pytest process. Request groups measure successful "
                 "transport and decoding before diagnostic hashing, including server-thread CPU. "
                 "No transport exception time, direct repository setup or non-HTTP work is counted in groups. "
                 "Setup ends immediately before the first follow-up POST. No ordinary CI saving follows.",
        "hashes": "Each trace covers method, path, query, request inputs, status and response from the first "
                  "follow-up POST onward. Only non-null created_at values are replaced after parsing. "
                  "Hash all nine raw payload_json fields separately without omissions.",
        "control": control, "final": guard, "matched_cases": a,
        "checked_protocols": {n: checked_protocol(n, a[n], trace[n]) for n in nodes},
        "total_compared_requests": sum(len(v) for v in trace.values()),
        "total_compared_rows": sum(v["revisions"] for v in a.values()),
    }


def verify_archive():
    """Check exported fingerprints and protocol controls without running the engine."""
    traces = load(HERE / "exchanges.json")
    summary = load(HERE / "history.json")
    nodes = load(HERE / "benchmark.json")["nodes"][::-1]
    pins = load(HERE / "contracts.json")["pins"]
    assert list(traces) == list(summary["matched_cases"]) == nodes
    # Recreate the capture script's exact JSON serialization.
    raw = (json.dumps(traces, indent=2) + "\n").encode()
    for name in ("control", "final"):
        arm = summary[name]
        assert arm["commit"] == pins[name] and arm["exit_code"] == 0
        assert arm["trace_sha256"] == sha256(raw).hexdigest()
        assert arm["probe_sha256"] == sha256((HERE / "compare_history.py").read_bytes()).hexdigest()
    mutations = []
    for node, records in traces.items():
        case = summary["matched_cases"][node]
        assert digest(records) == case["http_sha256"]
        assert [row[4] for row in records] == case["http_statuses"]
        checked = checked_protocol(node, case, records)
        assert checked == summary["checked_protocols"][node]
        mutations.extend(checked["rejected_same_count_trace_mutations"])
    assert len(mutations) == 22
    assert sum(len(rows) for rows in traces.values()) == summary["total_compared_requests"] == 126
    return {"archived_calls": 126, "same_count_mutations_rejected": len(mutations)}


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions before checking diagnostic evidence")
    if sys.argv[1:] == ["--verify-archive"]:
        output = verify_archive()
    else:
        baseline, final = map(Path, sys.argv[1:])
        output = compare(baseline, final)
    print(json.dumps(output, indent=2))
