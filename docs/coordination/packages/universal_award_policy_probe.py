"""Docs-only synthetic policy probe; run from repo root with PYTHONPATH=src.
No production profiles, persistence, MatchEngine execution or rights assertions.
Prepared against buuk fa4cd02dc5227768f75b3d12d3501a40ded30a68.
"""
from copy import deepcopy
from dataclasses import dataclass
import json

from beta_engine.application.canonical_tournament_points import (
    build_knockout_player_point_awards,
)
from beta_engine.application.scheduled_knockout_results import (
    ScheduledKnockoutResult, scheduled_point_distribution,
)
from beta_engine.application.season_point_awards_service import FrozenPointAwardAuthority
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer, CalendarRankingResult, CalendarRankingWeek,
    calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.rankings.points import (
    is_valid_ranking_point, knockout_loss_point_stage, normalize_ranking_points_table,
)
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.hybrid_ranking_policy_authority import (
    TournamentHybridRankingPolicyAuthority, hybrid_phase_point_components,
)
from beta_engine.domain.tournaments.result_authority import (
    TournamentMatchResultAuthority, TournamentPlayerResultAuthority,
)

# Independent adversarial inputs; repeated IDs/revisions are NOT a version catalogue.
VECTORS = json.loads(r'''
[
  {"name":"q-4-main32","template":{"id":"synthetic:base","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":4,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3},"qualification":{"qualifier":19,"round_1_loss":0,"round_2_loss":3},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":52},"expected":{"main_stage":"round_of_32","q_stage_count":3,"validity":52}},
  {"name":"q-8-main128","template":{"id":"synthetic:large","revision":1,"kind":"knockout","ranked":true,"main_capacity":128,"q_capacity":8,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3,"round_of_64":0,"round_of_128":0},"qualification":{"qualifier":19,"round_1_loss":0,"round_2_loss":3,"round_3_loss":6},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":52},"expected":{"main_stage":"round_of_128","q_stage_count":4,"validity":52}},
  {"name":"q-single-round","template":{"id":"synthetic:q2","revision":1,"kind":"knockout","ranked":true,"main_capacity":64,"q_capacity":2,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3,"round_of_64":0},"qualification":{"qualifier":19,"round_1_loss":0},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":52},"expected":{"main_stage":"round_of_64","q_stage_count":2,"validity":52}},
  {"name":"no-q-generic","template":{"id":"synthetic:noq","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":0,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3},"qualification":{},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"generic","weeks":52},"expected":{"main_stage":"round_of_32","q_stage_count":0,"validity":52}},
  {"name":"same-shape-other-clock","template":{"id":"synthetic:base","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":4,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3},"qualification":{"qualifier":19,"round_1_loss":0,"round_2_loss":3},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":61},"expected":{"main_stage":"round_of_32","q_stage_count":3,"validity":61}},
  {"name":"fixed-validity-generic","template":{"id":"synthetic:fixed","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":0,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3},"qualification":{},"validity_mode":"fixed","fixed_validity":20,"bonus":"none","route":"generic","weeks":52},"expected":{"main_stage":"round_of_32","q_stage_count":0,"validity":20}},
  {"name":"deep-equal-early-awards","template":{"id":"synthetic:deep","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":16,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3},"qualification":{"qualifier":19,"round_1_loss":0,"round_2_loss":0,"round_3_loss":6,"round_4_loss":9},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":52},"expected":{"main_stage":"round_of_32","q_stage_count":4,"validity":52}},
  {"name":"deep-distinct-awards","template":{"id":"synthetic:deep","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":16,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3},"qualification":{"qualifier":19,"round_1_loss":0,"round_2_loss":3,"round_3_loss":6,"round_4_loss":9},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":52},"error":"Q_STAGE_COLLISION"},
  {"name":"unknown-rank-status","template":{"id":"synthetic:base","revision":1,"kind":"knockout","ranked":null,"main_capacity":32,"q_capacity":4,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3},"qualification":{"qualifier":19,"round_1_loss":0,"round_2_loss":3},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":52},"error":"DRAFT:ranked"},
  {"name":"missing-qualifier-value","template":{"id":"synthetic:base","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":4,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3},"qualification":{"round_1_loss":0,"round_2_loss":3},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":52},"error":"MISSING_Q_STAGES"},
  {"name":"zero-vs-missing-main","template":{"id":"synthetic:base","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":4,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24},"qualification":{"qualifier":19,"round_1_loss":0,"round_2_loss":3},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":52},"error":"MISSING_MAIN_STAGES"},
  {"name":"negative-points","template":{"id":"synthetic:base","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":4,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":-1},"qualification":{"qualifier":19,"round_1_loss":0,"round_2_loss":3},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":52},"error":"INVALID_POINT"},
  {"name":"boolean-points","template":{"id":"synthetic:base","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":4,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":false},"qualification":{"qualifier":19,"round_1_loss":0,"round_2_loss":3},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":52},"error":"INVALID_POINT"},
  {"name":"fractional-points","template":{"id":"synthetic:base","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":4,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3},"qualification":{"qualifier":19,"round_1_loss":0.5,"round_2_loss":3},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":52},"error":"INVALID_POINT"},
  {"name":"extra-legacy-stage","template":{"id":"synthetic:base","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":4,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3,"winner":137},"qualification":{"qualifier":19,"round_1_loss":0,"round_2_loss":3},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":52},"error":"MAIN_STAGE_SET"},
  {"name":"descending-points","template":{"id":"synthetic:base","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":4,"group_win":0,"main":{"champion":137,"finalist":400,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3},"qualification":{"qualifier":19,"round_1_loss":0,"round_2_loss":3},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":52},"error":"DESCENDING_MAIN"},
  {"name":"descending-q-points","template":{"id":"synthetic:base","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":4,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3},"qualification":{"qualifier":19,"round_1_loss":20,"round_2_loss":3},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":52},"error":"DESCENDING_Q"},
  {"name":"q-capacity-not-binary","template":{"id":"synthetic:base","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":3,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3},"qualification":{"qualifier":19,"round_1_loss":0,"round_2_loss":3},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":52},"error":"INVALID_CAPACITY"},
  {"name":"no-q-sourced-route","template":{"id":"synthetic:noq","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":0,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3},"qualification":{},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":52},"error":"SOURCED_Q_REQUIRED"},
  {"name":"historical-rank-bonus-unmapped","template":{"id":"synthetic:base","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":4,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3},"qualification":{"qualifier":19,"round_1_loss":0,"round_2_loss":3},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"opponent_rank","route":"scheduled_atp","weeks":52},"error":"BONUS_POLICY_REQUIRED"},
  {"name":"deferred-bonus-policy","template":{"id":"synthetic:base","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":4,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3},"qualification":{"qualifier":19,"round_1_loss":0,"round_2_loss":3},"validity_mode":"run_weeks","fixed_validity":null,"bonus":null,"route":"scheduled_atp","weeks":52},"error":"DRAFT:bonus"},
  {"name":"fixed-validity-sourced-route","template":{"id":"synthetic:base","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":4,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3},"qualification":{"qualifier":19,"round_1_loss":0,"round_2_loss":3},"validity_mode":"fixed","fixed_validity":20,"bonus":"none","route":"scheduled_atp","weeks":52},"error":"SOURCED_VALIDITY_W"},
  {"name":"hybrid-four-advancers","template":{"id":"synthetic:hybrid","revision":1,"kind":"groups_knockout","ranked":true,"main_capacity":4,"q_capacity":0,"group_win":13,"main":{"champion":137,"finalist":87,"semifinal":66},"qualification":{},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"native_group","weeks":52},"expected":{"main_stage":"semifinal","q_stage_count":0,"validity":52}},
  {"name":"pure-groups","template":{"id":"synthetic:group","revision":1,"kind":"groups","ranked":true,"main_capacity":0,"q_capacity":0,"group_win":13,"main":{},"qualification":{},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"native_group","weeks":52},"expected":{"main_stage":null,"q_stage_count":0,"validity":52}},
  {"name":"unranked-hybrid","template":{"id":"synthetic:unranked","revision":1,"kind":"groups_knockout","ranked":false,"main_capacity":4,"q_capacity":0,"group_win":0,"main":{},"qualification":{},"validity_mode":"not_applicable","fixed_validity":null,"bonus":"none","route":"native_group","weeks":52},"expected":{"main_stage":null,"q_stage_count":0,"validity":null}},
  {"name":"unranked-points-forbidden","template":{"id":"synthetic:unranked","revision":1,"kind":"groups_knockout","ranked":false,"main_capacity":4,"q_capacity":0,"group_win":1,"main":{},"qualification":{},"validity_mode":"not_applicable","fixed_validity":null,"bonus":"none","route":"native_group","weeks":52},"error":"UNRANKED_AWARDS"},
  {"name":"unranked-main-points-forbidden","template":{"id":"synthetic:unranked","revision":1,"kind":"groups_knockout","ranked":false,"main_capacity":4,"q_capacity":0,"group_win":0,"main":{"champion":1},"qualification":{},"validity_mode":"not_applicable","fixed_validity":null,"bonus":"none","route":"native_group","weeks":52},"error":"UNRANKED_AWARDS"},
  {"name":"pure-group-knockout-awards","template":{"id":"synthetic:group","revision":1,"kind":"groups","ranked":true,"main_capacity":0,"q_capacity":0,"group_win":13,"main":{"champion":10},"qualification":{},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"native_group","weeks":52},"error":"MAIN_STAGE_SET"},
  {"name":"group-q-awards","template":{"id":"synthetic:hybrid","revision":1,"kind":"groups_knockout","ranked":true,"main_capacity":4,"q_capacity":0,"group_win":13,"main":{"champion":137,"finalist":87,"semifinal":66},"qualification":{"qualifier":10},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"native_group","weeks":52},"error":"GROUP_Q_UNSUPPORTED"},
  {"name":"deferred-group-win","template":{"id":"synthetic:hybrid","revision":1,"kind":"groups_knockout","ranked":true,"main_capacity":4,"q_capacity":0,"group_win":null,"main":{"champion":137,"finalist":87,"semifinal":66},"qualification":{},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"native_group","weeks":52},"error":"DRAFT:group_win"},
  {"name":"invalid-validity","template":{"id":"synthetic:base","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":4,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":3},"qualification":{"qualifier":19,"round_1_loss":0,"round_2_loss":3},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":0},"error":"INVALID_CLOCK"},
  {"name":"true-zero-authored-vs-null","template":{"id":"synthetic:base","revision":1,"kind":"knockout","ranked":true,"main_capacity":32,"q_capacity":4,"group_win":0,"main":{"champion":137,"finalist":87,"semifinal":66,"quarterfinal":45,"round_of_16":24,"round_of_32":null},"qualification":{"qualifier":19,"round_1_loss":0,"round_2_loss":3},"validity_mode":"run_weeks","fixed_validity":null,"bonus":"none","route":"scheduled_atp","weeks":52},"error":"DRAFT:main.round_of_32"}
]
''')


class Blocked(ValueError):
    pass


@dataclass(frozen=True)
class SyntheticProfileGeometry:
    """Only the tiny interface consumed by scheduled_point_distribution."""
    main_points: dict
    qualification_points: dict
    q_capacity: int

    def geometry(self):
        return {"qualification_sections": [{"bracket_capacity": self.q_capacity}]}


@dataclass(frozen=True)
class AwardShape:
    main_stage: str | None
    q_stage_count: int
    validity: int | None
    table: tuple[tuple[str, int], ...]
    group_win: int
    template_fingerprint: str
    production_ready: bool = False


def capacity(x):
    return type(x) is int and 2 <= x <= 128 and x & (x - 1) == 0


def compile_shape(d):
    # Fail closed before any model can coerce a bool/float into an integer.
    for k in ("ranked", "bonus", "group_win"):
        if d[k] is None:
            raise Blocked("DRAFT:" + k)
    if type(d["ranked"]) is not bool:
        raise Blocked("INVALID_RANK_STATUS")
    if d["bonus"] != "none":
        raise Blocked("BONUS_POLICY_REQUIRED")
    if not is_valid_ranking_point(d["group_win"]):
        raise Blocked("INVALID_POINT")
    if type(d["weeks"]) is not int or d["weeks"] < 1:
        raise Blocked("INVALID_CLOCK")
    kind, m, q = d["kind"], d["main_capacity"], d["q_capacity"]
    if kind not in ("knockout", "groups", "groups_knockout"):
        raise Blocked("UNKNOWN_KIND")
    if (m != 0 if kind == "groups" else not capacity(m)) or (q != 0 and not capacity(q)):
        raise Blocked("INVALID_CAPACITY")
    if kind != "knockout" and (q or d["qualification"]):
        raise Blocked("GROUP_Q_UNSUPPORTED")
    if kind == "knockout" and d["group_win"]:
        raise Blocked("KNOCKOUT_GROUP_AWARDS")
    route = d["route"]
    if route == "scheduled_atp" and (kind != "knockout" or not q):
        raise Blocked("SOURCED_Q_REQUIRED")
    if route not in ("scheduled_atp", "generic", "native_group") or (
        route == "native_group" and kind == "knockout"
    ):
        raise Blocked("UNKNOWN_ROUTE")
    # Test-only identity: exclude Run clock and execution route from rule content.
    fingerprint = canonical_hash({k: v for k, v in d.items() if k not in ("weeks", "route")})
    if not d["ranked"]:
        if d["group_win"] or d["main"] or d["qualification"]:
            raise Blocked("UNRANKED_AWARDS")
        if d["validity_mode"] != "not_applicable" or d["fixed_validity"] is not None:
            raise Blocked("INVALID_CLOCK")
        return AwardShape(None, 0, None, (), 0, fingerprint)
    if route == "scheduled_atp" and d["validity_mode"] != "run_weeks":
        raise Blocked("SOURCED_VALIDITY_W")
    if d["validity_mode"] == "run_weeks" and d["fixed_validity"] is None:
        validity = d["weeks"]
    elif d["validity_mode"] == "fixed" and type(d["fixed_validity"]) is int and d["fixed_validity"] > 0:
        validity = d["fixed_validity"]
    else:
        raise Blocked("INVALID_CLOCK")
    rounds = m.bit_length() - 1 if m else 0
    main_stages = ["champion"] + [
        knockout_loss_point_stage(draw_type="main", round_number=i, final_round=rounds)
        for i in range(rounds, 0, -1)
    ] if rounds else []
    q_rounds = q.bit_length() - 1 if q else 0
    q_stages = ["qualifier"] + [
        f"round_{i}_loss" for i in range(q_rounds, 0, -1)
    ] if q else []

    def validate_table(table, stages, prefix):
        if set(table) - set(stages):
            raise Blocked(prefix + "_STAGE_SET")
        if set(stages) - set(table):
            raise Blocked("MISSING_" + prefix + "_STAGES")
        for stage in stages:
            value = table[stage]
            if value is None:
                raise Blocked("DRAFT:" + ("main." if prefix == "MAIN" else "qualification.") + stage)
            if not is_valid_ranking_point(value):
                raise Blocked("INVALID_POINT")
        if any(table[a] < table[b] for a, b in zip(stages, stages[1:])):
            raise Blocked("DESCENDING_" + prefix)

    validate_table(d["main"], main_stages, "MAIN")
    validate_table(d["qualification"], q_stages, "Q")
    main = normalize_ranking_points_table(d["main"])
    try:
        table = scheduled_point_distribution(
            SyntheticProfileGeometry(main, d["qualification"], q)
        ) if q else main
    except ValueError as exc:
        if "cannot collapse" in str(exc):
            raise Blocked("Q_STAGE_COLLISION") from exc
        raise
    table = normalize_ranking_points_table(table)
    return AwardShape(
        main_stages[-1] if main_stages else None, len(table) - len(main), validity,
        tuple(sorted(table.items())), d["group_win"], fingerprint,
    )


def check_vectors():
    passed = rejected = 0
    for v in VECTORS:
        try:
            actual = compile_shape(v["template"])
        except Blocked as exc:
            assert str(exc) == v.get("error"), (v["name"], str(exc))
            rejected += 1
        else:
            assert "error" not in v, v["name"]
            assert all(getattr(actual, k) == val for k, val in v["expected"].items()), v["name"]
            assert not actual.production_ready
            passed += 1
    assert (passed, rejected) == (10, 22)
    print(f"Policy vectors: {passed} accepted, {rejected} correctly blocked")


def check_binding_and_groups():
    data = deepcopy(VECTORS[0]["template"])
    original = compile_shape(data)
    before = original.table
    data["main"]["champion"] += 1
    changed = compile_shape(data)
    assert original.table == before and changed.table != before
    assert changed.template_fingerprint != original.template_fingerprint
    other = compile_shape(next(v["template"] for v in VECTORS if v["name"] == "same-shape-other-clock"))
    assert other.table == original.table and other.validity != original.validity
    assert other.template_fingerprint == original.template_fingerprint
    h = compile_shape(next(v["template"] for v in VECTORS if v["name"] == "hybrid-four-advancers"))
    policy = TournamentHybridRankingPolicyAuthority(
        run_id="synthetic", branch_id="synthetic", event_id="synthetic-hybrid",
        configured_by_command_id="synthetic-only", played_group_win_points=h.group_win,
        knockout_stage_points=h.table,
    )
    parts = hybrid_phase_point_components(policy=policy, played_group_wins=3, knockout_reached_stage="champion")
    assert [p.points_awarded for p in parts] == [39, 137]
    assert sum(p.points_awarded for p in parts) == 176
    parts = hybrid_phase_point_components(policy=policy, played_group_wins=2, knockout_reached_stage=None)
    assert [p.points_awarded for p in parts] == [26]
    print("Binding identity, clock and real hybrid composition: PASS")


def check_awards_and_clock():
    d = deepcopy(VECTORS[0]["template"])
    d.update(main_capacity=4, q_capacity=2,
             main={"champion": 137, "finalist": 87, "semifinal": 66},
             qualification={"qualifier": 19, "round_1_loss": 7})
    shape = compile_shape(d)
    clock = RunCalendar(52, 1, 2024, 2)
    def player(pid, stage, draw, **kw):
        return TournamentPlayerResultAuthority(player_id=pid, reached_stage=stage, draw_type=draw, **kw)
    def match(mid, draw, round_no, pos, winner, loser, score="3-0"):
        return TournamentMatchResultAuthority(
            match_id=mid, draw_type=draw, round_number=round_no, bracket_position=pos,
            winner_player_id=winner, loser_player_id=loser, scoreline=score,
        )
    result = ScheduledKnockoutResult(
        run_id="synthetic", branch_id="synthetic", event_id="synthetic-award",
        completed_week=clock.position_at_ordinal(5),
        source_plan_fingerprint=canonical_hash({"fixture": "synthetic-only"}),
        champion_player_id="A", finalist_player_id="QW", qualification_winner_ids=("QW",),
        players=(player("A", "champion", "main", wins=2),
                 player("QW", "finalist", "both", qualifier=True, wins=2, losses=1),
                 player("LL", "semifinal", "both", qualifier=True, losses=2),
                 player("B", "semifinal", "main", losses=1)),
        matches=(match("q", "qualification", 1, 1, "QW", "LL"),
                 match("s1", "main", 1, 1, "A", "LL"),
                 match("s2", "main", 1, 2, "QW", "B"),
                 match("f", "main", 2, 1, "A", "QW")),
    )
    def awards(r):
        return {a.player_id: a for a in build_knockout_player_point_awards(
            result=r, point_authority=FrozenPointAwardAuthority(
                ranking_status="ranked", point_distribution=dict(shape.table),
                point_distribution_source="synthetic.documentation.probe"),
            seed=19,
        )}
    by_id = awards(result)
    assert {k: a.ranking_points_awarded for k, a in by_id.items()} == {"A":137,"QW":106,"LL":73,"B":66}
    assert by_id["QW"].qualification_points_awarded == 19
    assert by_id["LL"].qualification_points_awarded == 7
    # BYE alone does not unlock higher Q points; W/O does, but is no competitive win.
    for score, expected, extra_players, extra_kw in (
        ("BYE", 94, (), {"byes_received": 1}),
        ("W/O", 106, (player("QL", "qualification_final", "qualification",
                            retired_or_walkover_loss=True),), {"walkovers_received": 1}),
    ):
        q_loser = "QL" if score == "W/O" else None
        variant = ScheduledKnockoutResult(
            run_id=result.run_id, branch_id=result.branch_id, event_id="synthetic-" + score,
            completed_week=result.completed_week, source_plan_fingerprint=result.source_plan_fingerprint,
            champion_player_id="A", finalist_player_id="QW", qualification_winner_ids=("QW",),
            players=(player("A", "champion", "main", wins=1),
                     player("QW", "finalist", "both", qualifier=True, losses=1, **extra_kw)) + extra_players,
            matches=(match("q", "qualification", 1, 1, "QW", q_loser, score),
                     match("f", "main", 1, 1, "A", "QW")),
        )
        assert awards(variant)["QW"].ranking_points_awarded == expected
    # Pure rating candidate only. These rows are manually derived fixture inputs,
    # not a publication or native persisted-result provenance test.
    def week(s, w):
        return CalendarRankingWeek(season_index=s, week=w)
    rows = tuple(CalendarRankingResult(
        edition_id=result.event_id, player_id=pid, source_fingerprint=a.award_fingerprint,
        completed_week=week(0, 6), first_publication_week=week(0, 7),
        qualification_points=a.qualification_points_awarded or 0,
        main_points=a.ranking_points_awarded - (a.qualification_points_awarded or 0),
        validity_weeks=shape.validity,
    ) for pid, a in by_id.items())
    players = tuple(CalendarRankingPlayer(player_id=pid, tie_break_token=pid,
                                         tour_entry_week=week(0, 1)) for pid in by_id)
    def ranking(s, w):
        return calculate_calendar_official_ranking(
            run_id=result.run_id, branch_id=result.branch_id, run_calendar=clock,
            week=week(s,w), policy=OfficialRankingPolicy(policy_id="synthetic-best-one", best_n=1),
            players=players, results=rows,
        )
    assert sum(r.points for r in ranking(0, 7).rows) == 382
    assert sum(r.points for r in ranking(1, 6).rows) == 382
    assert sum(r.points for r in ranking(1, 7).rows) == 0
    try:
        ranking(0, 6)
    except ValueError as exc:
        assert "future leakage" in str(exc)
    else:
        raise AssertionError("Future ranking publication accepted")
    print("Real award composition, BYE/W/O and pure clock candidate: PASS")


if __name__ == "__main__":
    check_vectors()
    check_binding_and_groups()
    check_awards_and_clock()
