"""Cold evidence for the 138-event synthetic workload, separate from the calendar review."""
from collections import Counter, defaultdict
from itertools import combinations
import json
import subprocess
import sys

from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_gen2_concurrent_template_seats import FEATURE
from tests.api.test_gen2_ordinary_template_large_campaign import (
    _at, _main_points, _planned, _qualification_points, _record_active_awards,
)
from tests.api.test_gen2_ordinary_template_two_seasons import HORIZON
from tests.support.atp_dense_slots import expected_slots
from tests.support.atp_template_results import check_counted_feeders, check_finals_results, expected_details


def _rounds(plan, games, field, capacity, lanes):
    """First-round BYEs have no match. Later rounds consume every survivor."""
    for i, pos in enumerate(plan):
        rows = games[_planned(pos)]
        incoming = Counter(m[key] for m in rows for key in ("player_a_id", "player_b_id"))
        assert incoming and set(incoming) <= field and set(incoming.values()) == {1}
        byes = field - incoming.keys()
        assert len(byes) == (capacity - len(field) if i == 0 else 0)
        winners = set()
        for row in rows:
            assert row["rally_count"] > 0
            assert row["winner_player_id"] in (row["player_a_id"], row["player_b_id"])
            winners.add(row["winner_player_id"])
        field = byes | winners
    assert len(field) == lanes
    return field


def _ordinary(item, binding, current):
    eid = item.source.edition_id
    plan = item.source.schedule
    fmt, awards = item.components.format_template, item.components.award_template
    raw = binding["draw_input"]
    assert raw["event_id"] == eid
    entrants = [*raw["direct_main_player_ids"], *raw.get("wild_card_player_ids", [])]
    q = set(raw["qualification_player_ids"])
    direct = set(entrants)
    sections = len(fmt.qualification_sections)
    assert len(q) == len(raw["qualification_player_ids"]) == sum(fmt.qualification_sections)
    assert len(direct) == len(entrants) == fmt.main_entrants - sections and q.isdisjoint(direct)
    by_round = defaultdict(list)
    for match in current["matches"]:
        by_round[_at(match)].append(match)
    assert set(by_round) == {_planned(p) for p in (*plan.qualification, *plan.main)}
    assert len(current["matches"]) == len(direct | q) - 1
    qualified = _rounds(plan.qualification, by_round, q, sections << len(plan.qualification), sections)
    active = direct | qualified
    seats = (binding.get("main_repair") or {}).get("seats", [])
    if eid == FEATURE:
        assert len(seats) == 2
        withdrawn = {seat["withdrawn"] for seat in seats}
        replacements = {seat["replacement"] for seat in seats}
        assert len(withdrawn & direct) == len(withdrawn & qualified) == 1
        assert len(replacements) == 2 and replacements <= q - qualified
        active = (active - withdrawn) | replacements
    else:
        assert not seats
    assert len(active) == fmt.main_entrants
    champion, = _rounds(plan.main, by_round, active, fmt.main_entrants + fmt.main_byes, 1)
    main = _main_points(plan, awards, by_round)
    losses, qualifiers, winner_points = _qualification_points(plan, awards, by_round)
    assert main.keys() == active and qualifiers == qualified and losses.keys() == q - qualified
    losses.update(dict.fromkeys(qualified, winner_points))
    expected = {p: (main.get(p, 0), losses.get(p, 0)) for p in active | q}
    rows = current["results"]
    assert len(rows) == len(expected)
    assert {r["player_id"]: (r["main_points"], r["qualification_points"]) for r in rows} == expected
    return direct | q, expected, champion


def _finals(view, report, spec, feeders, winners):
    eid, season = spec.edition_id, spec.week.season_index
    proof = report["finals"][eid]
    admission = proof["admission"]
    conf = admission["configuration"]
    assert admission["reservation_fingerprint"] == spec.fingerprint and conf["finals_event_id"] == eid
    assert conf["best_n"] == spec.best_n and conf["target_season_index"] == season
    assert not admission.get("cancelled_source_event_ids") and not admission.get("passed_over_player_ids")
    race = admission["race"]
    ranks = race["rows"]
    check_counted_feeders(view, spec, feeders, ranks)
    ids = [row.source.edition_id for row in feeders]
    results = view["edition_evidence"]
    assert race["eligible_result_count"] == sum(len(results[key]["results"]) for key in ids)
    feeder, = spec.direct_entry_event_ids
    champion = winners[feeder]
    assert admission["direct_winners"] == [[feeder, champion]]
    players = admission["selection"]["participants"]
    assert [p["seed"] for p in players] == list(range(1, 9))
    others = [r["player_id"] for r in ranks if r["player_id"] != champion]
    expected = {champion, *others[:7]}
    for p, r in zip(players, (r for r in ranks if r["player_id"] in expected), strict=True):
        assert (p["player_id"], p["race_points"], p["race_rank"]) == (r["player_id"], r["race_points"], r["rank"])
        direct = p["player_id"] == champion
        assert p["direct_entry_event_ids"] == ([feeder] if direct else [])
        assert p["qualification_source"] == ("direct_entry" if direct else "race")
    public = view["entry_portfolio"]["finals_reservations"][season]
    assert public["edition_id"] == eid and public["participants"] == players and public["draw_status"] == "draw_saved"
    assert public["race"] == [{k: r[k] for k in ("rank", "player_id", "race_points")} for r in ranks]
    current = results[eid]
    check_finals_results(spec, proof, current)
    return {r["player_id"]: (r["main_points"], r["qualification_points"]) for r in current["results"]}


def _official(ranking, expected, players):
    assert ranking["policy"]["best_n"] == 15
    retired = {row["player_id"] for row in players if row["status"] == "retired"}
    positive = {r["player_id"] for r in ranking["rows"] if r["points"]}
    assert positive == {pid for pid, scores in expected.items() if any(sum(v) for _, v in scores.values())} - retired
    cut = 0
    for row in ranking["rows"]:
        scores = expected.get(row["player_id"], {})
        best = sorted(scores.items(), key=lambda x: (-sum(x[1][1]), -x[1][0], x[0]))[:15]
        actual = []
        for result in row["counted_results"]:
            end, published = result["completed_week"], result["first_publication_week"]
            ordinal = HORIZON.ordinal(end["season_index"], end["week"])
            assert HORIZON.ordinal(published["season_index"], published["week"]) == ordinal + 1
            assert result["validity_weeks"] == 52
            actual.append((result["edition_id"], (ordinal, (result["main_points"], result["qualification_points"]))))
        assert actual == best and row["points"] == sum(sum(pair) for _, (_, pair) in best)
        cut += len(scores) > 15
    return cut


def _cross_season(request, report):
    """Prove S2 W1 was entered, ranked and drawn before the S1 rollover."""
    crossings = {i.source.edition_id for i in request.editions
                 if i.source.schedule.qualification[0].week.ordinal == 52}
    assert len(crossings) == 2
    counts = report["prior_season_main_applications"]
    references = report["prior_season_refs"]
    assert counts.keys() == references.keys() == crossings
    published = set()
    for eid in crossings:
        assert eid in report["ordinary_bindings"]
        rows = counts[eid]
        assert rows.keys() == {"48"} and type(rows["48"]) is int and rows["48"] > 0
        dated = references[eid]
        assert dated.keys() == {"49", "50"}
        digest = report["draw_rankings"][eid]
        assert set(dated.values()) == {digest} and len(digest) == 64
        published.add(digest)
    assert len({c["48"] for c in counts.values()}) == 1
    assert len(published) == 1
    return {eid: report["draw_rankings"][eid] for eid in sorted(crossings)}


def _check_season(view, request, report, previous):
    position = report["week"] - 1
    assert position in (52, 104) and position == 52 * (len(previous) + 1)
    assert view["saved_head_revision_id"] == report["head"] and view["tour_fingerprint"] == report["tour_fingerprint"]
    ranking = view["state"]["rankings"][-1]
    assert ranking["week"] == {"season_index": position // 52, "week": 1}
    expected = defaultdict(dict)
    matches = set()
    played, awards, winners = {}, {}, {}
    admitted = {}
    groups = defaultdict(list)
    for item in request.editions:
        eid, plan = item.source.edition_id, item.source.schedule
        start, end = plan.qualification[0].week.ordinal, plan.main[-1].week.ordinal
        if start > position:
            continue
        binding = report["ordinary_bindings"][eid]
        raw = binding["draw_input"]
        admitted[eid] = set(raw["qualification_player_ids"] + raw["direct_main_player_ids"] + raw.get("wild_card_player_ids", []))
        groups[start].append(eid)
        if end >= position:
            # S2 W1 was drawn in S1 W52 but has no played match or award yet.
            assert start == position and position == 52
            assert not any(view["edition_evidence"].get(eid, {}).get(k) for k in ("matches", "results"))
            continue
        current = view["edition_evidence"][eid]
        field, earned, winner = _ordinary(item, binding, current)
        assert field == admitted[eid]
        played[eid] = binding
        awards[eid], winners[eid] = len(earned), winner
        _record_active_awards(expected, earned, eid, end, position)
    assert set(admitted) == set(report["ordinary_bindings"])
    for sites in groups.values():
        for left, right in combinations(sites, 2):
            assert admitted[left].isdisjoint(admitted[right])
    assert len(played) == position // 52 * 68
    assert len(report["finals"]) == position // 52
    assert len(view["entry_portfolio"]["finals_reservations"]) == position // 52
    result = {"head": report["head"], "ordinal": position, "ranking_digest": canonical_hash(ranking),
              "crossing": _cross_season(request, report),
              "ranking_rows": len(ranking["rows"]), "joint_groups": len(report["joint_decisions"])}
    for season in range(position // 52):
        feeders = [i for i in request.editions if i.source.schedule.main[-1].week.season_index == season]
        spec = request.finals[season]
        earned = _finals(view, report, spec, feeders, winners)
        _record_active_awards(expected, earned, spec.edition_id, spec.week.ordinal, position)
        sources = [i.source.edition_id for i in feeders]
        evidence = {k: view["edition_evidence"][k] for k in (*sources, spec.edition_id)}
        ids = [m["match_id"] for row in evidence.values() for m in row["matches"]]
        assert len(ids) == len(set(ids)) == 2608 and matches.isdisjoint(ids)
        matches.update(ids)
        digest = canonical_hash(evidence)
        if season < len(previous):
            assert digest == previous[season]["season_digest"]
        else:
            result.update(season_digest=digest, ordinary_awards=sum(awards[k] for k in sources))
    result["cut"] = _official(ranking, expected, view["players"])
    assert result["cut"] > 0
    assert len(report["matches"]) == len(matches) and set(report["matches"]) == matches
    result["matches"] = len(matches)
    result["joint_reviews"] = sum(len(v) for v in report["joint_decisions"].values())
    return result, played


def verify(career, request, view, report, previous):
    result, played = _check_season(view, request, report, previous)
    rankings = {r["ordinal"]: r["ranking_digest"] for r in [*previous, result]}
    details = expected_details(request, {**report, "ordinary_bindings": played}, view)
    slots = expected_slots(view["edition_evidence"], details, view["players"])
    assert len(slots) == 246 * (len(previous) + 1)
    result["global_slots"] = len(slots)
    child = subprocess.run(
        [sys.executable, "-m", "tests.support.atp_dense_saved", str(career.database), career.run, career.source],
        input=json.dumps({"head": result["head"], "selection": request.model_dump_json(),
                          "crossing": result["crossing"], "draw_rankings": report["draw_rankings"],
                          "prior_season_main_applications": report["prior_season_main_applications"],
                          "bindings": report["ordinary_bindings"], "matches": details, "slots": slots,
                          "joint_decisions": report["joint_decisions"],
                          "finals": report["finals"], "rankings": rankings}),
        check=True, stdout=subprocess.PIPE, text=True,
    )
    counts = json.loads(child.stdout.splitlines()[-1])
    assert len(counts) == len(previous) + 1
    assert all(r["matches"] == {"ordinary": 2593, "finals": 15} for r in counts)
    for i, prior in enumerate(previous):
        assert counts[i]["rallies"] == prior["season_rallies"]
    result["season_rallies"] = counts[-1]["rallies"]
    return result
