"""The paired benchmark may report a speedup only for proven equal sporting work."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from tools.paired_engine_bench import history, host, report, runner, workload as plan

pytestmark = pytest.mark.pr_critical

FROZEN_SCHEDULE = "a69be5d40b1a7f9abb7aa7c78d4ee89d730edd56d1a7262d3b0c4e3b1bac303a"
HOST = {"os": "TestOS", "machine": "x", "cpu_model": "CPU", "logical_cpus": 4, "total_memory_mib": 8000,
        "python": "3.12.10", "sqlite": "3", "openssl": "3", "available_memory_mib": 4000}


def rows_for(factor=1.0, *, weeks=(3, 4), checkpoint="c", tour="t", status="complete", done=True):
    """The rows one leg writes: a draft-only week with one Save, then a match week."""
    sporting = {"week": 3, "checkpoint": "start", "players": "p", "ranking": None, "player_count": 32}
    memory = {"rss_mib": 90.0, "peak_rss_mib": 100.0 * factor}
    rows = [{"kind": "op", "week": None, "op": "inspect", "action": "open", "wall_s": 1.0, "cpu_s": 1.0},
            {"kind": "open", "process_to_open_s": 1.0, "open_s": 0.5, "first_inspect_s": 1.0, "sporting": sporting,
             **memory, "db_bytes": 1_048_576, "wal_bytes": 0}]
    for n, week in enumerate(weeks, start=1):
        rows += [{"kind": "op", "week": week, "op": op, "action": "transition", "wall_s": factor, "cpu_s": factor}
                 for op in report.OPERATIONS]
        rows.append({"kind": "saved", "week": week, "n": n, "action": "transition", "commands": [f"cmd{week}"],
                     "checkpoint": f"{checkpoint}{week}", "head": f"h{n}", "tour": f"{tour}{week}"})
        rows.append({"kind": "week", "week": week, "wall_s": 4 * factor + 0.1, "cpu_s": 4 * factor, "saves": n,
                     "commands": n, "matches": 3, "rallies": 200, "editions": 1,
                     "sporting": sporting | {"week": week, "checkpoint": f"{checkpoint}{week}"}, "results": f"r{week}",
                     **memory, "db_bytes": 1_048_576 * (1 + n), "wal_bytes": 0, "io": {"read_bytes": 1, "write_bytes": 2_097_152}})
    if status:
        rows.append({"kind": "end", "status": status, "saves": len(weeks), "commands": len(weeks),
                     "final": sporting, "head": "h", "writer": None})
    if done:
        rows += [{"kind": "closed", "db_bytes": 1_048_576 * 4, "wal_bytes": 0}, {"kind": "done", "stage": "play"}]
    return rows


CHECKS = [{"kind": "reopened", "open_s": 0.5, "first_inspect_s": 0.5},
          {"kind": "history", "method": "replay"}, {"kind": "done"}]


def leg(label, index, factor=1.0, *, probe=0.1, verify=CHECKS, exit_status="exited", facts=HOST, other_cores=0.1, **kw):
    probes = {side: {"arithmetic": probe, "encoding": probe, "sqlite": probe} for side in ("before", "after")}
    return report.build_leg(rows_for(factor, **kw), label=label, index=index, exit_status=exit_status,
                            verify_rows=verify, probes=probes, host=facts, other_cores=other_cores)


def manifest(order="ABBA"):
    return {"order": order, "arms": [{"label": x, "generation": g, "transport": "direct", "commit": x.lower() * 40, "env": {}}
                                     for x, g in (("A", "gen1"), ("B", "gen2"))],
            "workload": plan.Workload(32, 16, 4).identity(), "host": HOST,
            "stable_host_fields": list(host.STABLE_FIELDS), "warnings": []}


def abba(**changes):
    legs = [leg("A", 1, 10.0), leg("B", 2, 1.0, tour="u"), leg("B", 3, 1.1, tour="u"), leg("A", 4, 11.0)]
    for index, replacement in changes.items():
        legs[int(index[1:]) - 1] = replacement
    return legs


# ------------------------------------------------------------------ workload

def test_schedule_is_the_frozen_giant_season():
    schedule = plan.season_schedule()
    assert plan.schedule_digest() == FROZEN_SCHEDULE
    assert len(schedule) == 60 and {e.size for e in schedule} == {4, 8}
    assert [e.week for e in schedule][:7] == [4, 5, 6, 7, 8, 8, 9] and schedule[-1].week == 51
    assert schedule[0].point_table == {"champion": 100, "finalist": 60, "semifinal": 36}


def test_every_event_is_planned_two_weeks_before_it_is_played():
    assert [e.edition_id for w in range(2, 50) for e in plan.planned_in(w)] == [e.edition_id for e in plan.season_schedule()]
    assert not plan.played_in(3) and len(plan.played_in(8)) == 2


@pytest.mark.parametrize("change", [{"players": 15}, {"born": -1}, {"until_week": 2}, {"until_week": 52}])
def test_unsupported_workloads_are_refused(change):
    with pytest.raises(ValueError):
        plan.Workload(**{"players": 32, "born": 16, "until_week": 5} | change)


def test_simultaneous_fields_are_disjoint_and_use_only_active_initial_players():
    initial = [f"p{i:02d}" for i in range(32)]
    fields = plan.fields_for(plan.played_in(8), [*initial[1:], "newcomer"], initial)
    chosen = [p for ids in fields.values() for p in ids]
    assert len(chosen) == len(set(chosen)) == sum(e.size for e in plan.played_in(8))
    assert "newcomer" not in chosen and initial[0] not in chosen
    with pytest.raises(ValueError, match="eligible"):
        plan.fields_for(plan.played_in(8), initial[:5], initial)


def test_a_changed_harness_is_refused():
    with pytest.raises(ValueError, match="pinned content"):
        plan.load_harness(b"import resource\n")


def test_a_command_is_bound_to_the_inspected_state():
    view = {"saved_head_revision_id": "h", "checkpoint_fingerprint": "c", "tour_fingerprint": "t"}
    command = plan.command(view, "transition", "w3")
    assert (command["expected_saved_head"], command["expected_checkpoint_fingerprint"],
            command["expected_tour_fingerprint"], command["seed"]) == ("h", "c", "t", 231)


# ------------------------------------------------------------------ verdicts

def test_equal_work_yields_a_proven_ratio_with_its_conservative_range():
    result = report.assess(manifest(), abba())
    assert result["verdict"] == "comparable" and not result["problems"] and not result["warnings"]
    cost = result["comparisons"][0]["times_lower"]["engine_s"]
    assert cost["ratio"] == pytest.approx(10.0) and cost["evidence"] == "proven"
    assert cost["range"] == pytest.approx([10 / 1.1, 11.0])
    assert result["work"] == {"weeks": 2, "matches": 6, "rallies": 400, "commands": 2, "saved_commands": 2}


def test_the_opening_read_and_client_overhead_are_not_engine_time():
    metrics = report.leg_metrics(leg("A", 1), 4)
    assert metrics["engine_s"] == 6 and metrics["inspect_s"] == 2 and metrics["operations_s"] == 8
    assert metrics["client_overhead_s"] == pytest.approx(0.2)
    assert metrics["first_open_s"] == 1.5 and metrics["cold_reopen_s"] == 1.0
    assert metrics["matches_per_min"] == 45 and metrics["saves_per_min"] == 15 and metrics["weeks_per_min"] == 15
    assert metrics["db_growth_mib"] == 3 and metrics["written_mib"] == 2
    prefix = report.leg_metrics(leg("A", 1), 3)  # the closed file and the reopen hold more weeks than this
    assert prefix["db_growth_mib"] is None and prefix["cold_reopen_s"] is None


@pytest.mark.parametrize("field,value,match", [
    ("checkpoint", "x", "Saved command 1"), ("commands", ["other"], "Saved command 1"), ("head", "x", "Saved command 1")])
def test_any_sporting_difference_removes_the_ratio(field, value, match):
    legs = abba()
    row = next(r for r in legs[2]["saved"])
    row[field] = value
    result = report.assess(manifest(), legs)
    assert result["verdict"] == "not_comparable" and result["comparisons"] == []
    assert any(match in p for p in result["problems"])
    assert "Not comparable because" in report.markdown(result)


@pytest.mark.parametrize("field", ["results", "matches", "rallies", "sporting"])
def test_different_week_evidence_removes_the_ratio(field):
    legs = abba()
    legs[1]["weeks"][1][field] = "different" if field in ("results", "sporting") else 99
    result = report.assess(manifest(), legs)
    assert result["verdict"] == "not_comparable" and any("week 4" in p for p in result["problems"])


def test_generations_may_differ_in_storage_identity_but_one_version_may_not():
    assert report.assess(manifest(), abba())["verdict"] == "comparable"
    legs = abba(_3=leg("B", 3, 1.1, tour="changed"))
    result = report.assess(manifest(), legs)
    assert result["verdict"] == "not_comparable" and "version B is not deterministic between its own legs" in result["problems"]


def test_a_different_host_or_runtime_is_never_a_speedup():
    legs = abba(_4=leg("A", 4, 11.0, facts=HOST | {"cpu_model": "Other"}))
    result = report.assess(manifest(), legs)
    assert result["verdict"] == "not_comparable" and "the legs ran on different hosts or runtimes" in result["problems"]


def test_an_unverified_final_state_is_not_accepted():
    result = report.assess(manifest(), abba(_2=leg("B", 2, tour="u", verify=[])))
    assert result["verdict"] == "not_comparable" and "no verified cold reopen" in result["problems"][0]


def test_a_missing_version_or_order_is_reported():
    result = report.assess(manifest(), abba()[:1])
    assert result["verdict"] == "not_comparable"
    assert "a requested version has no leg" in result["problems"]
    empty = report.assess(manifest(), [])
    assert empty["verdict"] == "not_comparable" and empty["last_common_week"] is None
    assert report.markdown(empty)


# --------------------------------------------------- stops, timeouts and noise

@pytest.mark.parametrize("kw,status", [
    ({"exit_status": "timeout", "status": None, "done": False}, "timeout"),
    ({"exit_status": "failed", "status": None, "done": False}, "failed"),
    ({"status": "soft_time_budget"}, "soft_time_budget"), ({"status": "host_memory_reserve"}, "host_memory_reserve"),
    ({"status": None}, "failed")])
def test_an_incomplete_leg_limits_the_comparison_to_common_saved_weeks(kw, status):
    result = report.assess(manifest(), abba(_4=leg("A", 4, 11.0, weeks=(3,), verify=[], **kw)))
    assert result["legs"][3]["status"] == status
    assert result["verdict"] == "comparable_prefix" and result["last_common_week"] == 3
    assert result["work"]["matches"] == 3 and any(status in w for w in result["warnings"])
    assert result["arms"]["A"]["cold_reopen_s"] is None  # another amount of history
    assert result["comparisons"][0]["times_lower"]["cold_reopen_s"] is None


def test_no_common_saved_week_means_no_comparison():
    result = report.assess(manifest(), abba(_4=leg("A", 4, weeks=(), exit_status="timeout", status=None, done=False, verify=[])))
    assert result["verdict"] == "not_comparable" and "the legs share no completed and saved week" in result["problems"]


def test_overlapping_or_single_legs_are_only_indicative():
    close = [leg("A", 1, 1.0), leg("B", 2, 0.9, tour="u"), leg("B", 3, 1.05, tour="u"), leg("A", 4, 1.1)]
    assert report.assess(manifest(), close)["comparisons"][0]["times_lower"]["engine_s"]["evidence"] == "indicative"
    result = report.assess(manifest("AB"), abba()[:2])
    assert result["comparisons"][0]["times_lower"]["engine_s"]["evidence"] == "indicative"
    assert any("unbalanced" in w for w in result["warnings"]) and any("single leg" in w for w in result["warnings"])


def test_an_effect_within_host_drift_is_not_proven():
    legs = [leg("A", 1, 1.20, probe=0.10), leg("B", 2, 1.0, probe=0.12, tour="u"),
            leg("B", 3, 1.0, probe=0.12, tour="u"), leg("A", 4, 1.20, probe=0.10)]
    result = report.assess(manifest(), legs)
    assert result["comparisons"][0]["times_lower"]["engine_s"]["evidence"] == "indicative"
    assert any("CPU probes drifted by 20%" in w for w in result["warnings"])
    for item, peak in zip(legs, (500, 400, 400, 500)):
        for week in item["weeks"]:
            week["peak_rss_mib"] = peak
    costs = report.assess(manifest(), legs)["comparisons"][0]["times_lower"]
    assert costs["peak_rss_mib"]["evidence"] == "proven"  # memory does not follow the CPU clock


def test_a_negligible_but_repeatable_difference_is_not_proven():
    def summary(a, b):
        return report.summarize([a, b])
    assert report.compare_cost(summary(100.0, 100.1), summary(99.8, 99.9), cpu_drift=0)["evidence"] == "indicative"
    assert report.compare_cost(summary(102.0, 102.1), summary(99.8, 99.9), cpu_drift=0)["evidence"] == "proven"


def test_other_programs_during_a_leg_are_reported():
    result = report.assess(manifest(), abba(_2=leg("B", 2, 1.0, tour="u", other_cores=3.2)))
    assert "other programs kept CPU cores busy during leg 2: 3.2" in result["warnings"]


def test_inspect_is_not_compared_when_only_one_version_encodes_its_response():
    legs = abba()
    for item in legs[1:3]:
        item["end"]["encoded"] = ["inspect"]
    result = report.assess(manifest(), legs)
    costs = result["comparisons"][0]["times_lower"]
    assert costs["inspect_s"] is costs["operations_s"] is None and costs["engine_s"]["evidence"] == "proven"
    assert any("compare Inspect over HTTP" in w for w in result["warnings"])


def test_busy_cpu_time_only_grows():
    first = host.busy_cpu_s()
    assert first is None or 0 < first <= host.busy_cpu_s()


def test_order_balance():
    assert report.balanced("ABBA") and report.balanced("ABCCBA") and report.balanced("BAAB")
    assert not report.balanced("ABAB") and not report.balanced("AABB")


def test_only_the_interrupted_last_row_may_be_broken(tmp_path):
    path = tmp_path / "rows.jsonl"
    path.write_text('{"kind":"open"}\n{"kind":"op","wa', encoding="utf-8")
    assert report.read_rows(path) == [{"kind": "open"}]
    path.write_text('{"kind":"op","wa\n{"kind":"open"}\n', encoding="utf-8")
    with pytest.raises(ValueError):
        report.read_rows(path)
    assert report.read_rows(tmp_path / "missing.jsonl") == []


def test_the_report_is_json_and_renders_every_section():
    result = json.loads(json.dumps(report.rounded(report.assess(manifest(), abba()))))
    text = report.markdown(result)
    for part in ("comparable", "Peak RSS", "Saves per minute", "10.00×", "proven", "Leg", "W4"):
        assert part in text


# ------------------------------------------------------------------ runner

def test_versions_settings_and_order_are_checked():
    arms = runner.parse_arms(["A=gen1@abc", "B=gen2+http@origin/buuk"], ["B:SQUASH_GEN2_CPP_CANONICAL=on"], "ABBA")
    assert [(a["generation"], a["transport"], a["commit"]) for a in arms] == [
        ("gen1", "direct", "abc"), ("gen2", "http", "origin/buuk")]
    assert arms[1]["env"] == {"SQUASH_GEN2_CPP_CANONICAL": "on"}
    for bad in ((["A=gen1@abc"], [], "A"), (["A=gen3@abc", "B=gen2@x"], [], "AB"), (["A=gen1@a", "A=gen2@b"], [], "A"),
                (["A=gen1@--help x", "B=gen2@b"], [], "AB"), (["A=gen1@a", "B=gen2@b"], ["B:PATH=x"], "AB"),
                (["A=gen1@a", "B=gen2@b"], ["C:SQUASH_GEN2_X=1"], "AB"), (["A=gen1@a", "B=gen2@b"], [], "ABC")):
        with pytest.raises(runner.SuiteError):
            runner.parse_arms(*bad)


def test_host_settings_do_not_leak_into_a_leg(monkeypatch):
    monkeypatch.setenv("SQUASH_GEN2_SLOT_WORKERS", "8")
    monkeypatch.setenv("PYTHONPATH", "elsewhere")
    env = host.clean_environment(runner.BASE_ENV)
    assert "SQUASH_GEN2_SLOT_WORKERS" not in env and "PYTHONPATH" not in env
    assert env["PYTHONHASHSEED"] == "0" and env["BETA_ENGINE_MATCH_WORKERS"] == "0"


def test_tree_digest_covers_source_and_configuration_but_not_bytecode(tmp_path):
    (tmp_path / "src" / "__pycache__").mkdir(parents=True)
    (tmp_path / "config").mkdir()
    source = tmp_path / "src" / "a.py"
    source.write_text("x = 1\n")
    first = runner.tree_digest(tmp_path)
    (tmp_path / "src" / "__pycache__" / "a.pyc").write_bytes(b"cache")
    assert runner.tree_digest(tmp_path) == first
    signature = runner.tree_signature(tmp_path)
    (tmp_path / "config" / "a.json").write_text("{}")
    assert runner.tree_digest(tmp_path) != first and runner.tree_signature(tmp_path) != signature


def test_a_changed_export_gets_a_new_content_digest(tmp_path, monkeypatch):
    tree = tmp_path / ("c" * 12)
    (tree / "src").mkdir(parents=True)
    (tree / "src" / "a.py").write_text("x = 1\n")
    monkeypatch.setattr(runner, "export_tree", lambda commit, trees: tree)
    first = runner.pinned_tree("c" * 40, tmp_path)
    assert runner.pinned_tree("c" * 40, tmp_path) == first == (tree, runner.tree_digest(tree))
    (tree / "src" / "a.py").write_text("x = 22\n")
    assert runner.pinned_tree("c" * 40, tmp_path)[1] == runner.tree_digest(tree) != first[1]


@pytest.fixture
def waiting(tmp_path):
    suite = object.__new__(runner.Suite)
    suite.stop_file = tmp_path / "STOP"
    return suite


def test_a_hung_leg_is_killed_and_reported_as_timeout(waiting):
    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    assert waiting.wait(process, 0.1) == "timeout"
    assert process.returncode is not None


def test_a_finished_leg_is_not_a_timeout(waiting):
    process = subprocess.Popen([sys.executable, "-c", "raise SystemExit(3)"])
    assert waiting.wait(process, 60) == "exited" and process.returncode == 3


def test_an_interrupt_asks_the_leg_for_a_saved_boundary(waiting, capsys):
    class Process:
        calls = 0

        def wait(self, timeout=None):
            self.calls += 1
            if self.calls == 1:
                raise KeyboardInterrupt
            return 0

    assert waiting.wait(Process(), None) == "exited" and waiting.stop_file.exists()


def test_host_counters_and_probes(tmp_path):
    assert host.memory_mib()["peak_rss_mib"] > 1
    before = host.io_counters()
    (tmp_path / "blob").write_bytes(b"x" * 1_000_000)
    after = host.io_counters()
    if before is not None:
        assert after["write_bytes"] - before["write_bytes"] >= 1_000_000
    assert set(host.probe(tmp_path, repeats=1)) == {"arithmetic", "encoding", "sqlite"}
    assert not list(tmp_path.glob("bench-probe-*"))
    facts = host.describe(tmp_path)
    assert set(host.STABLE_FIELDS) <= set(facts)
    assert os.environ.get("COMPUTERNAME", "\0") not in json.dumps(facts)


# ------------------------------------------------------------------ worker

@pytest.fixture
def worker(monkeypatch):
    folder = str(Path(runner.WORKER).parent.parent)
    monkeypatch.setattr(sys, "path", [*sys.path, folder])
    from paired_engine_bench import worker as module
    return module


def test_resume_reuses_only_complete_and_verified_legs_of_the_same_suite():
    done = {"identity": "i", "leg": leg("A", 1)}
    assert runner.reusable(done, "i") and not runner.reusable(done, "other")
    assert not runner.reusable({"identity": "i", "leg": leg("A", 1, verify=[])}, "i")
    assert not runner.reusable({"identity": "i", "leg": leg("A", 1, exit_status="timeout")}, "i")


class FakeClient:
    """A minimal engine with one draft flag; it records the client protocol."""

    def __init__(self):
        self.calls, self.saved, self.week = [], True, 3

    encoded = set()

    def prepare(self, _operation, body):
        return body

    def decoded(self, _operation, value):
        return value

    def call(self, operation, body=None):
        self.calls.append(operation)
        if operation == "preview":
            return {"preview_fingerprint": "f"}
        if operation == "execute":
            assert body["explicit_confirmation"] and body["expected_preview_fingerprint"] == "f"
            self.saved = False
            self.week += body["command"]["action"] == "transition"
            return {"action": body["command"]["action"]}
        if operation == "save":
            self.saved = True
            return {}
        return {"saved": self.saved, "saved_head_revision_id": "h", "checkpoint_fingerprint": "c",
                "tour_fingerprint": "t", "draft_version": 1, "next_slot": None, "edition_evidence": {},
                "players": [{"player_id": f"p{i}"} for i in range(32)],
                "state": {"week": {"season_index": 0, "week": self.week}, "rankings": []}}


def play(worker, tmp_path, stop):
    database = tmp_path / "db.sqlite"
    database.write_bytes(b"")
    client, out = FakeClient(), worker.Output(tmp_path / "rows.jsonl")
    season = worker.Season(client, [f"p{i}" for i in range(32)], out, database, stop)
    season.inspect("open")
    return client, season, out


def test_each_version_gets_the_same_client_protocol(worker, tmp_path):
    client, season, out = play(worker, tmp_path, lambda: None)
    season.play_week(3)
    out.stream.close()
    step = ["preview", "execute", "inspect", "save", "inspect"]
    assert client.calls == ["inspect", *step, *step]  # plan the W5 event, then the transition
    rows = report.read_rows(tmp_path / "rows.jsonl")
    assert [r["kind"] for r in rows if r["kind"] != "op"] == ["saved", "saved", "week"]
    assert rows[-1]["saves"] == 2 and rows[-1]["sporting"]["week"]["week"] == 4


def test_a_leg_stops_only_after_a_certified_save(worker, tmp_path):
    client, season, out = play(worker, tmp_path, lambda: "soft_time_budget")
    with pytest.raises(worker.StopRequested):
        season.play_week(3)
    out.stream.close()
    assert client.saved and season.saves == 1 and not season.unsaved
    assert client.calls[-2:] == ["save", "inspect"]
    assert not any(r["kind"] == "week" for r in report.read_rows(tmp_path / "rows.jsonl"))


@pytest.mark.parametrize("name", ["gen1-month-32", "gen2-progress-72", "generations-72", "giant-1000", "transport-32"])
def test_published_tables_match_their_measured_data(name):
    folder = host.ROOT / "docs" / "diagnostics" / "paired_engine_bench"
    data = json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
    assert data["verdict"] == "comparable" and not data["problems"]
    assert report.markdown(data) == (folder / f"{name}.md").read_text(encoding="utf-8")


# ------------------------------------------------------------------ history

def giant_line(kind, **fields):
    return "2026-11-30T22:00:00Z GIANT_LOAD " + json.dumps({"kind": kind, **fields})


def test_historical_logs_become_aggregates_without_player_data():
    week = {"season": 0, "sqlite_total_bytes": 1024 ** 2, "max_rss_kib": 2048}
    lines = ["noise", giant_line("initialized", players=1000, elapsed_seconds=30.0),
             giant_line("week_completed", week=4, elapsed_seconds=100.0, duration_seconds=50.0, editions_completed=1, **week),
             giant_line("edition_completed", edition_id="e", match_count=3, elapsed_seconds=99.0,
                        entrant_ids=["secret-player"], results=[{"player_id": "secret-player", "main_points": 10}]),
             giant_line("save", elapsed_seconds=60.0, duration_seconds=2.0), giant_line("save", elapsed_seconds=61.0, duration_seconds=4.0),
             giant_line("failed", elapsed_seconds=120.0, message="timed out", traceback="private path"),
             "GIANT_LOAD {\"kind\": \"week_comp"]
    summary = history.summarize_log(lines)
    assert summary["last_saved_week"] == [0, 4] and summary["matches"] == 3 and summary["outcome"] == "timed out"
    assert summary["save"] == {"count": 2, "median_s": 3.0, "last_s": 4.0}
    assert summary["elapsed_by_week_s"] == {"4": 100.0} and summary["peak_rss_mib"] == 2.0
    assert "secret-player" not in json.dumps(summary) and "private" not in json.dumps(summary)


def test_same_engine_spread_uses_the_last_common_week():
    runs = {"a": {"elapsed_by_week_s": {"8": 90.0, "9": 100.0, "10": 130.0}}, "b": {"elapsed_by_week_s": {"8": 95.0, "9": 150.0}}}
    assert history.host_spread(runs, {"x64": ["a", "b"]}) == {
        "x64": {"runs": ["a", "b"], "week": 9, "elapsed_s": [100.0, 150.0], "slowest_to_fastest": 1.5}}


def test_result_agreement_compares_only_common_events():
    def event(eid, winner):
        return giant_line("edition_completed", edition_id=eid, match_count=3, elapsed_seconds=1.0, entrant_ids=["a", "b"],
                          results=[{"player_id": winner, "main_points": 100}])
    logs = {"one": [event("e1", "a"), event("e2", "a")], "two": [event("e1", "a")], "three": [event("e1", "b")]}
    assert history.result_agreement(logs) == {"reference": "one", "runs": {
        "two": {"common_events": 1, "different": 0}, "three": {"common_events": 1, "different": 1}}}
