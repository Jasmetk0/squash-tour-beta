"""Exact replay, fingerprint, and tamper-rejection parity tests for sporting & ranking optimizations."""

from __future__ import annotations

import hashlib
import json

import pytest
from pydantic import ValidationError

from beta_engine.domain.players.attribute_catalog import (
    ATTRIBUTE_TO_GROUP,
    CANONICAL_PLAYER_ATTRIBUTES,
)
from beta_engine.domain.players.sporting import (
    CompetitiveMatchCount,
    CompletedWeekSportingContext,
    DevelopmentTiming,
    PlayerDevelopmentPolicy,
    PlayerSportingRecord,
    PlayerSportingWeekState,
    _roll,
    between_week_state_update,
    weekly_player_development_update,
)
from beta_engine.domain.rankings.official import (
    DisciplinaryZero,
    OfficialRankingPlayer,
    OfficialRankingPolicy,
    OfficialRankingResult,
    OfficialRankingSnapshot,
    RankingWeek,
    calculate_official_ranking,
    load_official_ranking_snapshot,
    ranking_order_key,
)

pytestmark = pytest.mark.pr_critical

TIMINGS: tuple[DevelopmentTiming, ...] = ("Early Bloomer", "Standard", "Late Bloomer")


def _ref_fingerprint(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _ref_roll(*parts: object, modulus: int) -> int:
    value = "|".join(str(part) for part in parts)
    return (
        int.from_bytes(hashlib.blake2b(value.encode(), digest_size=8).digest(), "big")
        % modulus
    )


def _ref_weekly_dev(
    predecessor: PlayerSportingWeekState,
    *,
    target: RankingWeek,
    player_ages: dict[str, int],
    context: CompletedWeekSportingContext,
) -> PlayerSportingWeekState:
    pred_fp = _ref_fingerprint(predecessor.model_dump(mode="json"))
    ctx_fp = _ref_fingerprint(context.model_dump(mode="json"))
    policy = predecessor.effective_development_policy
    developed = []
    for player in sorted(predecessor.players, key=lambda item: item.player_id):
        shifted_age = player_ages[player.player_id] - policy.timing_shift(player.development_timing)
        values = {}
        for attribute in CANONICAL_PLAYER_ATTRIBUTES:
            group = ATTRIBUTE_TO_GROUP[attribute]
            decline_age = policy.physical_decline_age if group in {"Physical", "Move"} else policy.other_decline_age
            direction = 1 if shifted_age <= policy.growth_end_age else (-1 if shifted_age >= decline_age else 0)
            form_adj = (player.current_form - player.long_term_form_norm) * policy.form_influence_basis_points
            threshold = max(0, policy.weekly_change_basis_points + form_adj)
            roll = _ref_roll(
                predecessor.run_id,
                predecessor.branch_id,
                pred_fp,
                predecessor.week.ordinal,
                policy.policy_id,
                ctx_fp,
                player.player_id,
                attribute,
                modulus=10000,
            )
            delta = direction if roll < threshold else 0
            values[attribute] = min(200, max(0, player.attribute_value(attribute) + delta))
        developed.append(player.model_copy(update={"attributes": tuple(values.items())}))
    return PlayerSportingWeekState(
        run_id=predecessor.run_id,
        branch_id=predecessor.branch_id,
        week=target,
        players=tuple(developed),
        effective_development_policy=policy,
        applied_development_policy_id=policy.policy_id,
        applied_development_policy_fingerprint=_ref_fingerprint(policy.model_dump(mode="json")),
        completed_context_fingerprint=ctx_fp,
        source_initial_world_fingerprint=predecessor.source_initial_world_fingerprint,
        predecessor_fingerprint=pred_fp,
        stage_provenance="weekly_player_development_update.v1:pre-between-week",
    )


def _ref_between_week(
    developed: PlayerSportingWeekState,
    *,
    context: CompletedWeekSportingContext,
    target_policy: PlayerDevelopmentPolicy,
) -> PlayerSportingWeekState:
    policy = developed.effective_development_policy
    players = []
    for player in developed.players:
        diff = player.long_term_form_norm - player.current_form
        regression = int(diff / policy.form_regression_divisor)
        if regression == 0 and diff:
            regression = 1 if diff > 0 else -1
        played = context.match_count(player.player_id)
        sharpness = player.match_sharpness
        if played == 0:
            sharpness = max(0, sharpness - policy.inactive_sharpness_decay)
        players.append(
            player.model_copy(
                update={
                    "current_form": player.current_form + regression,
                    "match_sharpness": sharpness,
                    "long_term_fatigue": max(0, player.long_term_fatigue - policy.fatigue_recovery),
                }
            )
        )
    return developed.model_copy(
        update={
            "players": tuple(players),
            "effective_development_policy": target_policy,
            "stage_provenance": "between_week_state_update.v1:post-regression-recovery;health-unsupported",
        }
    )


def _ref_active_zeros(
    players: tuple[OfficialRankingPlayer, ...],
    zeros: tuple[DisciplinaryZero, ...],
    week: RankingWeek,
) -> dict[str, tuple[DisciplinaryZero, ...]]:
    grouped: dict[str, list[DisciplinaryZero]] = {p.player_id: [] for p in players}
    for zero in zeros:
        if zero.active_at(week):
            grouped[zero.player_id].append(zero)
    return {
        pid: tuple(sorted(items, key=lambda z: z.zero_id))
        for pid, items in grouped.items()
    }


def _ref_eligible_results(
    players: tuple[OfficialRankingPlayer, ...],
    results: tuple[OfficialRankingResult, ...],
    week: RankingWeek,
) -> dict[str, list[OfficialRankingResult]]:
    by_player: dict[str, list[OfficialRankingResult]] = {p.player_id: [] for p in players}
    for res in results:
        assert res.first_publication_week is not None
        age = week.ordinal - res.first_publication_week.ordinal
        if res.ranked and 0 <= age < res.validity_weeks:
            by_player[res.player_id].append(res)
    return by_player


def _ref_candidates(
    players: tuple[OfficialRankingPlayer, ...],
    by_player: dict[str, list[OfficialRankingResult]],
    active_zeros: dict[str, tuple[DisciplinaryZero, ...]],
    context: tuple[RankingWeek, OfficialRankingPolicy, dict[str, int]],
) -> list[tuple[object, str, int, tuple[OfficialRankingResult, ...]]]:
    week, policy, prev_ranks = context
    candidates = []
    for player in players:
        if player.retired or player.tour_entry_week.ordinal >= week.ordinal:
            continue
        limit = max(0, policy.best_n - len(active_zeros[player.player_id]))
        ordered = sorted(
            by_player[player.player_id],
            key=lambda r: (-r.points, -r.completed_week.ordinal, r.edition_id),
        )
        counted = tuple(ordered[:limit])
        key = ranking_order_key(player, counted, prev_ranks, policy.best_n)
        candidates.append((key, player.player_id, sum(r.points for r in counted), counted))
    candidates.sort(key=lambda item: item[0])
    return candidates


def _ref_input_payload(
    players: tuple[OfficialRankingPlayer, ...],
    results: tuple[OfficialRankingResult, ...],
    disciplinary_zeros: tuple[DisciplinaryZero, ...],
) -> dict[str, object]:
    payload: dict[str, object] = {
        "players": [p.model_dump(mode="json") for p in sorted(players, key=lambda p: p.player_id)],
        "results": [
            r.model_dump(mode="json")
            for r in sorted(results, key=lambda r: (r.edition_id, r.player_id))
        ],
    }
    if disciplinary_zeros:
        payload["disciplinary_zeros"] = [
            z.model_dump(mode="json") for z in sorted(disciplinary_zeros, key=lambda z: z.zero_id)
        ]
    return payload


def _ref_ranking(
    *,
    run_id: str,
    branch_id: str,
    week: RankingWeek,
    policy: OfficialRankingPolicy,
    players: tuple[OfficialRankingPlayer, ...],
    results: tuple[OfficialRankingResult, ...],
    previous: OfficialRankingSnapshot | None = None,
    disciplinary_zeros: tuple[DisciplinaryZero, ...] = (),
) -> OfficialRankingSnapshot:
    prev_ranks = {row.player_id: row.rank for row in previous.rows} if previous else {}
    active_zeros = _ref_active_zeros(players, disciplinary_zeros, week)
    by_player = _ref_eligible_results(players, results, week)
    candidates = _ref_candidates(players, by_player, active_zeros, (week, policy, prev_ranks))
    input_payload = _ref_input_payload(players, results, disciplinary_zeros)
    rows = tuple(
        {
            "rank": i,
            "player_id": pid,
            "points": points,
            "counted_results": counted,
            "disciplinary_zeros": active_zeros[pid],
        }
        for i, (_, pid, points, counted) in enumerate(candidates, start=1)
    )
    prev_fp = _ref_fingerprint(previous.model_dump(mode="json")) if previous else None
    return OfficialRankingSnapshot(
        run_id=run_id,
        branch_id=branch_id,
        week=week,
        policy=policy,
        previous_fingerprint=prev_fp,
        input_fingerprint=_ref_fingerprint(input_payload),
        rows=rows,
    )


def _week(n: int) -> RankingWeek:
    idx = n - 1
    return RankingWeek(season_index=idx // 61, week=(idx % 61) + 1)


def _sporting_record(
    pid: str,
    *,
    timing: DevelopmentTiming,
    attr_value: int,
    form: int,
    norm: int,
    sharpness: int = 80,
    fatigue: int = 12,
) -> PlayerSportingRecord:
    return PlayerSportingRecord(
        player_id=pid,
        attributes=tuple((name, attr_value) for name in CANONICAL_PLAYER_ATTRIBUTES),
        potential_ovr=150,
        potential_identity=f"pot:{pid}",
        potential_provenance="parity-test",
        development_timing=timing,
        current_form=form,
        long_term_form_norm=norm,
        match_sharpness=sharpness,
        long_term_fatigue=fatigue,
    )


def test_roll_matches_prefix_hasher_including_non_ascii():
    cases = [
        ("run-1", "branch-1", "fp", 0, "pol", "ctx", "p1", "Forehand"),
        ("rún-č", "bránch-ř", "ěšč", 60, "polítika-ž", "ctx-é", "hráč-š", "Backhand"),
        ("日本", "テスト", "αβγ", 12, "δ", "ε", "玩家", "Speed"),
    ]
    for parts in cases:
        prefix = "|".join(map(str, parts[:-1])) + "|"
        h = hashlib.blake2b(prefix.encode(), digest_size=8)
        attr_h = h.copy()
        attr_h.update(str(parts[-1]).encode())
        actual = int.from_bytes(attr_h.digest(), "big") % 10000
        assert actual == _roll(*parts, modulus=10000) == _ref_roll(*parts, modulus=10000)


@pytest.mark.parametrize(
    "base_bp,form_bp",
    [
        (0, 0),
        (500, 100),
        (10000, 0),
        (0, 1000),
        (10000, 500),
    ],
)
def test_sporting_development_and_between_week_exact_parity(base_bp, form_bp):
    players = tuple(
        sorted(
            (
                _sporting_record("hráč-α", timing="Early Bloomer", attr_value=199, form=120, norm=100, sharpness=50, fatigue=5),
                _sporting_record("hráč-β", timing="Standard", attr_value=1, form=80, norm=100, sharpness=0, fatigue=0),
                _sporting_record("hráč-γ", timing="Late Bloomer", attr_value=100, form=100, norm=100, sharpness=90, fatigue=0),
                _sporting_record("p-decline-both", timing="Early Bloomer", attr_value=100, form=101, norm=100, sharpness=40, fatigue=20),
                _sporting_record("p-plateau", timing="Standard", attr_value=100, form=99, norm=100, sharpness=100, fatigue=0),
                _sporting_record("p-phys-only", timing="Standard", attr_value=100, form=130, norm=100, sharpness=70, fatigue=3),
            ),
            key=lambda p: p.player_id,
        )
    )
    ages = {
        "hráč-α": 20,
        "hráč-β": 35,
        "hráč-γ": 29,
        "p-decline-both": 32,
        "p-plateau": 29,
        "p-phys-only": 31,
    }
    policy = PlayerDevelopmentPolicy(
        policy_id="polítika-čřž-v1",
        weekly_change_basis_points=base_bp,
        form_influence_basis_points=form_bp,
        form_regression_divisor=4,
        inactive_sharpness_decay=3,
        fatigue_recovery=7,
    )
    predecessor = PlayerSportingWeekState(
        run_id="rún-čř",
        branch_id="větev-1",
        week=_week(1),
        players=players,
        effective_development_policy=policy,
        completed_context_fingerprint="boot-ěš",
        source_initial_world_fingerprint="world-žý",
        stage_provenance="init-áí",
    )
    counts = tuple(
        CompetitiveMatchCount(player_id=p.player_id, count=(0 if i % 2 == 0 else 2))
        for i, p in enumerate(players)
    )
    context = CompletedWeekSportingContext(
        run_id="rún-čř",
        branch_id="větev-1",
        completed_week=_week(1),
        competitive_match_counts=counts,
        source_fingerprints=("src-ěščř",),
        provenance="ctx-žý",
    )
    target = _week(2)
    actual_dev = weekly_player_development_update(predecessor, target=target, player_ages=ages, context=context)
    expected_dev = _ref_weekly_dev(predecessor, target=target, player_ages=ages, context=context)
    assert actual_dev == expected_dev
    assert actual_dev.fingerprint == _ref_fingerprint(expected_dev.model_dump(mode="json"))
    assert actual_dev.model_dump_json() == expected_dev.model_dump_json()

    next_policy = policy.model_copy(update={"policy_id": "další-polítika"})
    actual_post = between_week_state_update(actual_dev, context=context, target_effective_development_policy=next_policy)
    expected_post = _ref_between_week(expected_dev, context=context, target_policy=next_policy)
    assert actual_post == expected_post
    assert actual_post.fingerprint == _ref_fingerprint(expected_post.model_dump(mode="json"))
    assert actual_post.model_dump_json() == expected_post.model_dump_json()


def test_sporting_unchanged_player_and_ensure_ascii():
    unchanged = _sporting_record("hráč-š", timing="Standard", attr_value=100, form=100, norm=100, sharpness=80, fatigue=0)
    policy = PlayerDevelopmentPolicy(policy_id="žluťoučký", weekly_change_basis_points=0, form_influence_basis_points=0)
    state = PlayerSportingWeekState(
        run_id="rún-š",
        branch_id="b-ě",
        week=_week(1),
        players=(unchanged,),
        effective_development_policy=policy,
        completed_context_fingerprint="boot",
        source_initial_world_fingerprint="world",
        stage_provenance="init",
    )
    ctx = CompletedWeekSportingContext(
        run_id="rún-š",
        branch_id="b-ě",
        completed_week=_week(1),
        competitive_match_counts=(CompetitiveMatchCount(player_id="hráč-š", count=1),),
        source_fingerprints=("src-ř",),
        provenance="prov-č",
    )
    dev = weekly_player_development_update(state, target=_week(2), player_ages={"hráč-š": 29}, context=ctx)
    post = between_week_state_update(dev, context=ctx, target_effective_development_policy=policy)
    assert dev.fingerprint == _ref_fingerprint(dev.model_dump(mode="json"))
    assert ctx.fingerprint == _ref_fingerprint(ctx.model_dump(mode="json"))
    assert post.fingerprint == _ref_fingerprint(post.model_dump(mode="json"))
    assert post.players[0] == unchanged


def test_official_ranking_exact_parity_with_non_ascii_and_zeros():
    players = (
        OfficialRankingPlayer(player_id="hráč-α", tie_break_token="tok-č-2", tour_entry_week=_week(1)),
        OfficialRankingPlayer(player_id="hráč-β", tie_break_token="tok-ř-1", tour_entry_week=_week(1)),
        OfficialRankingPlayer(player_id="hráč-γ", tie_break_token="tok-ž-3", tour_entry_week=_week(2)),
        OfficialRankingPlayer(player_id="hráč-ret", tie_break_token="tok-0", tour_entry_week=_week(1), retired=True),
    )
    results = (
        OfficialRankingResult(
            edition_id="turnaj-č-1",
            player_id="hráč-α",
            source_fingerprint="zdroj-ě-1",
            completed_week=_week(1),
            first_publication_week=_week(2),
            qualification_points=10,
            main_points=90,
            validity_weeks=61,
        ),
        OfficialRankingResult(
            edition_id="turnaj-č-2",
            player_id="hráč-α",
            source_fingerprint="zdroj-ě-2",
            completed_week=_week(2),
            first_publication_week=_week(3),
            main_points=50,
            terminal_status="abandoned",
        ),
        OfficialRankingResult(
            edition_id="turnaj-č-1",
            player_id="hráč-β",
            source_fingerprint="zdroj-ř-1",
            completed_week=_week(1),
            first_publication_week=_week(2),
            main_points=100,
        ),
        OfficialRankingResult(
            edition_id="turnaj-č-3",
            player_id="hráč-γ",
            source_fingerprint="zdroj-ž-1",
            completed_week=_week(2),
            first_publication_week=_week(3),
            main_points=40,
            ranked=False,
        ),
    )
    zeros = (
        DisciplinaryZero(
            zero_id="zéro-1",
            run_id="rún-č",
            branch_id="větev-ž",
            player_id="hráč-α",
            source_fingerprint="trest-ě",
            effective_week=_week(3),
            duration_weeks=2,
        ),
        DisciplinaryZero(
            zero_id="zéro-2",
            run_id="rún-č",
            branch_id="větev-ž",
            player_id="hráč-α",
            source_fingerprint="trest-ř",
            effective_week=_week(4),
            duration_weeks=1,
        ),
    )
    policy = OfficialRankingPolicy(policy_id="polítika-best-2", best_n=2)
    prev_actual = None
    prev_expected = None
    for w_num in (2, 3, 4, 5):
        actual = calculate_official_ranking(
            run_id="rún-č",
            branch_id="větev-ž",
            week=_week(w_num),
            policy=policy,
            players=players,
            results=results,
            previous=prev_actual,
            disciplinary_zeros=zeros if w_num >= 3 else (),
        )
        expected = _ref_ranking(
            run_id="rún-č",
            branch_id="větev-ž",
            week=_week(w_num),
            policy=policy,
            players=players,
            results=results,
            previous=prev_expected,
            disciplinary_zeros=zeros if w_num >= 3 else (),
        )
        assert actual == expected
        assert actual.fingerprint == _ref_fingerprint(expected.model_dump(mode="json"))
        assert actual.input_fingerprint == expected.input_fingerprint
        serialized = actual.model_dump_json()
        assert "closing_eligibility_ordinal" not in serialized
        if w_num == 2:
            assert "disciplinary_zeros" not in serialized
        loaded = load_official_ranking_snapshot(
            serialized,
            expected_fingerprint=expected.fingerprint,
            run_id="rún-č",
            branch_id="větev-ž",
            week=_week(w_num),
        )
        assert loaded == expected
        prev_actual = actual
        prev_expected = expected


def test_official_ranking_rejects_tampered_previous_and_zeros():
    p = OfficialRankingPlayer(player_id="a", tie_break_token="a", tour_entry_week=_week(1))
    r = OfficialRankingResult(
        edition_id="e1",
        player_id="a",
        source_fingerprint="sf",
        completed_week=_week(2),
        first_publication_week=_week(3),
        main_points=100,
    )
    policy = OfficialRankingPolicy(policy_id="best-15", best_n=15)
    snap = calculate_official_ranking(
        run_id="run", branch_id="branch", week=_week(3), policy=policy, players=(p,), results=(r,)
    )
    tampered_cases = [
        snap.model_copy(update={"rows": (snap.rows[0].model_copy(update={"points": 999}),)}),
        snap.model_copy(update={"rows": (snap.rows[0].model_copy(update={"rank": 2}),)}),
        snap.model_copy(update={"input_fingerprint": "not-a-hash"}),
        snap.model_copy(
            update={
                "rows": (
                    snap.rows[0].model_copy(
                        update={"counted_results": (r.model_copy(update={"main_points": -5}),)}
                    ),
                )
            }
        ),
        snap.model_copy(
            update={
                "rows": (
                    snap.rows[0].model_copy(
                        update={"counted_results": (r.model_copy(update={"first_publication_week": _week(2)}),)}
                    ),
                )
            }
        ),
        snap.model_copy(
            update={
                "rows": (
                    snap.rows[0].model_copy(
                        update={"counted_results": (r.model_copy(update={"first_publication_week": None, "closing_eligibility_ordinal": 3}),)}
                    ),
                )
            }
        ),
        snap.model_copy(update={"policy": policy.model_copy(update={"best_n": 0})}),
        snap.model_copy(update={"week": RankingWeek.model_construct(season_index=0, week=99)}),
    ]
    for bad in tampered_cases:
        with pytest.raises(ValidationError):
            calculate_official_ranking(
                run_id="run", branch_id="branch", week=_week(4), policy=policy, players=(p,), results=(r,), previous=bad
            )

    bad_zero = DisciplinaryZero(
        zero_id="z1",
        run_id="run",
        branch_id="branch",
        player_id="a",
        source_fingerprint="sf",
        effective_week=_week(3),
        duration_weeks=2,
    ).model_copy(update={"duration_weeks": 0})
    with pytest.raises(ValidationError):
        calculate_official_ranking(
            run_id="run",
            branch_id="branch",
            week=_week(4),
            policy=policy,
            players=(p,),
            results=(r,),
            disciplinary_zeros=(bad_zero,),
        )
    bad_zero_week = DisciplinaryZero(
        zero_id="z2",
        run_id="run",
        branch_id="branch",
        player_id="a",
        source_fingerprint="sf",
        effective_week=_week(3),
        duration_weeks=2,
    ).model_copy(update={"effective_week": RankingWeek.model_construct(season_index=-1, week=1)})
    with pytest.raises(ValidationError):
        calculate_official_ranking(
            run_id="run",
            branch_id="branch",
            week=_week(4),
            policy=policy,
            players=(p,),
            results=(r,),
            disciplinary_zeros=(bad_zero_week,),
        )
    bad_prev_zero = snap.model_copy(
        update={
            "rows": (
                snap.rows[0].model_copy(update={"disciplinary_zeros": (bad_zero,)}),
            )
        }
    )
    with pytest.raises(ValidationError):
        calculate_official_ranking(
            run_id="run", branch_id="branch", week=_week(4), policy=policy, players=(p,), results=(r,), previous=bad_prev_zero
        )


def test_calculate_official_ranking_rejects_lone_surrogate_in_previous():
    policy = OfficialRankingPolicy(policy_id="p1", best_n=15)
    p = OfficialRankingPlayer(player_id="a", tie_break_token="a", tour_entry_week=_week(1))
    r = OfficialRankingResult(
        edition_id="e1",
        player_id="a",
        source_fingerprint="sf",
        completed_week=_week(2),
        first_publication_week=_week(3),
        main_points=50,
    )
    snap = calculate_official_ranking(
        run_id="run", branch_id="branch", week=_week(3), policy=policy, players=(p,), results=(r,)
    )
    bad_result = r.model_copy(update={"source_fingerprint": "\ud800"})
    bad_row = snap.rows[0].model_copy(update={"counted_results": (bad_result,)})
    bad_prev = snap.model_copy(update={"rows": (bad_row,)})
    with pytest.raises(ValueError, match="surrogates|UnicodeEncodeError|serializing"):
        calculate_official_ranking(
            run_id="run", branch_id="branch", week=_week(4), policy=policy, players=(p,), results=(r,), previous=bad_prev
        )

