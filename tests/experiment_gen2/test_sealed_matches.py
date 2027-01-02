"""Finished Editions shown by their confirmed fingerprint: equal rows, and any other byte is refused."""

import hashlib
import json
from contextlib import closing

import pytest
from pydantic import ValidationError

from beta_engine.domain.players.calendar_continuation_match import (
    CalendarContinuationMatch,
)
from beta_engine.experiment_gen2 import closed_seasons, history_lookup, sealed_matches
from beta_engine.experiment_gen2.edition_inspection import (
    _directory,
    _project_tail,
    _read,
)
from beta_engine.experiment_gen2.internal import configure_internal_runtime
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.api.test_gen2_native_qmain_season_campaign import (
    GROUPS,
    _advance_to,
    _approve_pair,
    _campaign_root,
    _play_and_confirm_pair,
)


@pytest.mark.smoke
def test_a_confirmed_edition_is_shown_by_its_fingerprint_or_decoded_strictly(tmp_path, monkeypatch):
    career = _campaign_root(tmp_path)
    with career.serve() as tour:
        fields = _approve_pair(tour, 0, _advance_to(tour, 0, 2))
        _advance_to(tour, 0, 4)
        _play_and_confirm_pair(tour, fields)
        _advance_to(tour, 0, 6)

    configure_internal_runtime()
    from beta_engine.experiment_gen2 import runtime_l2
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    monkeypatch.setattr(runtime_l2, "INCR", True)  # read on import, which another test may have done
    monkeypatch.setattr(runtime_l2, "SHARE", True)
    monkeypatch.setattr(sealed_matches, "_known", {})
    strict, real_strict = [], closed_seasons._strict_rows
    monkeypatch.setattr(closed_seasons, "_strict_rows", lambda *args, **few: strict.append(1) or real_strict(*args, **few))
    with (closing(L5Store(career.database, run_id=career.run)) as store,
          closing(L5Runtime(store, career.run, career.source)) as runtime):
        runtime._load_head(semantic=True)
        events = _directory(runtime, "cp.events")
        ids = {json.loads(_read(runtime, digest))["edition"]["edition_id"]: digest
               for digest in _directory(runtime, "tour.editions")}
        assert set(ids) == set(GROUPS[0])
        complete = _project_tail(runtime, tuple(ids.values()), events)

        def rows(eid):
            strict.clear()
            return closed_seasons._project(runtime, {eid: ids[eid]}, events)[eid]

        for mode, decoded in (("1", False), ("verify", True), ("0", True)):
            monkeypatch.setenv(sealed_matches.FLAG, mode)
            for eid in ids:
                assert rows(eid) == complete[eid] and bool(strict) is decoded
        # The matches named by the segment keys end the reading. Without them it reads everything.
        monkeypatch.setenv(sealed_matches.FLAG, "1")
        last, reads, original = next(iter(ids)), [], closed_seasons.read_all

        def counted(sink, digests):
            for text in original(sink, digests):
                reads.append(1)
                yield text

        monkeypatch.setattr(closed_seasons, "read_all", counted)
        promised = [row["match_id"] for row in json.loads(complete[last][0])["matches"]]
        counts = []
        for names in (promised, [*promised, "elsewhere"]):
            reads.clear()
            assert closed_seasons._sealed_rows(runtime, {last: ids[last]}, [(0, events)], names) == {last: complete[last]}
            counts.append(len(reads))
        assert 0 < counts[0] < counts[1]
        # A promise that ends the reading too early shows nothing.
        assert not closed_seasons._sealed_rows(runtime, {last: ids[last]}, [(0, events)], promised[:1])
        monkeypatch.setattr(closed_seasons, "read_all", original)
        # Slots of other Editions are known by their digest and not read again.
        assert sealed_matches._known and set().union(*sealed_matches._known.values()) == set(ids)

        # Authenticated bytes that differ anywhere from the confirmed result never show: one
        # rally detail that no page reads, a shown winner, a missing or a doubled match.
        monkeypatch.setenv(sealed_matches.FLAG, "1")
        eid, original = next(iter(ids)), closed_seasons.read_all
        field = f'"match_id":"{eid}:'

        def rally(match):
            start = match.index('"rally_seed":') + len('"rally_seed":')
            return match[:start] + "1" + match[start:]

        def winner(match):
            facts = json.loads(match)["result"]
            a, b = facts["winner_player_id"], facts["loser_player_id"]
            return match.replace(f'"winner_player_id":"{a}"}}', f'"winner_player_id":"{b}"}}')

        for change in (rally, winner, lambda match: None, lambda match: match + "," + match):
            changed = []

            def read_all(sink, digests, change=change, changed=changed):
                for text in original(sink, digests):
                    parts = history_lookup.split_slot(text, (field,))
                    if parts is not None and parts[1] and not changed:
                        match = parts[1][0]
                        other = change(match)
                        assert other != match
                        changed.append(1)
                        text = (text.replace(match, other) if other is not None
                                else text.replace(match + ",", "") if match + "," in text else text.replace(match, ""))
                    yield text

            monkeypatch.setattr(closed_seasons, "read_all", read_all)
            sealed = closed_seasons._sealed_rows(runtime, {eid: ids[eid]}, [(0, events)], ["never found"])
            assert changed and not sealed
        monkeypatch.setattr(closed_seasons, "read_all", original)

        # ``verify`` compares with the strict rows.
        monkeypatch.setenv(sealed_matches.FLAG, "verify")
        monkeypatch.setattr(closed_seasons, "_sealed_rows", lambda *args: {eid: ("{}", ())})
        with pytest.raises(G2IntegrityError, match="Sealed matches differ"):
            rows(eid)


@pytest.mark.pr_critical
def test_only_a_history_page_can_create_a_sealed_match():
    # Neither JSON nor Python input of a match can claim to be sealed, so it always gets its full evidence check.
    assert CalendarContinuationMatch.sealed_bytes is None
    assert "sealed_bytes" not in CalendarContinuationMatch.model_fields
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        CalendarContinuationMatch.model_validate_json('{"sealed_bytes":"x"}')
    for text in ("{}", '{"match_id":"m"}', "[]", ""):
        with pytest.raises(ValidationError):
            sealed_matches.seal(text)


@pytest.mark.pr_critical
def test_the_editions_of_a_slot_come_from_its_authorities(monkeypatch):
    monkeypatch.setattr(sealed_matches, "_known", {})
    text = ('{"accepted":[{"audit_reason":"x","match_id":"a:1","edition_id":"no"}],'
            '"authorities":[{"edition":{"edition_id":"a"},"field":{"below_qualification_cut_player_ids":["p"],"branch_id":"b",'
            '"edition_id":"no"}},{"edition":{"edition_id":"b"}}],"branch_id":"b",'
            '"scheduled":[{"edition_id":"c"}]}')
    digest = hashlib.sha256(text.encode()).hexdigest()
    assert sealed_matches.may_concern(digest, {"c": 1})  # unknown content is always read
    assert sealed_matches.remember(digest, text) == {"a", "b"}
    assert sealed_matches.may_concern(digest, {"b": 1}) and not sealed_matches.may_concern(digest, {"c": 1})
    for other in ('{"accepted":[],"authorities":[],"branch_id":"b"}', "{}"):
        assert sealed_matches.remember("other", other) is None and sealed_matches.may_concern("other", {"c": 1})
    monkeypatch.setattr(sealed_matches, "MAX_KNOWN", 2)
    for name in "xyz":
        sealed_matches.remember(name, text)
    assert list(sealed_matches._known) == ["y", "z"]


@pytest.mark.pr_critical
def test_the_switch_is_off_by_default(monkeypatch):
    monkeypatch.delenv(sealed_matches.FLAG, raising=False)
    assert sealed_matches.mode() is None
    for value, expected in (("0", None), ("on", None), ("1", "1"), ("verify", "verify")):
        monkeypatch.setenv(sealed_matches.FLAG, value)
        assert sealed_matches.mode() == expected


def test_a_slot_with_an_unknown_authority_shape_is_left_to_strict_decoding():
    for authority in ({}, {"edition": {}}, {"edition": None}, None):
        text = '{"accepted":[],"authorities":' + json.dumps([authority], separators=(",", ":")) + "}"
        assert sealed_matches.editions(text) is None
