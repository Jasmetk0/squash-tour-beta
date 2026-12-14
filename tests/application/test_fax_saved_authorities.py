"""Cardinality, ownership and chronology at the three FAX source boundaries."""
from types import SimpleNamespace as Record

import pytest

from beta_engine.application import fax_native_opening as opening
from beta_engine.application.automatic_entry_validation import _edition
from beta_engine.application.fax_first_live_qualification import _require_original_main
from beta_engine.domain.calendar.run_calendar import RunCalendar

pytestmark = pytest.mark.pr_critical


@pytest.mark.parametrize("records", [None, (), ("a", "b")])
@pytest.mark.parametrize("source", ["load_saved_health", "load_saved_lifecycle"])
def test_opening_requires_exactly_one_saved_record(monkeypatch, records, source):
    for name in ("load_saved_health", "load_saved_lifecycle"):
        monkeypatch.setattr(opening, name, lambda *a, **k: ("valid",))
    monkeypatch.setattr(opening, source, lambda *a, **k: records)
    cp = Record(run_id="r", branch_id="b")
    with pytest.raises(ValueError, match="Saved W1 sources"):
        opening.verify_root(None, cp, object(), {"content": {}})


def test_main_cut_preserves_identity_window_and_source_week():
    def row(pid, ordinal=-2, window="main"):
        return Record(player_id=pid, entry_window=window, submission_week=Record(ordinal=ordinal))

    _require_original_main([row("a"), row("b")])
    for rows in ([], [row("a"), row("a")], [row("a", -1)], [row("a", -2, "qualification")]):
        with pytest.raises(ValueError, match="distinct original"):
            _require_original_main(rows)


def test_owned_edition_requires_unique_source_consistent_payload_and_consecutive_years():
    clock = RunCalendar(61, 37, 2000, 2)
    payload = dict(event_id="A", season="2001/2002", start_season_week=4)
    event = Record(entity_kind="calendar.event.v1", source_entity_id="A", payload=payload)

    def resolve(*items):
        return _edition(Record(entities=items), "A", clock)

    entity, position = resolve(event)
    assert entity is event and (position.season_index, position.week) == (1, 4)
    for items in ((), (event, event)):
        with pytest.raises(ValueError, match="ambiguous"):
            resolve(*items)
    payload["event_id"] = "B"
    with pytest.raises(ValueError, match="identity"):
        resolve(event)
    payload.update(event_id="A", season="2001/2003")
    with pytest.raises(ValueError, match="season"):
        resolve(event)


def test_application_ids_are_unique_even_across_saved_windows():
    from beta_engine.application.fax_opening_draw import _submission_verdicts

    first = Record(application_id="joint", source_decision_fingerprint="original")
    second = Record(application_id="joint", source_decision_fingerprint="replacement")
    blocks = [Record(validations=[first]), Record(validations=[second])]
    with pytest.raises(ValueError, match="Duplicate Saved application verdict"):
        _submission_verdicts(blocks)
    assert _submission_verdicts(blocks[:1]) == {"joint": first}


def test_published_decisions_cannot_collapse_two_players_to_one_source(monkeypatch):
    from beta_engine.application import fax_opening_draw as draw

    rows = {
        "one": Record(action="main", source_fingerprint="same"),
        "two": Record(action="qualification", source_fingerprint="same"),
    }
    monkeypatch.setattr(draw, "participation_index", lambda packages: rows)
    with pytest.raises(ValueError, match="Duplicate historical application"):
        draw._historical_applications(None)
    rows["two"].action = "definitive_wc"
    assert draw._historical_applications(None) == {"same": rows["one"]}


def test_two_different_verdicts_must_not_reuse_one_entry_decision():
    from beta_engine.application.fax_opening_draw import _require_complete_windows

    verdicts = {key: Record(source_decision_fingerprint="a") for key in ("first", "second")}
    with pytest.raises(ValueError, match="complete historical"):
        _require_complete_windows({"a": 1}, verdicts, [1, 2])
    verdicts["second"].source_decision_fingerprint = "b"
    _require_complete_windows({"a": 1, "b": 2}, verdicts, [1, 2])
