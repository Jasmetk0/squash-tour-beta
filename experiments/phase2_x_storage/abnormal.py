"""Domain component probes for states absent from the miniature Saved career.

Generate only established test inputs. No authoring of alternative match
outcomes or changes to L5. Only the optional source slot is original L5 data.
"""

from pathlib import Path

from .store import EMPTY, Store, check, sha


def _fixtures():
    from beta_engine.core import DeterministicRng
    from beta_engine.domain.matches import MatchEngine, MatchTerminationReason, RetirementRule
    from beta_engine.domain.tournaments.calendar_group_withdrawals import NativeGroupWalkover
    from beta_engine.domain.tournaments.walkover_authority import TournamentWalkoverResult
    from tests.domain.test_calendar_group_withdrawals import record
    from tests.domain.test_match_timeline import _context, _result
    from tests.domain.test_official_ranking import calculate, result

    # test_set_start_retirement_preserves_elapsed_game_break. The normal control
    # intentionally has the same ID in a separate standalone MatchEngine scenario.
    regular = _result()
    context = _context(retirement_rule=RetirementRule(enabled=True, retired_player_id="B", set_number=2))
    retired = MatchEngine(rng=DeterministicRng(777)).simulate(context, log_anchor_hash="a" * 64)
    check(regular.match_id == retired.match_id and
          regular.termination_reason == MatchTerminationReason.COMPLETED and
          retired.termination_reason == MatchTerminationReason.RETIREMENT and
          retired.timeline_log.events[-1].event_type == "GAME_BREAK", "unexpected termination")

    # test_historical_slots_cannot_acquire_nonplayed_data_and_equal_players_are_rejected.
    withdrawal = record()
    wo = NativeGroupWalkover(
        run_id="run", branch_id="branch", edition_id="group", week=withdrawal.week,
        slot_number=2, source_checkpoint_fingerprint="b" * 64,
        withdrawal_fingerprint=withdrawal.fingerprint,
        result=TournamentWalkoverResult(match_id="group:one", winner_player_id="B", loser_player_id="A"))
    check(wo.result.scoreline == "W/O" and not any(hasattr(wo.result, key) for key in
          ("rally_log", "timeline_log", "stamina_log")), "unexpected walkover evidence")

    # test_unranked_is_excluded_but_abandoned_terminal_result_is_eligible.
    awards = (result(event="unranked", ranked=False),
              result(event="abandoned", points=30, terminal_status="abandoned"))
    ranking = calculate(3, results=awards)
    check(ranking.rows[0].points == 30 and ranking.rows[0].counted_results == awards[1:],
          "unexpected ranking")
    return {"regular": regular, "RET": retired, "withdrawal": withdrawal, "W/O": wo,
            "abandoned_edition_ranking": ranking}


def _rejections(played):
    """Confirm unsupported DQ/ABN match labels fail at the native validator."""
    from pydantic import ValidationError

    rejected = []
    for label in ("DQ", "ABN"):
        proposed = played.model_dump(mode="json")
        proposed["termination_reason"] = label
        try:
            type(played).model_validate(proposed)
        except ValidationError as exc:
            if not any(err["loc"] == ("termination_reason",) for err in exc.errors()):
                raise
            rejected.append(label)
        else:
            raise ValueError(f"{label} match support changed, review fixtures")
    return rejected


def _inherited(slot_bytes):
    from beta_engine.domain.canonical_records import canonical_bytes
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot, inherit_open_slot

    source = GlobalSlot.model_validate_json(slot_bytes)
    check(len(source.accepted) > 1 and not source.inherited_match_ids and not source.walkovers,
          "expected a generated played slot with at least two recorded matches")
    # Derive a separate partial component from the frozen schedule and first
    # accepted match. This does not claim that a Save captured this exact state.
    partial = source.model_dump(mode="json")
    partial["accepted"] = partial["accepted"][:1]
    opened = GlobalSlot.model_validate_json(canonical_bytes(partial))
    child = inherit_open_slot(opened, branch_id="x-inherited-probe")
    nested = inherit_open_slot(child, branch_id="x-nested-probe")
    mid = opened.accepted[0].match_id
    for copy in (child, nested):
        check(copy.inherited_match_ids == (mid,) and not copy.accepted and
              [s.match_id for s in copy.remaining] == [s.match_id for s in opened.remaining],
              "changed references or remaining schedule")
    return {"source": source, "partial": opened, "child": child, "nested": nested}


def _check_references(store, blobs, opened):
    from beta_engine.domain.canonical_records import dumped_bytes

    match, = opened.accepted
    for name in ("source", "partial"):
        check(store.detail(sha(blobs[name]), match.match_id) == dumped_bytes(match), "wrong owner detail")
    for name in ("child", "nested"):
        try:
            store.detail(sha(blobs[name]), match.match_id)
        except KeyError:
            continue
        raise ValueError("inherited ID was stored as another played result")


def run(directory: Path, *, slot_bytes=None):
    """Run over isolated whole and framed SQLite stores, returning compact evidence."""
    from beta_engine.domain.canonical_records import dumped_bytes

    objects = _fixtures()
    if slot_bytes is not None:
        objects.update(_inherited(slot_bytes))
    blobs = {name: dumped_bytes(value) for name, value in objects.items()}
    if slot_bytes is not None:
        blobs["source"] = slot_bytes
    batch = {sha(raw): raw for raw in blobs.values()}
    check(len(batch) == len(objects), "collapsed alternative evidence")
    for width in (0, 1):
        path = directory / f"abnormal-{width}"
        path.mkdir(parents=True)
        with Store(path, width=width) as writer:
            pin = writer.put("fixture", EMPTY, batch)
        with Store(path, width=width) as reader:
            check(reader.verify(pin) == len(batch), "lost fixture")
            for name, value in objects.items():
                raw = reader.get(sha(blobs[name]))
                check(raw == blobs[name], "fixture byte mismatch")
                restored = type(value).model_validate_json(raw)
                check(dumped_bytes(restored) == dumped_bytes(value), "changed domain model")
            if slot_bytes is not None:
                _check_references(reader, blobs, objects["partial"])

    return {
        "scope": "Domain components only, no abnormal Saved career or DQ/ABN match support",
        "fixtures": ["tests/domain/test_match_timeline.py", "tests/domain/test_calendar_group_withdrawals.py",
                     "tests/domain/test_official_ranking.py"],
        "widths": [0, 1], "seed": 777, "sha256": {name: sha(raw) for name, raw in blobs.items()},
        "logs": {name: [len(m.rally_log.events), len(m.timeline_log.events), len(m.stamina_log.transitions)]
                 for name, m in objects.items() if name in ("regular", "RET")},
        "walkover": "NativeGroupWalkover without MatchEngine logs",
        "abandoned": "OfficialRankingSnapshot for terminal edition only",
        "rejected_match_labels": _rejections(objects["regular"]),
        "inherited": "partial slot and two inherit_open_slot calls" if slot_bytes is not None else "not supplied",
    }
