"""MA-15-0293. New opt-in tables distinguish played RET from W/O.

The completed scores use the existing standings fixtures. RET evidence comes
from a deterministic MatchEngine simulation, including its real rally log.
"""

import json

import pytest

from beta_engine.core import DeterministicRng
from beta_engine.domain.matches import (
    MatchContext,
    MatchEngine,
    MatchParticipantContext,
    MatchTerminationReason,
    RetirementRule,
)
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.group_standings_authority import (
    TournamentGroupStandingsAuthority,
    TournamentGroupStandingsBuilder,
    TournamentGroupStandingsUnresolvedTie,
    TournamentGroupTieResolutionDecision,
)
from beta_engine.domain.tournaments.walkover_authority import TournamentWalkoverResult
from tests.domain.test_match_engine import _player
from tests.domain.test_tournament_group_standings_authority import format_snapshot, played, schedule_four

V3 = "tournament_group_standings_authority.v3"
V4 = "tournament_group_standings_authority.v4"


def _retirement(match_id, retiring, *, best_of=3, start=2):
    a, b = match_id.split("-")
    result = MatchEngine(rng=DeterministicRng(31415)).simulate(MatchContext(
        match_id=match_id,
        best_of=best_of,
        player_a=MatchParticipantContext(player=_player(player_id=a, base=84)),
        player_b=MatchParticipantContext(player=_player(player_id=b, base=83)),
        retirement_rule=RetirementRule(enabled=True, retired_player_id=retiring, set_number=start),
    ))
    assert result.termination_reason == MatchTerminationReason.RETIREMENT
    assert result.rally_log.events and len(result.sets) == start - 1
    assert result.loser_player_id == retiring
    return result


def _direct(ab):
    return {
        "A-D": played("A-D", "A", "D", "A", (2, 0)),
        "B-C": played("B-C", "B", "C", "B", (2, 0)),
        "A-C": played("A-C", "A", "C", "C", (0, 2)),
        "B-D": played("B-D", "B", "D", "B", (2, 0)),
        "A-B": ab,
        "C-D": played("C-D", "C", "D", "D", (1, 2)),
    }


def _narrowed():
    # A and B have equal game ratios after C separates. A would win by
    # points ratio or ID order. Only the played A-B retirement puts B first.
    return {
        "A-D": played("A-D", "A", "D", "D", (0, 2), set_points=((11, 9), (11, 9))),
        "B-C": played("B-C", "B", "C", "C", (0, 2)),
        "A-C": _retirement("A-C", "C"),
        "B-D": played("B-D", "B", "D", "D", (0, 2)),
        "A-B": _retirement("A-B", "A"),
        "C-D": played("C-D", "C", "D", "D", (0, 2)),
    }


def _receipts(results, version, *, schedule=None):
    return tuple(
        TournamentGroupStandingsBuilder.receipt_from_result(
            scheduled_match=m,
            result=results[m.match_id],
            result_fingerprint=canonical_hash(results[m.match_id].model_dump(mode="json")),
            retirement_policy=True,
            **({"retirement_head_to_head": True} if version == V4 else {}),
        )
        for m in (schedule or schedule_four()).matches
    )


def _build(receipts, version, decisions=()):
    return TournamentGroupStandingsBuilder.build(
        schedule=schedule_four(),
        receipts=receipts,
        command_id="retirement-head-to-head",
        admin_tie_resolutions=decisions,
        schema_version=version,
    )


def _roundtrip(table):
    loaded = TournamentGroupStandingsAuthority.model_validate_json(table.model_dump_json())
    assert loaded == table
    assert loaded.fingerprint == table.fingerprint
    assert _build(tuple(reversed(loaded.source_results)), loaded.schema_version,
                  loaded.admin_tie_resolutions) == table


@pytest.mark.parametrize("version", [V3, V4])
def test_completed_head_to_head_and_unplayed_walkover_remain_distinct(version):
    results = _direct(played("A-B", "A", "B", "A", (2, 0)))
    table = _build(_receipts(results, version), version)
    assert [(r.player_id, r.wins, r.group_points) for r in table.groups[0].rows] == [
        ("A", 2, 8), ("B", 2, 8), ("C", 1, 5), ("D", 1, 3),
    ]
    _roundtrip(table)
    results["A-B"] = TournamentWalkoverResult(match_id="A-B", winner_player_id="A", loser_player_id="B")
    with pytest.raises(TournamentGroupStandingsUnresolvedTie) as caught:
        _build(_receipts(results, version), version)
    assert caught.value.player_ids == ("A", "B")
    assert caught.value.reason == "head_to_head_is_walkover_not_played_match"


def test_v4_retirement_counts_for_head_to_head_and_preserves_partial_score():
    match = _retirement("A-B", "B")
    original = match.model_dump_json()
    table = _build(_receipts(_direct(match), V4), V4)
    rows = table.groups[0].rows
    assert [(r.player_id, r.wins, r.group_points) for r in rows[:2]] == [("A", 2, 8), ("B", 2, 8)]
    assert [(r.games_won, r.games_lost) for r in rows[:2]] == [(2, 2), (4, 0)]
    assert [(r.points_won, r.points_lost) for r in rows[:2]] == [(32, 32), (44, 20)]
    assert all(r.played_matches == 3 and not r.walkovers_received and not r.walkovers_conceded for r in rows)
    receipt = next(r for r in table.source_results if r.match_id == "A-B")
    assert receipt.rally_count == len(match.rally_log.events) and not receipt.games
    assert match.model_dump_json() == original
    _roundtrip(table)


def test_tie_narrowed_to_two_preserves_v3_admin_order_and_rejects_stale_evidence():
    results = _narrowed()
    old = _receipts(results, V3)
    with pytest.raises(TournamentGroupStandingsUnresolvedTie) as caught:
        _build(old, V3)
    assert caught.value.player_ids == ("A", "B")
    decision = TournamentGroupTieResolutionDecision(
        case=caught.value.case, ordered_player_ids=("A", "B"), admin_reason="Historical decision",
    )
    legacy = _build(old, V3, (decision,))
    assert [r.player_id for r in legacy.groups[0].rows] == ["D", "C", "A", "B"]
    _roundtrip(legacy)
    changed = tuple(
        r.model_copy(update={"result_fingerprint": "f" * 64}) if r.match_id == "A-B" else r for r in old
    )
    with pytest.raises(TournamentGroupStandingsUnresolvedTie):
        _build(changed, V3, (decision,))

    new = _receipts(results, V4)
    table = _build(new, V4)
    assert [(r.player_id, r.wins, r.group_points, r.games_won, r.games_lost, r.points_won, r.points_lost)
            for r in table.groups[0].rows] == [
        ("D", 3, 12, 6, 0, 66, 38), ("C", 1, 4, 2, 2, 32, 32),
        ("B", 1, 4, 0, 4, 20, 44), ("A", 1, 4, 0, 2, 18, 22),
    ]
    _roundtrip(table)
    with pytest.raises(ValueError, match="does not match any current unresolved tie case"):
        _build(new, V4, (decision,))
    for receipts, version in ((old, V4), (new, V3)):
        with pytest.raises(ValueError, match="evidence differs"):
            _build(receipts, version)
    for original, version in ((legacy, V4), (table, V3)):
        body = original.model_dump(mode="json")
        body["schema_version"] = version
        with pytest.raises(ValueError, match="evidence differs"):
            TournamentGroupStandingsAuthority.model_validate_json(json.dumps(body))


def test_v4_retirement_cannot_be_inferred_before_first_rally():
    partial = played("A-B", "A", "B", "A", (1, 0), termination=MatchTerminationReason.RETIREMENT)
    assert partial.rally_log is None
    with pytest.raises(ValueError, match="requires a played rally"):
        _receipts(_direct(partial), V4)


@pytest.mark.parametrize("damage", ["missing_version", "legacy_version", "zero", "boolean", "missing_count"])
def test_v4_json_requires_explicit_played_retirement_evidence(damage):
    table = _build(_receipts(_direct(_retirement("A-B", "B")), V4), V4)
    body = json.loads(table.model_dump_json())
    receipt = next(r for r in body["source_results"] if r["match_id"] == "A-B")
    assert receipt["schema_version"] == "tournament_group_retirement_receipt.v2"
    if damage == "missing_version":
        del receipt["schema_version"]
    elif damage == "legacy_version":
        receipt["schema_version"] = "tournament_group_retirement_receipt.v1"
    elif damage == "missing_count":
        del receipt["rally_count"]
    else:
        receipt["rally_count"] = True if damage == "boolean" else 0
    with pytest.raises(ValueError):
        TournamentGroupStandingsAuthority.model_validate_json(json.dumps(body))


def test_v4_cannot_remove_a_completed_match_from_ratios_by_relabelling_it_ret():
    completed = MatchEngine(rng=DeterministicRng(31415)).simulate(MatchContext(
        match_id="A-B",
        best_of=3,
        player_a=MatchParticipantContext(player=_player(player_id="A", base=84)),
        player_b=MatchParticipantContext(player=_player(player_id="B", base=83)),
    ))
    assert max(completed.sets_won.values()) == 2
    invalid = completed.model_copy(update={
        "termination_reason": MatchTerminationReason.RETIREMENT,
        "retired_player_id": completed.loser_player_id,
    })
    with pytest.raises(ValueError, match="decisive game"):
        _receipts(_direct(invalid), V4)


def _historical_table():
    # Keep this path callable on the unmodified pre-v4 checkout as well.
    receipts = _receipts(_narrowed(), V3)
    with pytest.raises(TournamentGroupStandingsUnresolvedTie) as caught:
        _build(receipts, V3)
    decision = TournamentGroupTieResolutionDecision(
        case=caught.value.case, ordered_player_ids=("A", "B"), admin_reason="Historical decision",
    )
    return _build(receipts, V3, (decision,))


def _verify_capture(capture):
    historical = TournamentGroupStandingsAuthority.model_validate_json(capture["json"])
    assert historical.schema_version == V3
    assert [row.player_id for row in historical.groups[0].rows] == ["D", "C", "A", "B"]
    assert historical.fingerprint == capture["fingerprint"]
    assert historical.model_dump_json() == capture["json"]
    _roundtrip(historical)
    rebuilt = _historical_table()
    assert rebuilt.model_dump_json() == capture["json"]
    assert rebuilt.fingerprint == capture["fingerprint"]
    verified = _verify_recorded(historical, V3, rebuilt.source_results, rebuilt.admin_tie_resolutions)
    assert verified.model_dump_json() == capture["json"]


def test_rebuild_detects_changed_historical_order_even_with_contiguous_positions():
    original = _historical_table()
    _verify_capture({"json": original.model_dump_json(), "fingerprint": original.fingerprint})
    group, = original.groups
    d, c, a, b = group.rows
    rows = (d, c, b.model_copy(update={"position": 3}), a.model_copy(update={"position": 4}))
    altered = original.model_copy(update={"groups": (group.model_copy(update={"rows": rows}),)})
    # A self-consistent rehash alone cannot prove that the order follows the Admin decision.
    loaded = TournamentGroupStandingsAuthority.model_validate_json(altered.model_dump_json())
    assert loaded.fingerprint == altered.fingerprint != original.fingerprint
    rebuilt = _build(loaded.source_results, V3, loaded.admin_tie_resolutions)
    assert rebuilt == original and rebuilt != loaded
    with pytest.raises(ValueError, match="independent evidence"):
        _verify_recorded(altered, V3, _receipts(_narrowed(), V3), original.admin_tie_resolutions)


def _verify_recorded(table, version, receipts, decisions=()):
    return TournamentGroupStandingsBuilder.verify_recorded(
        table.model_dump_json(), schedule=schedule_four(), receipts=tuple(reversed(receipts)),
        command_id="retirement-head-to-head", admin_tie_resolutions=decisions, expected_version=version,
    )


def test_replay_preserves_the_original_admin_decision_and_rejects_a_valid_alternative():
    table = _historical_table()
    before = table.model_dump_json()
    receipts = _receipts(_narrowed(), V3)
    (decision,) = table.admin_tie_resolutions
    restored = _verify_recorded(table, V3, receipts, (decision,))
    assert restored.model_dump_json() == before and restored.fingerprint == table.fingerprint

    reversed_order = decision.model_copy(update={"ordered_player_ids": ("B", "A")})
    alternative = _build(receipts, V3, (reversed_order,))
    assert [r.player_id for r in alternative.groups[0].rows] == ["D", "C", "B", "A"]
    _roundtrip(alternative)
    with pytest.raises(ValueError, match="independent evidence"):
        _verify_recorded(alternative, V3, receipts, (decision,))
    with pytest.raises(TournamentGroupStandingsUnresolvedTie):
        _verify_recorded(table, V3, receipts)
    assert table.model_dump_json() == before


@pytest.mark.parametrize("version", [V3, V4])
def test_recorded_table_rejects_duplicate_evidence_and_coerced_position(version):
    if version == V3:
        table = _historical_table()
        receipts = _receipts(_narrowed(), V3)
    else:
        receipts = _receipts(_direct(_retirement("A-B", "B")), V4)
        table = _build(receipts, V4)

    def verify(raw):
        return TournamentGroupStandingsBuilder.verify_recorded(
            raw, schedule=schedule_four(), receipts=receipts,
            command_id="retirement-head-to-head", admin_tie_resolutions=table.admin_tie_resolutions,
            expected_version=version,
        )

    data = table.model_dump(mode="json")
    raw = json.dumps(data, sort_keys=True, indent=2)
    assert verify(raw.encode()) == table
    # An ordinary last-key-wins parse discards each of these conflicting facts.
    fields = {"schema_version": V4 if version == V3 else V3, "position": 2,
              "result_fingerprint": "0" * 64}
    if version == V3:
        fields["ordered_player_ids"] = ["B", "A"]
    else:
        fields["rally_count"] = 0
    for key, earlier in fields.items():
        marker = json.dumps(key) + ":"
        damaged = raw.replace(marker, marker + json.dumps(earlier) + "," + marker, 1)
        assert damaged != raw and json.loads(damaged) == data
        with pytest.raises(ValueError, match="Duplicate field"):
            verify(damaged)
    data["groups"][0]["rows"][0]["position"] = True
    with pytest.raises(ValueError):
        verify(json.dumps(data))
    assert verify(raw).fingerprint == table.fingerprint


def test_replay_checks_v4_rally_count_against_independent_receipts():
    receipts = _receipts(_direct(_retirement("A-B", "B")), V4)
    table = _build(receipts, V4)
    assert _verify_recorded(table, V4, receipts) == table
    changed = tuple(
        r.model_copy(update={"rally_count": r.rally_count + 1}) if r.match_id == "A-B" else r
        for r in receipts
    )
    altered = _build(changed, V4)
    assert altered.groups == table.groups and altered.fingerprint != table.fingerprint
    with pytest.raises(ValueError, match="independent evidence"):
        _verify_recorded(altered, V4, receipts)


@pytest.mark.parametrize(("actual", "expected"), [(V3, V4), (V4, V3)])
def test_even_a_table_without_ret_cannot_choose_its_own_policy(actual, expected):
    receipts = _receipts(_direct(played("A-B", "A", "B", "A", (2, 0))), actual)
    table = _build(receipts, actual)
    assert _verify_recorded(table, actual, receipts) == table
    with pytest.raises(ValueError, match="frozen edition version"):
        _verify_recorded(table, expected, receipts)
    with pytest.raises(ValueError, match="explicit RET-era"):
        _verify_recorded(table, "tournament_group_standings_authority.v2", receipts)


def test_bo5_retirement_after_two_games_preserves_the_historical_admin_order():
    original = schedule_four()
    fmt = format_snapshot(5)
    schedule = original.model_copy(update={
        "matches": tuple(m.model_copy(update={"effective_match_format": fmt}) for m in original.matches),
    })
    schedule = type(original).model_validate_json(schedule.model_dump_json())
    match = _retirement("A-B", "B", best_of=5, start=3)
    raw = match.model_dump_json()
    results = {"A-B": match}
    for mid, winner, score in (("A-D", "A", (3, 0)), ("B-C", "B", (3, 0)), ("A-C", "C", (0, 3)),
                               ("B-D", "B", (3, 0)), ("C-D", "D", (1, 3))):
        a, b = mid.split("-")
        results[mid] = played(mid, a, b, winner, score).model_copy(update={"best_of": 5})

    def build(version, decisions=()):
        return TournamentGroupStandingsBuilder.build(
            schedule=schedule, receipts=_receipts(results, version, schedule=schedule),
            command_id="ret-bo5", schema_version=version, admin_tie_resolutions=decisions,
        )

    with pytest.raises(TournamentGroupStandingsUnresolvedTie) as caught:
        build(V3)
    assert caught.value.player_ids == ("A", "B")
    decision = TournamentGroupTieResolutionDecision(
        case=caught.value.case, ordered_player_ids=("B", "A"), admin_reason="Existing BO5 order",
    )
    old = build(V3, (decision,))
    assert [r.player_id for r in old.groups[0].rows] == ["B", "A", "C", "D"]
    new = build(V4)
    assert [(r.player_id, r.wins, r.group_points) for r in new.groups[0].rows] == [
        ("A", 2, 12), ("B", 2, 12), ("C", 1, 7), ("D", 1, 5),
    ]
    assert [(r.games_won, r.games_lost, r.points_won, r.points_lost) for r in new.groups[0].rows[:2]] == [
        (3, 3, 48, 48), (6, 0, 66, 30),
    ]
    for table, version, decisions in ((old, V3, (decision,)), (new, V4, ())):
        restored = TournamentGroupStandingsBuilder.verify_recorded(
            table.model_dump_json(), schedule=schedule, receipts=_receipts(results, version, schedule=schedule),
            command_id="ret-bo5", admin_tie_resolutions=decisions, expected_version=version,
        )
        assert restored == table and restored.fingerprint == table.fingerprint
    assert match.model_dump_json() == raw


def test_v4_rejects_mismatched_retirement_evidence_and_implicit_policy():
    match = _retirement("A-B", "B")
    scheduled = next(m for m in schedule_four().matches if m.match_id == "A-B")

    def receipt(result, switch=True):
        return TournamentGroupStandingsBuilder.receipt_from_result(
            scheduled_match=scheduled, result=result, result_fingerprint=canonical_hash(result.model_dump(mode="json")),
            retirement_policy=True, retirement_head_to_head=switch,
        )

    with pytest.raises(ValueError, match="explicit boolean"):
        receipt(match, "false")
    with pytest.raises(ValueError, match="boundary"):
        receipt(match.model_copy(update={"retired_at_set_start": 3}))
    with pytest.raises(ValueError, match="recorded participants"):
        receipt(match.model_copy(update={"retired_player_id": "A"}))
    foreign_log = match.rally_log.model_copy(update={"match_id": "other"})
    with pytest.raises(ValueError, match="recorded participants"):
        receipt(match.model_copy(update={"rally_log": foreign_log}))
    for result in (match, played("A-B", "A", "B", "A", (2, 0)),
                   TournamentWalkoverResult(match_id="A-B", winner_player_id="A", loser_player_id="B")):
        with pytest.raises(ValueError, match="different scheduled match"):
            receipt(result.model_copy(update={"match_id": "other"}))


if __name__ == "__main__":
    # Run this same file twice with PYTHONPATH=src:. and python -B -P, first
    # from a clean a67574fa checkout (capture), then the candidate (verify).
    import hashlib
    import sys
    from pathlib import Path

    from beta_engine.domain.tournaments import group_standings_authority as authority

    if not __debug__:
        raise SystemExit("Assertions required")
    source = Path(authority.__file__).resolve()
    if source != Path("src/beta_engine/domain/tournaments/group_standings_authority.py").resolve():
        raise SystemExit("Imported standings from outside selected checkout")
    raw = source.read_bytes().replace(b"\r\n", b"\n")
    blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    baseline = "a99b0b8f7f3713f3933522237af0e89ee890a718"
    if sys.argv[1:] == ["capture"] and blob == baseline:
        table = _historical_table()
        print(json.dumps({"blob": blob, "json": table.model_dump_json(), "fingerprint": table.fingerprint}))
    elif sys.argv[1:] == ["verify"] and blob != baseline:
        evidence = json.load(sys.stdin)
        assert evidence["blob"] == baseline
        _verify_capture(evidence)
        print("Verified historical v3", evidence["fingerprint"], "on", blob)
    else:
        raise SystemExit("Use capture on a67574fa or verify on the candidate")
