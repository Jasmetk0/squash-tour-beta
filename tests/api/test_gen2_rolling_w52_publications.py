"""Mixed W52 opening followed by live draws across official policy changes."""
from collections import defaultdict

import pytest

from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_concurrent_template_seats import (
    CLOCK, FEATURE, NEIGHBOUR, SHORT, _adopt, _create, _editions, _pair, _play, _published, _repair, _step,
)
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_best_n import _replay_from_root
from tests.api.test_gen2_ordinary_template_concurrent_opening import SHAPE
from tests.api.test_gen2_ordinary_template_full_fields import _check_awards
from tests.api.test_gen2_ordinary_template_l5_bulletin import _with_notice
from tests.api.test_gen2_ordinary_template_package import _inspect, _selection, _source
from tests.api.test_gen2_ordinary_template_ranking_periods import LIVE, PROPOSAL, period, timeline
from tests.api.test_gen2_phase_publications import phase_request
from tests.api.test_gen2_publication_timeline import change, plan, publication

BRIDGE = "synthetic-wave-1"
PADDED = "synthetic-wave-2"
FULL = "synthetic-wave-3"
FIRST = {FEATURE: 40, NEIGHBOUR: 60}
ROUNDS = {BRIDGE: [16, 8, 4], PADDED: [8, 4], FULL: [16, 8, 4]}


def _live(source, base):
    example = phase_request().editions[-1]
    policy = example.phase_policy.model_copy(update={"revision": 3, "lucky_loser_reference": "qualification_entry"})
    item = _selection(source, SHORT if source.edition_id == PADDED else SHAPE,
                      timing_template=example.components.timing_template,
                      format_template=base.components.format_template, award_template=base.components.award_template)
    return item.model_copy(update={"phase_policy": policy})


def _campaign():
    early, players = _pair(SHORT, 8)
    short, full = early.editions
    bridge = _selection(_source(CLOCK, SHAPE, event=BRIDGE, week=6), SHAPE,
                        format_template=full.components.format_template)
    profile = bridge.profile.model_copy(update={"result_validity_weeks": 7})
    announced = _with_notice(bridge.model_copy(update={"profile": profile}))
    padded = _live(_source(CLOCK, SHORT, event=PADDED, week=11), short)
    following = _live(_source(CLOCK, SHAPE, event=FULL, week=16), full)
    cut, expand, later = (change(CLOCK, start, n) for start, n in ((7, 1), (9, 2), (12, 3)))
    periods = timeline(period(CLOCK, -4, -1, PROPOSAL), period(CLOCK, 0, 6, LIVE),
                       period(CLOCK, 7, 8, cut.ranking), period(CLOCK, 9, 11, expand.ranking),
                       period(CLOCK, 12, 17, later.ranking))
    request = early.model_copy(update={
        "editions": (*early.editions, announced, padded, following),
        "ranking_timeline": plan(cut, expand, later), "entry_ranking": periods,
    })
    return early, request, players


@pytest.mark.pr_critical
def test_live_references_require_the_policy_at_each_publication():
    _, request, _ = _campaign()
    compile_native_template_package(request)
    # W8 supplies Q admission while W7 still supplies Main.
    for index in (2, 3, 4):
        periods = list(request.entry_ranking.periods)
        periods[index] = periods[index].model_copy(update={"policy": LIVE})
        changed = request.entry_ranking.model_copy(update={"periods": tuple(periods)})
        with pytest.raises(ValueError, match="ENTRY_RANKING_NATIVE_POLICY_UNSUPPORTED"):
            compile_native_template_package(request.model_copy(update={"entry_ranking": changed}))


def _offer_window(career, early):
    schedule = early.editions[0].source.schedule
    with career.serve() as tour:
        _adopt(tour, early, career.opening["prestart_draws"], 8)
        for _ in range(2):
            apps = _step(tour, "decide")["portfolio_result"]["applications"]
            for eid, size in FIRST.items():
                assert sum(a["edition_id"] == eid and a["status"] == "confirmed" for a in apps) == size
            assert any(a["edition_id"] == BRIDGE for a in apps)
        q = _play(tour, schedule.qualification)
        assert [len(r) for r in q] == [24, 12]
        prior = tour.view()
    return prior, q


def _repaired_opening(career, early, request):
    prior, q = _offer_window(career, early)
    saved, repair = _repair(career, request, prior)
    assert len(repair["seats"]) == 2
    proofs = [_editions(saved)[eid]["canonical_binding"] for eid in FIRST]
    return saved, q, proofs


def _opening(career, early, request):
    schedule = early.editions[0].source.schedule
    saved, q, proofs = _repaired_opening(career, early, request)
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == saved["tour_fingerprint"]
        q.extend(_play(tour, early.editions[1].source.schedule.qualification[2:]))
        assert len(q[-1]) == 4
        _next(tour, 2)
        cut, second = finish_due(tour, 2)
        assert {r["edition_id"]: r["applications"] for r in cut["portfolio_result"]["closed"]} == FIRST
        assert {a["edition_id"] for a in second["portfolio_result"]["applications"]} == {BRIDGE}
        main = _play(tour, schedule.main)
        assert [len(r) for r in main] == [28, 16, 8, 4, 2]
        for eid in reversed(FIRST):
            _confirm(tour, eid)
        opened = _next(tour, 3)
    _published(opened, proofs, q, main, SHORT)
    return opened, proofs


def _next(tour, week):
    tour.step("transition", f"enter-w{week}")
    return tour.save()


def _confirm(tour, eid):
    tour.step("confirm-result", f"confirm-{eid}", edition_id=eid)
    tour.save()


def _publish_next(tour, snapshots, week):
    assert week not in snapshots
    saved = _next(tour, week)
    snapshots[week] = _ranking(saved, week)
    return saved


def _through_qualification(tour, start, item, play, snapshots):
    eid = item.source.edition_id
    if start > play-1 or (item.phase_policy and start > play-3):
        raise ValueError("Missing W52 draw or phase cutoff week")
    for week in range(start, play-1):
        receipts = finish_due(tour, week)
        if week == play-3 and item.phase_policy:
            assert any(eid in r.get("phase_entry_cutoffs", {}) for r in receipts)
        _publish_next(tour, snapshots, week+1)

    finish_due(tour, play-1)
    proof = _editions(tour.view())[eid]["canonical_binding"]
    assert proof["draw_input"]["event_id"] == eid
    _publish_next(tour, snapshots, play)
    finish_due(tour, play)
    q = _play(tour, item.source.schedule.qualification)
    assert [len(r) for r in q] == ROUNDS[eid]
    return proof, q, _publish_next(tour, snapshots, play+1)


def _check_match_evidence(current, q, main):
    reported = [match_id for group in q + main for match_id in group]
    assert len(set(reported)) == len(reported) == len(current["matches"])
    assert {m["match_id"] for m in current["matches"]} == set(reported)
    assert all(type(m["rally_count"]) is int and m["rally_count"] > 0 for m in current["matches"])
    assert len(current["results"]) == len({row["player_id"] for row in current["results"]})


def _advance(career, start, item, prior, snapshots):
    eid = item.source.edition_id
    schedule = item.source.schedule
    play = schedule.qualification[0].week.week
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == prior["tour_fingerprint"]
        proof, q, mid = _through_qualification(tour, start, item, play, snapshots)
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == mid["tour_fingerprint"]
        finish_due(tour, play+1)
        main = _play(tour, schedule.main)
        assert [len(r) for r in main] == [12 if eid == PADDED else 16, 8, 4, 2, 1]
        _confirm(tour, eid)
        final = _publish_next(tour, snapshots, play+2)
    current = final["edition_evidence"][eid]
    _check_match_evidence(current, q, main)
    _check_awards(proof, q, main, current["matches"], current["results"])
    for previous, evidence in prior["edition_evidence"].items():
        assert final["edition_evidence"][previous] == evidence
    print("Published", eid, play+2, len(current["matches"]), flush=True)
    return final, proof


def _eligible_points(view, week):
    # First publication and validity are independent of the current Best N limit.
    by_player = defaultdict(list)
    periods = ((FEATURE, 3, 52), (NEIGHBOUR, 3, 52), (BRIDGE, 8, 7), (PADDED, 13, 52), (FULL, 18, 52))
    for eid, at, validity in periods:
        if not at <= week < at + validity:
            continue
        for row in view["edition_evidence"][eid]["results"]:
            points = row["main_points"] + row["qualification_points"]
            by_player[row["player_id"]].append((points, at, eid, validity))
    return by_player


def _ranking(view, week):
    limit = 15 if week < 8 else 1 if week < 10 else 2 if week < 13 else 3
    table = publication(view, limit)
    assert table["week"]["week"] == week
    assert table["week"]["season_index"] == 0
    assert len(table["rows"]) == len({r["player_id"] for r in table["rows"]})
    by_player = _eligible_points(view, week)
    retired = {p["player_id"] for p in view["players"] if p["status"] == "retired"}
    assert {r["player_id"] for r in table["rows"] if r["points"]} == by_player.keys()-retired
    for row in table["rows"]:
        expected = sorted(by_player[row["player_id"]], key=lambda v: (-v[0], -v[1], v[2]))[:limit]
        assert row["points"] == sum(x[0] for x in expected)
        assert [(r["main_points"] + r["qualification_points"], r["first_publication_week"]["week"],
                 r["edition_id"], r["validity_weeks"]) for r in row["counted_results"]] == expected
    return table


def _counts(table):
    return {r["player_id"]: {x["edition_id"] for x in r["counted_results"]} for r in table["rows"]}


@pytest.mark.pr_critical
@pytest.mark.parametrize("defect", ["receipt", "saved", "rally", "result"])
def test_w52_evidence_preserves_multiplicity_and_rallies(defect):
    q, main = [["q"]], [["m"]]
    matches = [dict(match_id=mid, rally_count=3) for mid in ("q", "m")]
    results = [dict(player_id="a"), dict(player_id="b")]
    current = dict(matches=matches, results=results)
    _check_match_evidence(current, q, main)
    if defect == "receipt":
        main[0].append("q")
    elif defect == "saved":
        matches.append(matches[0])
    elif defect == "rally":
        matches[0]["rally_count"] = True
    else:
        results.append(results[0])
    with pytest.raises(AssertionError):
        _check_match_evidence(current, q, main)


@pytest.mark.pr_critical
def test_w52_snapshots_reject_duplicate_players_or_wrong_season():
    row = dict(player_id="p", points=0, counted_results=[])
    snapshot = dict(policy=dict(best_n=15), week=dict(season_index=0, week=3), rows=[row])
    empty = dict(results=[])
    view = dict(state=dict(rankings=[snapshot]), players=[], edition_evidence={eid: empty for eid in FIRST})
    assert _ranking(view, 3) is snapshot
    snapshot["rows"].append(row)
    with pytest.raises(AssertionError):
        _ranking(view, 3)
    snapshot["rows"].pop()
    snapshot["week"]["season_index"] = 1
    with pytest.raises(AssertionError):
        _ranking(view, 3)


@pytest.mark.smoke
def test_rolling_w52_rankings(tmp_path):
    early, request, players = _campaign()
    career = _create(tmp_path, request, players=players, entry_result="entry_portfolio_result.v2")
    current, proofs = _opening(career, early, request)
    snapshots = {3: _ranking(current, 3)}
    for start, item in zip((3, 8, 13), request.editions[2:], strict=True):
        current, binding = _advance(career, start, item, current, snapshots)
        proofs.append(binding)
    assert list(snapshots) == list(range(3, 19))
    small, large = _counts(snapshots[8]), _counts(snapshots[10])
    recovered = [pid for pid, ids in large.items() if len(ids) == 2 and len(small[pid]) == 1]
    assert recovered
    assert any(BRIDGE in ids for ids in _counts(snapshots[14]).values())
    assert all(BRIDGE not in ids for ids in _counts(snapshots[15]).values())
    evidence = current["edition_evidence"]
    matches = [m for event in evidence.values() for m in event["matches"]]
    assert len(matches) == len({m["match_id"] for m in matches}) == 255
    print("W18", len(matches), "matches", sum(m["rally_count"] for m in matches),
          "rallies, recovered", len(recovered), flush=True)
    _replay_from_root(career, current)
    policies = [PROPOSAL, PROPOSAL, LIVE, LIVE, change(CLOCK, 9, 2).ranking]
    expected = {b["draw_input"]["event_id"]: p.model_dump(mode="json") for b, p in zip(proofs, policies, strict=True)}
    _inspect(career, career.source, request, current, *proofs, expected_entry_policies=expected)
