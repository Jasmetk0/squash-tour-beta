"""Exact request-local publication reuse; no replay or SQLite fixture."""

from types import SimpleNamespace

import pytest

from beta_engine.api.gen2_saved_entries import (
    ShownEditions,
    _edition_position,
    published_entries,
)
from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.experiment_gen2.test_portfolio_inspection_lookups import _case


def _receipt(position, fingerprint, spec, player):
    week, slot = position
    return SimpleNamespace(result={"entry": {
        "stage": "decide", "week": week, "ordinal": slot, "portfolio": fingerprint,
        "portfolio_result": {
            "schema_version": "entry_portfolio_result.v1", "frozen_fingerprint": "1"*64,
            "preferences_fingerprint": "2"*64, "changed": [], "attention": [],
            "applications": [{
                "edition_id": spec.edition_id, "player_id": player, "origin": "main", "application_id": player,
                "priority": 1, "origin_position": [max(0, week-1), 1], "status": "confirmed",
            }],
        },
    }})


def _public_case(monkeypatch):
    runtime, (earlier, latest), fingerprint, stored, calls, hashes = _case(monkeypatch)
    runtime.clock = runtime.signed.week.calendar
    position = (latest.dates()["qualification_close"].ordinal, latest.decision_slots_per_week)
    older = _edition_position(earlier, position)
    a, b = [portfolio.key(ordinal, "decide", slot) for ordinal, slot in (older, position)]
    assert a != b
    stored[a] = _receipt(older, fingerprint, earlier, "older-published-applicant")
    stored[b] = _receipt(position, fingerprint, latest, "latest-published-applicant")
    draws = [portfolio.key(spec.draw_week.ordinal, "draw", edition_id=spec.edition_id) for spec in (earlier, latest)]
    for draw in draws:
        stored[draw] = SimpleNamespace(result={"entry": {"portfolio": fingerprint, "outcome": "drawn"}})
    return runtime, earlier, latest, stored, calls, hashes, a, b, draws


def test_latest_and_older_saved_editions_still_render_exact_distinct_publications(monkeypatch):
    probe, earlier, latest, _, calls, hashes, a, b, draws = _public_case(monkeypatch)
    parsed = []
    original = portfolio.EntryPortfolioResult.model_validate_json

    def validate(payload, *args, **kwargs):
        parsed.append(payload)
        return original(payload, *args, **kwargs)

    monkeypatch.setattr(portfolio.EntryPortfolioResult, "model_validate_json", validate)
    rows, publication = published_entries(probe, latest.edition_id)
    assert rows == [{"player_id": "latest-published-applicant", "origin": "main", "status": "confirmed"}]
    assert publication == {"season_index": 0, "week": 6, "slot": 2, "draw_outcome": "drawn"}
    assert calls == dict.fromkeys([b, *draws], 1)
    assert hashes == {"portfolio": 1}
    assert len(parsed) == 1

    calls.clear()
    rows, publication = published_entries(probe, earlier.edition_id)
    assert rows == [{"player_id": "older-published-applicant", "origin": "main", "status": "confirmed"}]
    assert publication == {"season_index": 0, "week": 5, "slot": 2, "draw_outcome": "drawn"}
    assert calls == dict.fromkeys([a, b, *draws], 1)
    assert len(parsed) == 3  # Separate authoritative historical binding, independently parsed.

    calls.clear()
    rows, projection = published_entries(probe)
    assert projection is None
    assert [row["edition_id"] for row in rows] == [earlier.edition_id, latest.edition_id]
    assert calls == dict.fromkeys([a, b, *draws], 1)


def test_matching_command_still_checks_phase_and_omitted_edition_draw_integrity(monkeypatch):
    probe, _, latest, stored, calls, _, _, b, draws = _public_case(monkeypatch)
    stored[b].result["entry"]["stage"] = "draw"
    with pytest.raises(G2IntegrityError, match="does not match the Saved Edition position"):
        published_entries(probe, latest.edition_id)
    assert calls[b] == 1

    stored[b].result["entry"]["stage"] = "decide"
    stored[draws[0]].result["entry"]["portfolio"] = "0"*64
    with pytest.raises(G2IntegrityError, match="lacks exact Saved history"):
        published_entries(probe, latest.edition_id)


def test_embedded_position_cannot_substitute_latest_payload_for_a_different_command(monkeypatch):
    probe, earlier, _, stored, calls, _, a, b, draws = _public_case(monkeypatch)
    # A legitimate latest command containing wrong metadata should not make
    # its parsed applicant list authoritative for an earlier position.
    reported_older = stored[a].result["entry"]
    stored[b].result["entry"].update(week=reported_older["week"], ordinal=reported_older["ordinal"])
    rows, _ = published_entries(probe, earlier.edition_id)
    assert rows == [{"player_id": "older-published-applicant", "origin": "main", "status": "confirmed"}]
    assert calls == dict.fromkeys([a, b, *draws], 1)

    stored[a].result["entry"]["ordinal"] += 1
    with pytest.raises(G2IntegrityError, match="does not match the Saved Edition position"):
        published_entries(probe, earlier.edition_id)


def test_a_published_slot_without_its_saved_decision_is_refused(monkeypatch):
    probe, _, latest, stored, _, _, a, _, _ = _public_case(monkeypatch)
    del stored[a]
    with pytest.raises(G2IntegrityError, match="no exact Saved history"):
        published_entries(probe)
    rows, _ = published_entries(probe, latest.edition_id)  # that Edition does not depend on the lost one
    assert [row["player_id"] for row in rows] == ["latest-published-applicant"]


def test_a_kept_position_proves_the_listed_publications_once_and_any_other_position_again(monkeypatch):
    probe, earlier, latest, stored, calls, _, a, b, _ = _public_case(monkeypatch)
    probe.has_history_receipt = stored.__contains__
    probe.shown_facts = None  # no kept reader: every page proves its rows
    expected = published_entries(probe)[0]
    listed = ShownEditions(probe)
    calls.clear()
    assert listed[:] == listed[:] == expected
    assert calls[a] == 2

    probe.shown_facts = {}
    first = ShownEditions(probe)[:]
    assert first == expected
    first[0]["name"] = "changed by a page"
    calls.clear()
    assert ShownEditions(probe)[:] == expected
    assert a not in calls  # the older decision is not read again

    assert ShownEditions(probe)[:1] == expected[:1]  # another page proves its own rows
    assert calls[a] == 1
    assert ShownEditions(probe)[2:] == []

    del stored[a]
    assert ShownEditions(probe)[:] == expected
    probe.shown_facts = {}  # another revision, or in the Admin any write, ends what the reader keeps
    for _ in range(2):  # and a refusal is never kept
        with pytest.raises(G2IntegrityError, match="no exact Saved history"):
            ShownEditions(probe)[:]
