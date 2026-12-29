"""Synthetic W52 integration of eight 128-player Opens and two Finals.

No imported players, tournament IDs, historical results or inferred decisions.
The geometry, dates, age sample, seed convention, points and Race are test data.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import subprocess
import sys

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.prestart_template import project_prestart_timing
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_finals_admission import eligible_sources
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_bound_main_seeds import _four_dates, _request_with_tiers
from tests.api.test_gen2_concurrent_template_seats import FEATURE, LARGE, _pair
from tests.api.test_gen2_ordinary_template_finals import MIXED, _spec
from tests.api.test_gen2_ordinary_template_full_fields import FULL128
from tests.api.test_gen2_ordinary_template_large_campaign import (
    _check_ranked_points, _record_active_awards, _verify_awards,
)
from tests.api.test_gen2_ordinary_template_package import _create, _play, _selection, _source
from tests.api.test_gen2_ordinary_template_ranking_periods import LIVE, PROPOSAL, period, timeline
from tests.api.test_gen2_ordinary_template_seed_execution import _assert_seed_binding
from tests.api.test_gen2_ordinary_template_two_finals import _check_finals, _feeder_points
from tests.api.test_gen2_ordinary_template_two_seasons import HORIZON
from tests.api.test_gen2_ordinary_template_w1_draw import _step
from tests.api.test_gen2_publication_timeline import change, plan
from tests.api.test_saved_revision_history_api import _request
from tests.support.atp_template_results import (
    check_counted_feeders, check_finals_results, check_ordinary_rounds, expected_details,
)
from tests.support.gen2_http import invoke
from tests.support.ordinary_campaign_stage import _backup

SOURCE = "2c1bee6f810d7ab715e5ca592377ef0fa4a9db1f78bdbac253da952cdfd71763"


def _opening():
    sample, players = _pair(LARGE, 16)
    return rebind_prestart(sample.editions[0], LARGE), players


def rebind_prestart(old, shape):
    """Keep the named fixture and rebind every calendar reference for the S3 W1 stop."""
    source = _source(HORIZON, shape, event=old.source.edition_id, week=1)
    parts = old.components
    item = _selection(source, shape, format_template=parts.format_template,
                      timing_template=parts.timing_template, award_template=parts.award_template)
    item = item.model_copy(update={"profile": old.profile})
    timing = project_prestart_timing(
        template=parts.timing_template, edition=item.binding.timing_ref,
        schedule_fingerprint=source.schedule.fingerprint, first_play=source.schedule.qualification[0].week,
    )
    notice = old.opening_notice
    prior = notice.prior.model_copy(update={
        "effective": entry_position(HORIZON, -4), "completed_through": entry_position(HORIZON, -5),
    })
    commitment = notice.commitment.model_copy(update={"effective": entry_position(HORIZON, -2)})
    evidence = notice.model_copy(update={
        "timing": timing, "selection_fingerprint": item.notice_target, "prior": prior, "commitment": commitment,
    })
    return item.model_copy(update={"opening_notice": evidence})


def _finals(item, season, n):
    spec = _spec(item.source.edition_id, season, 48, eid=f"synthetic-finals-{season}")
    cutoff = entry_position(HORIZON, 52 * season + 47)
    return spec.model_copy(update={
        "week": cutoff, "cutoff_week": cutoff, "best_n": n,
        "announcement_week": entry_position(HORIZON, 52 * season + 1),
    })


def selection():
    opening, players = _opening()
    reduced, = _four_dates(_request_with_tiers(FULL128, 16, revision=2), FULL128).editions
    regular = _four_dates(_request_with_tiers(FULL128, 32, explicit=False, revision=3), FULL128)
    rows = [opening]
    for i in range(1, 8):
        season, index = divmod(i, 4)
        name = f"synthetic-open-{season}-{index}"
        source = _source(HORIZON, FULL128, event=name, season=season, week=(9, 20, 33, 45)[index])
        selected = reduced if i < 6 else regular.editions[0]
        item = _selection(source, FULL128, format_template=selected.components.format_template,
                          timing_template=selected.components.timing_template)
        rows.append(item.model_copy(update={"phase_policy": selected.phase_policy,
                                            "nominations": selected.nominations}))
    switch = change(HORIZON, 5, 5)
    references = timeline(
        period(HORIZON, -4, -1, PROPOSAL), period(HORIZON, 0, 4, LIVE),
        period(HORIZON, 5, 104, switch.ranking),
    )
    finals = (_finals(rows[1], 0, 4), _finals(rows[5], 1, 2))
    return regular.model_copy(update={
        "calendar": HORIZON, "ranking_timeline": plan(switch),
        "schema_version": MIXED, "editions": tuple(rows), "entry_ranking": references, "finals": finals,
    }), players


def preflight(request, *, opening_wc=False):
    doc = compile_native_template_package(request)
    pilot = _read_edition_document(doc.entities, HORIZON, doc.explicit_scope)
    assert pilot.chronological_closure and pilot.schedule_week == 0
    assert [row.source_event().seeds_count for row in pilot.editions] == [16] * 6 + [32] * 2
    assert [row.shape.qualification_entrants for row in pilot.editions] == [128] * 8
    assert [row.shape.population for row in pilot.editions] == [240] * 8
    assert [row.wild_card_slots for row in pilot.editions] == [8 if opening_wc else 0] + [8] * 7
    assert pilot.editions[0].edition_id == FEATURE
    assert len(pilot.all_finals) == 2
    ordered = []
    for season, spec in enumerate(pilot.all_finals):
        expected = [item.source.edition_id for item in request.editions[season * 4:season * 4 + 4]]
        assert [row.edition_id for row in eligible_sources(pilot, spec=spec)] == expected
        assert spec.direct_entry_event_ids == (expected[1],)
        ordered.extend((*expected, spec.edition_id))
    assert [s.edition_id for s in pilot.schedule_sources()] == ordered
    return doc.source_fingerprint, ordered


def _record(path, value):
    with path.open("x", encoding="utf-8") as file:
        json.dump(value, file, sort_keys=True)


def _start(directory, request, size, *, source=SOURCE, opening_wc=False):
    digest, order = preflight(request, opening_wc=opening_wc)
    assert digest == source
    career = _create(directory, request, players=size)
    _record(directory / "opening.json", career.opening)
    with career.serve(startup_timeout=600) as tour:
        assert not tour.view()["state"]["editions"]
        scheduled = _step(tour, "schedule")
        assert scheduled["scheduled_edition_ids"] == order[1:]
        assert scheduled["finals_reservation_fingerprints"] == {s.edition_id: s.fingerprint for s in request.finals}
        head = tour.view()["saved_head_revision_id"]
    with career.serve(startup_timeout=600) as tour:
        assert tour.view()["saved_head_revision_id"] == head
        adopted = _step(tour, "adopt-draw")
        assert adopted["original_draw_fingerprint"] == scheduled["prestart_draws"][FEATURE]
        rows = tour.view()["state"]["editions"]
        assert [row["edition"]["edition_id"] for row in rows] == order
        binding = rows[0]["canonical_binding"]
        _assert_seed_binding(request.editions[0], binding, rows[0]["draw"])
        q = _play(tour, request.editions[0].source.schedule.qualification)
        assert list(map(len, q)) == [64, 32, 16]
        tour.step("transition", "open-w2")
        saved = tour.save()
    report = {
        "matches": [m for slot in q for m in slot], "finals": {}, "ordinary_bindings": {FEATURE: binding},
        "saved_head_revision_id": saved["saved_head_revision_id"], "tour_fingerprint": saved["tour_fingerprint"],
    }
    _record(directory / "week-2.json", report)
    print("Adopted W1 Draw and saved 112 Q matches", report["saved_head_revision_id"], flush=True)
    return career, report


def _segment(career, request, report, start, end):
    # Same native Preview / Execute / Save helper as the smaller season tests.
    # Each child cold-opens the previous head and verifies the entire selection.
    output = subprocess.run(
        [sys.executable, "-m", "tests.support.ordinary_template_season_runner",
         str(career.database), career.run, career.source, career.source,
         str(start), str(end), report["saved_head_revision_id"]],
        input=request.model_dump_json(), check=True, stdout=subprocess.PIPE, text=True, timeout=14_400,
    )
    leg = json.loads(output.stdout)
    for key in ("ordinary_bindings", "finals"):
        assert set(leg[key]).isdisjoint(report[key])
        report[key].update(leg[key])
    assert set(leg["matches"]).isdisjoint(report["matches"])
    report["matches"].extend(leg["matches"])
    for key in ("saved_head_revision_id", "tour_fingerprint"):
        report[key] = leg[key]
    _record(career.database.parent / f"week-{end}.json", report)
    print("Cold segment", start, end, "cumulative matches", len(report["matches"]), flush=True)


def _check_field(inputs, index, *, opening_wc=False):
    def unique(key):
        players = inputs.get(key, [])
        assert len(set(players)) == len(players)
        return set(players)

    direct = unique("direct_main_player_ids")
    wild = unique("wild_card_player_ids")
    q = unique("qualification_player_ids")
    q_wild = unique("qualification_wild_card_player_ids")
    expected = (104, 8, 128, 8) if index or opening_wc else (112, 0, 128, 0)
    assert (len(direct), len(wild), len(q), len(q_wild)) == expected
    assert q_wild <= q and len(direct | wild | q) == 240
    main_seeds, q_seeds = unique("main_seed_player_ids"), unique("qualification_seed_player_ids")
    assert (len(main_seeds), len(q_seeds)) == (16 if index < 6 else 32, 32)
    assert main_seeds <= direct | wild and q_seeds <= q


def _check_race(view, proof, spec, feeders):
    ids = [item.source.edition_id for item in feeders]
    points = _check_finals(proof, spec, view, ids, feeder_population=240)
    admission = proof["admission"]
    ranks = admission["race"]["rows"]
    check_counted_feeders(view, spec, feeders, ranks)
    assert not admission.get("passed_over_player_ids") and not admission.get("cancelled_source_event_ids")
    champion = admission["direct_winners"][0][1]
    players = admission["selection"]["participants"]
    assert [row["seed"] for row in players] == list(range(1, 9))
    assert [row["player_id"] for row in players if row["qualification_source"] == "direct_entry"] == [champion]
    others = [row["player_id"] for row in ranks if row["player_id"] != champion]
    assert {row["player_id"] for row in players} == {champion, *others[:7]} == set(points)
    qualified = [r for r in ranks if r["player_id"] in points]
    for player, row in zip(players, qualified, strict=True):
        assert player["player_id"] == row["player_id"] and player["race_rank"] == row["rank"]
        assert player["race_points"] == row["race_points"]
        direct = player["player_id"] == champion
        assert player["direct_entry_event_ids"] == (list(spec.direct_entry_event_ids) if direct else [])
        assert player["qualification_source"] == ("direct_entry" if direct else "race")
    if spec.best_n == 2:
        earned = _feeder_points(view, ids)
        assert any(sum(earned[row["player_id"]]) > row["race_points"] for row in ranks)
    check_finals_results(spec, proof, view["edition_evidence"][spec.edition_id])
    return points


def _check_unplayed_draw(row, binding, evidence, slot):
    # Native adoption already records the source revision before Q starts.
    # Verify the exact pointer and the pending slot instead of treating
    # played_saved_head as a count of played matches.
    assert row["canonical_binding"] == binding
    source = binding["saved_revision_id"]
    assert source and row["created_saved_head"] == row["played_saved_head"] == source
    assert row["draw_command_id"] == row["created_command_id"] == binding["draw_input"]["committed_by_command_id"]
    assert row["draw"] and not row["result_confirmed"] and row["tournament_fingerprint"] is None
    assert not evidence.get("matches") and not evidence.get("results")
    assert slot["number"] == 1 and not slot["completed"] and not slot["blockers"] and not slot["conflicts"]
    assert slot["remaining"] == len(slot["matches"]) == 64
    ids, players = set(), []
    for match in slot["matches"]:
        assert not match["completed"] and match["edition_id"] == row["edition"]["edition_id"]
        ids.add(match["match_id"])
        players.extend([match["player_a_id"], match["player_b_id"]])
    assert len(ids) == 64 and len(set(players)) == 128
    assert set(players) == set(binding["draw_input"]["qualification_player_ids"])


def _check_rollover_week(observed, calendar, season):
    expected = {"calendar": calendar.to_metadata(), "season_index": season + 1, "week": 1}
    assert canonical_hash(observed) == canonical_hash(expected)


def _check_season(view, request, report, season):
    assert view["saved_head_revision_id"] == report["saved_head_revision_id"]
    assert view["tour_fingerprint"] == report["tour_fingerprint"]
    _check_rollover_week(view["state"]["week"], request.calendar, season)
    position = (season + 1) * 52
    expected, ids = defaultdict(dict), []
    ordinary = request.editions[:4 * (season + 1)]
    # A first-week Q draw can already be signed in the previous season.
    drawn = {item.source.edition_id for item in request.editions
             if item.source.schedule.qualification[0].week.ordinal <= position}
    assert set(report["ordinary_bindings"]) == drawn
    for item in request.editions[len(ordinary):]:
        eid = item.source.edition_id
        if eid in drawn:
            assert position == 52 and item.source.schedule.qualification[0].week.ordinal == position
            row, = [e for e in view["state"]["editions"] if e["edition"]["edition_id"] == eid]
            _check_unplayed_draw(row, report["ordinary_bindings"][eid],
                                 view["edition_evidence"].get(eid, {}), view["next_slot"])
    for i, item in enumerate(ordinary):
        eid = item.source.edition_id
        current = view["edition_evidence"][eid]
        inputs = report["ordinary_bindings"][eid]["draw_input"]
        assert inputs["event_id"] == eid
        _check_field(inputs, i, opening_wc=item.nominations is not None)
        check_ordinary_rounds(item, inputs, current["matches"])
        ids.extend(match["match_id"] for match in current["matches"])
        awards = _verify_awards(item, current)
        _record_active_awards(expected, awards, eid, item.source.schedule.main[-1].week.ordinal, position)
    assert len(set(ids)) == 956 * (season + 1)
    saved_finals = view["entry_portfolio"]["finals_reservations"]
    for i, spec in enumerate(request.finals[:season + 1]):
        proof = report["finals"][spec.edition_id]
        feeders = ordinary[i * 4:i * 4 + 4]
        points = _check_race(view, proof, spec, feeders)
        assert saved_finals[i]["participants"] == proof["admission"]["selection"]["participants"]
        ids.extend(proof["match_ids"])
        _record_active_awards(expected, {pid: (n, 0) for pid, n in points.items()},
                              spec.edition_id, spec.week.ordinal, position)
    assert len(ids) == len(set(ids)) == len(report["matches"]) == 971 * (season + 1)
    assert set(ids) == set(report["matches"])
    ranking = view["state"]["rankings"][-1]
    assert ranking["week"] == {"season_index": season + 1, "week": 1}
    assert ranking["policy"]["best_n"] == 5
    _check_ranked_points(ranking, expected)
    retired = {row["player_id"] for row in view["players"] if row["status"] == "retired"}
    positive = {row["player_id"] for row in ranking["rows"] if row["points"] > 0}
    assert positive == {pid for pid, scores in expected.items() if any(sum(v) for _, v in scores.values())} - retired
    return {
        "ordinal": position, "matches": len(ids), "ranking_rows": len(ranking["rows"]),
        "ranking_digest": canonical_hash(ranking), "head": report["saved_head_revision_id"],
        "tour": report["tour_fingerprint"],
    }


def _inspect(career, request, report, season, previous, *, extra_checks=None):
    with career.serve(startup_timeout=600) as tour:
        status, view = _request("GET", tour.url, timeout=3600)
        assert status == 200
    return _check_history(career, request, report, season, previous, view, extra_checks=extra_checks)


def _check_history(career, request, report, season, previous, view, *, extra_checks=None):
    result = _check_season(view, request, report, season)
    played = {item.source.edition_id: report["ordinary_bindings"][item.source.edition_id]
              for item in request.editions if item.source.schedule.main[-1].week.ordinal < result["ordinal"]}
    expected = expected_details(request, dict(report, ordinary_bindings=played), view)
    assert len(expected) == 971 * (season + 1)
    assert len(previous) == season
    rankings = {r["ordinal"]: r["ranking_digest"] for r in [*previous, result]}
    results = view["edition_evidence"]
    for i, checkpoint in enumerate([*previous, result]):
        editions = [item.source.edition_id for item in request.editions[i * 4:i * 4 + 4]]
        editions.append(request.finals[i].edition_id)
        digest = canonical_hash({eid: results[eid] for eid in editions})
        if i == season:
            result["season_digest"] = digest
        else:
            assert checkpoint["season_digest"] == digest
    reader, extra = "tests.support.atp_template_saved", {}
    if extra_checks is not None:
        reader, extra = extra_checks(view, expected, (previous or [result])[0]["head"])
    child = subprocess.run(
        [sys.executable, "-m", reader, str(career.database), career.run, career.source],
        input=json.dumps({**extra, "head": result["head"], "selection": request.model_dump_json(),
                          "bindings": report["ordinary_bindings"], "matches": expected,
                          "finals": report["finals"], "rankings": rankings}),
        check=True, stdout=subprocess.PIPE, text=True, timeout=14_400,
    )
    evidence = json.loads(child.stdout.splitlines()[-1])
    assert len(evidence) == season + 1
    assert all(row["matches"] == {"ordinary": 956, "finals": 15} for row in evidence)
    for i, checkpoint in enumerate(previous):
        assert evidence[i]["rallies"] == checkpoint["season_rallies"]
    result["season_rallies"] = evidence[season]["rallies"]
    assert all(n > 0 for n in result["season_rallies"].values())
    _record(career.database.parent / "verified.json", result)
    print("Verified", result, flush=True)
    return result


def _audit(career, final):
    output = subprocess.run(invoke("audit", career.database, *career.owner()),
                            check=True, capture_output=True, text=True, timeout=14_400)
    audit = json.loads(output.stdout)
    assert audit["anchor"] == "not-used" and audit["started_at"] == career.root
    assert audit["head"] == final["head"] and audit["steps"] == audit["revisions"] > 104
    return {key: audit[key] for key in ("anchor", "started_at", "head", "steps", "revisions")}


def exercise(directory):
    request, players = selection()
    career, report = _start(directory, request, players)
    results = []
    for season, (start, end) in enumerate(((2, 53), (53, 105))):
        _segment(career, request, report, start, end)
        dest = directory / f"after-{end - 1}"
        dest.mkdir(mode=0o700, exist_ok=False)
        career = _backup(career, dest)
        results.append(_inspect(career, request, report, season, results))
    audit = _audit(career, results[-1])
    summary = {"historical_edition_credit": 0, "source": SOURCE, "seasons": results, "root_replay": audit}
    _record(directory / "summary.json", summary)
    print("Original-root Replay", audit, flush=True)
    return summary


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for the template acceptance")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-run", type=Path, required=True, help="New directory for an isolated test career")
    target = parser.parse_args().private_run.resolve()
    if target.is_relative_to(Path(__file__).resolve().parents[2]):
        parser.error("Keep career databases outside the checkout")
    target.mkdir(mode=0o700, exist_ok=False)
    exercise(target)
