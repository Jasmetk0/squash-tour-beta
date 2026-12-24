"""Confirm W1 and W2 on an actual L5 receipt sequence; no simulated season here."""

from contextlib import closing
from types import SimpleNamespace as Record

import pytest

from beta_engine.application.fax_opening_history import OPENING_MAIN
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt
from beta_engine.domain.tournaments.opening_main import (
    opening_publication, public_opening_notices, regular_command, regular_receipt, second_week_receipt,
)
from beta_engine.experiment_gen2 import fax_regular_sources as sources
from beta_engine.experiment_gen2.fax_week_two import historical_mains
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import GENESIS, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import _Sink, acc_fold


class Tour(Record):
    def model_copy(self, *, update):
        return Tour(**{**vars(self), **update})


def _at(ordinal):
    return entry_position(RunCalendar.fax_default(), ordinal)


def _receipt(key, scope, entry):
    command = dict(command_id=key, action="resolve-live-entry", data={"scope": scope})
    return CalendarTourReceipt(
        command_id=key,
        request=dict(command=command, explicit_confirmation=True, expected_preview_fingerprint="c" * 64),
        result=dict(command_id=key, action="resolve-live-entry", entry=entry),
    )


def _opening():
    week = _at(0).model_dump(mode="json")
    event = dict(kind="opening_edition_announced", week=week, announced_edition_ids=["cup"],
                 name="Cup", host_country="CZ", category="GOLD", play_week=_at(8).model_dump(mode="json"),
                 main_open=_at(1).model_dump(mode="json"))
    return _receipt("opening", "fax-opening-week.v1", dict(
        schema_version="fax_opening_week.v1", week=week, opening_public_event=event, preannounced_hosts=[],
    ))


def _second(first):
    return _receipt("reviewed-custom-id", "fax-second-week.v1", dict(
        schema_version="fax_second_week.v1", week=_at(1).model_dump(mode="json"),
        opening_receipt=canonical_hash(first.model_dump(mode="json")),
        prior_notices=[{"event_id": "cup"}], announcements=[{"event_id": "new"}],
    ))


def _regular():
    return _receipt(regular_command(_at(2)), "fax-regular-week.v1", dict(
        schema_version="fax_regular_week.v1", week=_at(2).model_dump(mode="json"),
        prior_notices=[{"event_id": "new"}], announcements=[{"event_id": "later"}],
    ))


def _tour(*receipts):
    return Tour(week=_at(3), opening_finals_race="reviewed", receipts=receipts)


def _source(store, *receipts):
    name = "tour.receipts"
    seq = ClosedSeq(name)
    digests = [store.put_blob(r.model_dump_json()) for r in receipts]
    seq.append(store, digests, [], start=0)
    window = Record(base=len(digests), acc=acc_fold(GENESIS, digests))
    return Record(signed=_tour(), closed={name: seq}, windows={name: window}, sink=_Sink(store))


def test_closed_second_week_uses_custom_id_and_does_not_modify_source(tmp_path):
    with closing(L5Store(tmp_path / "entry.db", create=True)) as store:
        first = _opening()
        second = _second(first)
        rt = _source(store, first, second, _regular())
        count = store.db.total_changes
        assert sources.previous(rt, _at(0)) == first
        assert sources.previous(rt, _at(1)) == second
        assert store.db.total_changes == count
        with pytest.raises(ValueError, match="predate"):
            sources.previous(rt, _at(3))


@pytest.mark.parametrize("damage", [
    "missing_link", "changed_link", "alternate_opening", "duplicate", "live_duplicate",
    "foreign_directory", "staged", "absent_race", "missing_opening", "wrong_clock",
])
def test_second_week_refuses_detached_history(tmp_path, damage):
    first = _opening()
    second = _second(first)
    entry = second.result["entry"]
    if damage == "missing_link":
        del entry["opening_receipt"]
    if damage == "changed_link":
        entry["opening_receipt"] = "0" * 64
    if damage == "alternate_opening":
        first.result["entry"]["preannounced_hosts"].append({"host_country": "XX"})
    if damage == "wrong_clock":
        first.result["entry"]["week"]["week"] = 2
    with closing(L5Store(tmp_path / "entry.db", create=True)) as store:
        receipts = [] if damage == "missing_opening" else [first]
        receipts.extend([second] * (2 if damage == "duplicate" else 1))
        rt = _source(store, *receipts)
        if damage == "foreign_directory":
            rt.windows["tour.receipts"].acc = GENESIS
        if damage == "live_duplicate":
            rt.signed.receipts = (second,)
        if damage == "staged":
            digest = rt.closed["tour.receipts"].element_digests(rt.sink)[1]
            rt.sink.pending[digest] = " " + second.model_dump_json()
        if damage == "absent_race":
            rt.signed.opening_finals_race = None
        before = store.db.total_changes
        with pytest.raises((ValueError, G2IntegrityError)):
            sources.previous(rt, _at(1))
        assert store.db.total_changes == before


@pytest.mark.parametrize("week", [1, 2, 3])
@pytest.mark.parametrize("damage", ["request", "result", "unconfirmed", "number", "missing", "action", "scope"])
def test_confirmation_is_required_before_publication(week, damage):
    first = _opening()
    receipt = (first, _second(first), _regular())[week-1]
    command = receipt.request["command"]
    state = _tour(receipt)
    read = (opening_publication, second_week_receipt, lambda s: regular_receipt(s, _at(2)))[week-1]
    assert read(state)
    if damage == "request":
        command["command_id"] = "unrelated"
    if damage == "result":
        receipt.result["command_id"] = "unrelated"
    if damage == "unconfirmed":
        receipt.request["explicit_confirmation"] = False
    if damage == "number":
        receipt.request["explicit_confirmation"] = 1
    if damage == "missing":
        del receipt.request["explicit_confirmation"]
    if damage == "action":
        receipt.result["action"] = "transition"
    if damage == "scope":
        command["data"] = {"scope": "another"}
    with pytest.raises(ValueError):
        read(state)


def test_later_notice_cannot_change_an_earlier_publication():
    first = _opening()
    state = _tour(first, _second(first), _regular())
    assert public_opening_notices(state, _at(0)) == ()
    assert public_opening_notices(state, _at(1)) == (opening_publication(state),)
    assert public_opening_notices(state, _at(2)) == ({"event_id": "cup"}, {"event_id": "new"})
    assert public_opening_notices(state, _at(3)) == ({"event_id": "new"}, {"event_id": "later"})


@pytest.mark.parametrize("indices", [(), (0,), (0, 0), (1, 0), (0, 2)])
def test_archived_main_pair_has_exact_order_before_player_lookup(indices):
    opening = {"main_closures": [{"event_id": OPENING_MAIN[i]} for i in indices]}
    with pytest.raises(ValueError, match="opening Main closure"):
        historical_mains(Record(), opening, None, None)
