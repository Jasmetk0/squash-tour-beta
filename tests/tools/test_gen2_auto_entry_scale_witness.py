"""Pure controls for the evidence verifier (not runtime acceptance)."""

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.support.gen2_native import NativeScenario
from tools.gen2_controlled_bench.auto_entry_portfolio_fixture import (
    cases_for,
    signed_outcomes,
    stagger_simulation_slots,
)


def test_portfolio_fixture_keeps_signed_stage_order_and_real_shared_slots():
    for population, sizes, weeks in (
        (256, [8, 4], {7}),
        (512, [8, 4, 4, 8], {7, 12}),
        (1000, [8, 4, 4, 8, 8, 4], {7, 12, 17}),
    ):
        cases = cases_for(population)
        assert [c.main_entrants for c in cases] == sizes
        assert {c.play_week for c in cases} == weeks
        assert len({c.edition_id for c in cases}) == len(cases)
        clock = RunCalendar.from_metadata(NativeScenario(population=population).calendar)
        specs = [c.product_spec(clock) for c in cases]
        for c, spec in zip(cases, specs, strict=True):
            stages = spec.stage_weeks()
            assert [week.week for week in stages.values()] == [1, c.play_week - 3, c.play_week - 2, c.play_week - 1]
            assert spec.week.week == c.play_week
        executable = stagger_simulation_slots(cases)
        for left, right in zip(executable[::2], executable[1::2], strict=True):
            left_spec, right_spec = (case.product_spec(clock) for case in (left, right))
            assert left_spec.week == right_spec.week
            assert set(left.slots).isdisjoint(right.slots)
            assert left_spec.dates()["qualification_open"] == right_spec.dates()["main_close"]
    with pytest.raises(ValueError, match="population"):
        cases_for(1024)


def positive_control():
    cases = cases_for(256)
    editions, counted = {}, {}
    for case in cases:
        winner = [f"{case.edition_id}:{n}" for n in range(case.qualifiers)]
        direct = [f"{case.edition_id}:direct:{n}" for n in range(case.main_entrants - case.qualifiers)]
        eliminated = [f"{case.edition_id}:q-loser:{n}" for n in range(4 - case.qualifiers)]
        matches = []
        for slot, length in enumerate(case.rounds, start=1):
            if slot == case.q_finals:
                players = winner + eliminated[:case.qualifiers]
            elif slot == case.q_finals + 1:
                players = winner + direct
            else:
                players = [f"{case.edition_id}:{slot}:{n}" for n in range(length * 2)]
            for index in range(length):
                matches.append({"slot": slot, "match_id": f"{case.edition_id}:{slot}:game:{index}",
                                "player_a_id": players[index], "player_b_id": players[length + index],
                                "winner_player_id": players[index], "rally_count": 1})
        awards = [{"player_id": pid, "qualification_points": 7 if pid in winner else 0, "main_points": 1}
                  for pid in winner + direct + eliminated]
        editions[case.edition_id] = {"matches": matches, "results": awards}
        counted.update({(award["player_id"], case.edition_id): (award["qualification_points"], award["main_points"])
                        for award in awards})
    return cases, editions, counted


@pytest.mark.parametrize("mutate", ["replace-qualifier", "shared-player", "wrong-award", "duplicate-match"])
def test_witness_rejects_a_broken_synthetic_control(mutate):
    cases, editions, counted = positive_control()
    evidence = signed_outcomes(cases, editions, counted)
    assert sum(c["matches"] for c in evidence["editions"].values()) == 15
    a, b = [v["matches"] for v in editions.values()]
    if mutate == "replace-qualifier":
        a[0]["winner_player_id"] = "not-in-main"
    elif mutate == "shared-player":
        b[0]["player_a_id"] = a[0]["player_a_id"]
    elif mutate == "duplicate-match":
        b[0]["match_id"] = a[0]["match_id"]
    else:
        counted[next(iter(counted))] = (999, 999)
    with pytest.raises(AssertionError):
        signed_outcomes(cases, editions, counted)


def test_observer_counts_each_seen_process_once_and_reports_missing_tree(tmp_path):
    from tools.gen2_controlled_bench.auto_entry_resources import Peaks, tree_sample

    proc = tmp_path / "proc"
    for pid, parent, rss in [(1, 0, 120), (2, 1, 200), (3, 2, 300), (8, 0, 999)]:
        root = proc / str(pid)
        root.mkdir(parents=True)
        (root / "status").write_text(f"Name:\tgenerated\nPPid:\t{parent}\nVmRSS:\t{rss} kB\n")
    (proc / "meminfo").write_text("MemAvailable: 62400 kB\n")
    file = tmp_path / "generated.sqlite"
    file.write_bytes(b"012345")
    file.with_suffix(".sqlite-wal").write_bytes(b"012")
    assert tree_sample(1, proc) == (620, 3)
    assert tree_sample(9, proc) is None
    samples = Peaks()
    samples.sample(file, 1, proc)
    assert samples.sampled_tree_peak_rss_kib == 620 and samples.sampled_peak_processes == 3
    assert (samples.sampled_peak_sqlite_bytes, samples.sampled_peak_wal_bytes) == (6, 3)
    assert samples.min_host_available_kib == 62400


def test_full_year_contains_real_last_week_tournaments_and_has_a_rollover_horizon():
    from tools.gen2_controlled_bench.auto_entry_full_season import cases

    profiles = cases()
    assert len(profiles) == 8
    clock = RunCalendar.from_metadata(NativeScenario(population=128, seasons=2).calendar)
    assert clock.advance_weeks(0, 52, 1).season_week == 1
    assert clock.advance_weeks(0, 52, 1).season_index == 1
    for first, second in zip(profiles[::2], profiles[1::2], strict=True):
        assert first.play_week == second.play_week
        assert first.slots == (1, 2, 3, 4) and second.slots == (5, 6, 7, 8)
        assert sorted((first.main_entrants, second.main_entrants)) == [4, 8]
        assert first.product_spec(clock).dates()["qualification_open"] == second.product_spec(clock).dates()["main_close"]
    assert {profile.play_week for profile in profiles} == {9, 23, 37, 52}


def test_full_year_rank_projection_never_loses_historical_retiree_awards():
    from tools.gen2_controlled_bench.auto_entry_full_season import (
        full_season_projection,
    )

    cases, editions, counted = positive_control()
    retired = next(iter(counted))[0]
    active = {key: values for key, values in counted.items() if key[0] != retired}
    view = {"edition_evidence": editions, "players": [{"player_id": retired, "status": "retired"}],
            "state": {"rankings": [{"rows": [{"player_id": pid, "counted_results": [{"edition_id": eid}]}
                                             for pid, eid in active]}]}, "contributions": {}}
    for (pid, eid), (q, m) in counted.items():
        view["contributions"].setdefault(pid, []).append(
            {"edition_id": eid, "qualification_points": q, "main_points": m},
        )

    class Proof:
        def sporting_evidence(self, view, cases, *, retired):
            return signed_outcomes(cases, view["edition_evidence"], active, retired=retired)

    assert full_season_projection(view, Proof(), cases)["historic_awards_excluded_for_retirees"] == 1
    view["contributions"].pop(retired)
    with pytest.raises(AssertionError):
        full_season_projection(view, Proof(), cases)


def test_concrete_full_year_cutoffs_match_exact_deadline_positions():
    from tools.gen2_controlled_bench.auto_entry_full_season import (
        ConcreteCutoffProof,
        cases,
    )

    profiles = cases()
    proof = ConcreteCutoffProof(profiles)
    for case in profiles:
        proof.rankings[case.edition_id] = "fixture-frozen-main"
        proof.latest_applications["p", case.edition_id] = {"origin": "main", "status": "confirmed"}
        proof.latest_applications["q", case.edition_id] = {"origin": "qualification", "status": "confirmed"}
        exact = {"stage": "decide", "week": case.main_open, "ordinal": 2, "cutoff_attention": [],
                 "main_cutoff": {case.edition_id: {"selected_main": ["p"], "ranking": "fixture-frozen-main",
                                                  "position": [case.main_open, 2]}}}
        foreign = {**exact, "week": case.main_open - 1}
        with pytest.raises(AssertionError):
            ConcreteCutoffProof(profiles).observe_signed_entry(foreign)
        proof.observe_signed_entry(exact)
        position = [case.main_open + 1, 2]
        proof.observe_signed_entry({"stage": "decide", "week": position[0], "ordinal": 2,
                                    "cutoff_attention": [], "final_commitment_fields": {
                                        case.edition_id: {"selected_main": ["p"], "selected_qualification": ["q"],
                                                          "position": position, "ranking": "fixture-frozen-main"}}})
    assert proof.verify_complete() == {"exact_main_cutoffs": 8, "exact_final_commitment_fields": 8,
                                       "final_qualification_candidates": 8, "head_bound_deadline_slots": 12,
                                       "forecast": "not-enabled", "cutoff_attention": 0}


def test_command_cas_uses_exact_previously_saved_view_and_rejects_preview_changes(monkeypatch):
    from tools.gen2_controlled_bench import auto_entry_portfolio_scale as scale

    original = {"saved": True, "saved_head_revision_id": "head", "checkpoint_fingerprint": "checkpoint",
                "tour_fingerprint": "tour"}
    sent = []

    class Tour:
        url = "http://127.0.0.1:8080/generated"

        def view(self):
            return original.copy() if len(sent) == 1 else {**original, "saved_head_revision_id": "unrelated"}

    def preview(method, url, expected, command):
        sent.append(command.copy())
        assert (method, url, expected) == ("POST", Tour.url + "/preview", 200)
        return {"preview_fingerprint": "reviewed"}

    monkeypatch.setattr(scale, "call", preview)
    proof = scale.Proof(reuse_saved_view=True)
    result = proof.review(Tour(), original, "transition", "s1-w1")
    assert result["expected_preview_fingerprint"] == "reviewed" and result["explicit_confirmation"]
    assert tuple(sent[0][field] for field in ("expected_saved_head", "expected_checkpoint_fingerprint",
                                               "expected_tour_fingerprint")) == ("head", "checkpoint", "tour")
    with pytest.raises(AssertionError):
        proof.review(Tour(), original, "transition", "s1-w1")


def test_bounded_projection_excludes_future_editions_while_keeping_their_announcements():
    from tools.gen2_controlled_bench.auto_entry_portfolio_scale import Proof

    played, editions, counted = positive_control()
    all_ids = {case.edition_id for case in cases_for(1000)}
    proof = Proof()
    proof.retry_checked = True
    proof.public = all_ids.copy()
    proof.adopted = {eid: {r["player_id"] for r in evidence["results"]} for eid, evidence in editions.items()}
    snapshot = {"edition_evidence": editions, "state": {"rankings": [{"rows": [
        {"player_id": pid, "counted_results": [{"edition_id": eid, "qualification_points": q, "main_points": m}]}
        for (pid, eid), (q, m) in counted.items()
    ]}]}}
    report = proof.sporting_evidence(snapshot, played, expected_public=all_ids)
    assert report["editions"].keys() == {c.edition_id for c in played}
    with pytest.raises(AssertionError):
        proof.sporting_evidence(snapshot, played)
    future_id = min(all_ids.difference(report["editions"]))
    snapshot["edition_evidence"][future_id] = next(iter(editions.values()))
    with pytest.raises(AssertionError):
        proof.sporting_evidence(snapshot, played, expected_public=all_ids)


def test_bounded_cutoff_proof_requires_only_exact_first_pair():
    from tools.gen2_controlled_bench.auto_entry_full_season import (
        ConcreteCutoffProof,
        cases,
    )

    plans = cases()
    first_pair = [c for c in plans if c.play_week < 10]
    ids = {c.edition_id for c in first_pair}
    witness = ConcreteCutoffProof(plans)
    witness.cutoffs = {c.edition_id: (c.main_open, 2) for c in first_pair}
    witness.final_fields = {c.edition_id: (c.main_open + 1, 2) for c in first_pair}
    witness.reviewed_deadline_slots = set(witness.cutoffs.values()) | set(witness.final_fields.values())
    assert witness.verify_complete(ids)["head_bound_deadline_slots"] == 3
    with pytest.raises(AssertionError):
        witness.verify_complete()
