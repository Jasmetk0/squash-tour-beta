"""MA-15-0293. New opt-in tables distinguish played RET from W/O.

The completed scores use the existing standings fixtures. RET evidence comes
from a deterministic MatchEngine simulation, including its real rally log.
"""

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
from tests.domain.test_tournament_group_standings_authority import played, schedule_four

V3 = "tournament_group_standings_authority.v3"
V4 = "tournament_group_standings_authority.v4"


def _retirement(match_id, retiring):
    a, b = match_id.split("-")
    result = MatchEngine(rng=DeterministicRng(31415)).simulate(MatchContext(
        match_id=match_id,
        best_of=3,
        player_a=MatchParticipantContext(player=_player(player_id=a, base=84)),
        player_b=MatchParticipantContext(player=_player(player_id=b, base=83)),
        retirement_rule=RetirementRule(enabled=True, retired_player_id=retiring, set_number=2),
    ))
    assert result.termination_reason == MatchTerminationReason.RETIREMENT
    assert result.rally_log.events and len(result.sets) == 1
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


def _receipts(results, version):
    return tuple(
        TournamentGroupStandingsBuilder.receipt_from_result(
            scheduled_match=m,
            result=results[m.match_id],
            result_fingerprint=canonical_hash(results[m.match_id].model_dump(mode="json")),
            retirement_policy=True,
            **({"retirement_head_to_head": True} if version == V4 else {}),
        )
        for m in schedule_four().matches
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
            TournamentGroupStandingsAuthority.model_validate(body)


def test_v4_retirement_cannot_be_inferred_before_first_rally():
    partial = played("A-B", "A", "B", "A", (1, 0), termination=MatchTerminationReason.RETIREMENT)
    assert partial.rally_log is None
    with pytest.raises(ValueError, match="requires a played rally"):
        _receipts(_direct(partial), V4)


@pytest.mark.parametrize("damage", ["missing_version", "legacy_version", "zero", "boolean", "missing_count"])
def test_v4_json_requires_explicit_played_retirement_evidence(damage):
    import json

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


if __name__ == "__main__":
    # Run this same file twice with PYTHONPATH=src:. and python -B -P, first
    # from a clean a67574fa checkout (capture), then the candidate (verify).
    import hashlib
    import json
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
