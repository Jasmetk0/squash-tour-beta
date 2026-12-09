"""Composed canonical encodings are byte-identical to the original full encodings.

``domain.canonical_records`` composes the canonical JSON of a model from the
encodings of its sporting records shared by VALUE inside one replay scope.
These tests compare every composed result with the original expression on a
genuinely produced HTTP/SQLite global-slot checkpoint and on adversarial
synthetic values, inside and outside the scope.
"""

import hashlib
import json

import pytest
from pydantic import BaseModel, ConfigDict, Field, computed_field, field_serializer
from pydantic_core import to_json

from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_saved_revision_history_api import ApiServer

pytestmark = pytest.mark.smoke


def _original(value):
    return json.dumps(value.model_dump(mode="json"), sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode()


def _original_core(value):
    return to_json(json.loads(_original(value)), inf_nan_mode="constants")


@pytest.fixture(scope="module")
def checkpoint(tmp_path_factory, prepared_slots_v2):
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import (
        parse_checkpoint_json,
    )
    from beta_engine.infrastructure.db.models import (
        CalendarPlayerSportingCheckpointModel,
    )

    path = tmp_path_factory.mktemp("canonical-records") / "source.db"
    copy_database(prepared_slots_v2, path)
    with ApiServer(database_url=f"sqlite:///{path}") as server, \
            server.app.state.runtime.repository._session_factory() as session:
        raw = session.get(CalendarPlayerSportingCheckpointModel, ("run", "branch")).payload_json
    return raw, parse_checkpoint_json(raw)


def _models(value, seen=None):
    """Every pydantic model reachable from ``value`` (each object once)."""
    seen = {} if seen is None else seen
    pending = [value]
    while pending:
        current = pending.pop()
        children = ()
        if isinstance(current, BaseModel) and id(current) not in seen:
            seen[id(current)] = current
            children = [getattr(current, name) for name in type(current).model_fields]
        elif isinstance(current, (tuple, list)):
            children = current
        pending.extend(reversed(children))
    return seen


def _original_snapshot(slot):
    from beta_engine.domain.run_packages import canonical_hash

    return canonical_hash({
        "schema_version": ("calendar_slot_snapshot.v2" if slot.schema_version == "calendar_global_slot.v4"
                           else "calendar_slot_snapshot.v1"),
        "run_id": slot.run_id, "branch_id": slot.branch_id, "week": slot.week.model_dump(mode="json"),
        "number": slot.number, "source_checkpoint": slot.source_checkpoint_fingerprint,
        "health": slot.source_health_fingerprint,
        "players": [p.model_dump(mode="json") for p in slot.players],
        "authorities": [a.execution_fingerprint for a in slot.authorities],
    })


def _derived_fingerprints(slots, rosters, advances):
    from beta_engine.domain.players.calendar_sporting_week import records_fingerprint

    return ([s.snapshot_fingerprint for s in slots], [records_fingerprint(r) for r in rosters],
            [a.fingerprint for a in advances])


def _assert_composed_equal(records, values, expected):
    for value, (canonical, core) in zip(values, expected, strict=True):
        assert records.model_bytes(value) == canonical
        assert records.model_bytes_and_core(value) == (canonical, core)
        assert records.model_hash(value) == hashlib.sha256(canonical).hexdigest()
    # Rebuilt (non-identical) equal objects take the value key.
    for value, (canonical, core) in zip(values[:200], expected[:200]):
        assert records.model_bytes_and_core(value.model_copy(deep=True)) == (canonical, core)


def _checkpoint_parts(actual):
    """Every reachable model, slot, intake advance and roster of a real checkpoint."""
    from beta_engine.domain.players.calendar_native_sporting_intake import (
        CalendarNativeSportingBirthAdvance,
    )
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

    values = list(_models(actual).values())
    slots = [e for e in actual.events if type(e) is GlobalSlot]
    advances = [v for v in values if type(v) is CalendarNativeSportingBirthAdvance]
    rosters = [s.players for s in slots] + [actual.players]
    return values, slots, advances, rosters


def _assert_memo_accounting(memo):
    assert memo["values"]
    assert memo["bytes"] == sum(len(e[0]) + len(e[1] or b"") for e in memo["values"].values())


def _composed_types(records, values):
    return {type(v) for v in values if records._plan(type(v)) is not None}


def test_composed_encodings_equal_the_original_on_a_real_checkpoint(checkpoint):
    from beta_engine.domain import canonical_records as records
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.calendar_global_slots import (
        GlobalSlot,
        global_replay_projection_scope,
    )

    _, actual = checkpoint
    values, slots, advances, rosters = _checkpoint_parts(actual)
    assert GlobalSlot in _composed_types(records, values), "the fixture must exercise roster composition"
    expected = [(_original(v), _original_core(v)) for v in values]
    original = ([_original_snapshot(s) for s in slots],
                [canonical_hash([p.model_dump(mode="json") for p in r]) for r in rosters],
                [canonical_hash(a.model_dump(mode="json")) for a in advances])

    with global_replay_projection_scope():
        for _ in range(2):  # cold memo, then every value shared by value or identity
            _assert_composed_equal(records, values, expected)
            assert _derived_fingerprints(slots, rosters, advances) == original
        _assert_memo_accounting(records._record_memo())
    # Outside the scope nothing is memoized and every caller is unchanged.
    assert records._record_memo() is None
    assert records.records_array_bytes(actual.players) is None
    assert _derived_fingerprints(slots, rosters, advances) == original
    assert actual.fingerprint == canonical_hash(actual.model_dump(mode="json"))


def test_changed_records_never_reuse_an_earlier_encoding(checkpoint):
    from beta_engine.domain import canonical_records as records
    from beta_engine.domain.tournaments.calendar_global_slots import (
        GlobalSlot,
        global_replay_projection_scope,
    )

    _, actual = checkpoint
    slot = next(e for e in actual.events if type(e) is GlobalSlot)
    record = slot.players[0]
    variants = [
        record.model_copy(update={"current_form": record.current_form + 1}),
        record.model_copy(update={"player_id": "hráč \"🟢\""}),
        record.model_copy(update={"attributes": record.attributes[::-1]}),
        record.model_copy(update={"attributes": record.attributes[:1]}),
    ]
    with global_replay_projection_scope():
        assert records.model_bytes(slot) == _original(slot)
        for variant in variants:
            changed = slot.model_copy(update={"players": (variant,) + slot.players[1:]})
            assert records.model_bytes_and_core(changed) == (_original(changed), _original_core(changed))
            assert records.record_bytes(variant) == _original(variant)
        # An object mutated in place after it was encoded (frozen models only
        # allow this through object.__setattr__) is looked up by identity; a
        # fresh equal copy of the mutated value is never given the old bytes.
        mutated = record.model_copy()
        before = records.record_bytes(mutated)
        object.__setattr__(mutated, "current_form", record.current_form + 7)
        fresh = mutated.model_copy()
        assert records.record_bytes(fresh) == _original(fresh) != before


def test_subclasses_custom_serializers_and_excluded_fields_take_the_original_path(checkpoint):
    from beta_engine.domain import canonical_records as records
    from beta_engine.domain.players.sporting import PlayerSportingRecord
    from beta_engine.domain.tournaments.calendar_global_slots import (
        GlobalSlot,
        global_replay_projection_scope,
    )

    _, actual = checkpoint
    slot = next(e for e in actual.events if type(e) is GlobalSlot)

    class Future(PlayerSportingRecord):
        future: str

    sub = Future.model_construct(**{k: getattr(slot.players[0], k) for k in PlayerSportingRecord.model_fields},
                                 future="kept")
    strange = slot.model_copy(update={"players": (sub,) + slot.players[1:]})

    class Excluded(BaseModel):
        model_config = ConfigDict(frozen=True)
        players: tuple[PlayerSportingRecord, ...] = Field(exclude=True)
        label: str

    class Serialized(BaseModel):
        model_config = ConfigDict(frozen=True)
        players: tuple[PlayerSportingRecord, ...]

        @field_serializer("players")
        def _players(self, players):
            return [p.player_id for p in players]

    class Computed(BaseModel):
        model_config = ConfigDict(frozen=True)
        players: tuple[PlayerSportingRecord, ...]

        @computed_field
        @property
        def size(self) -> int:
            return len(self.players)

    class Holder(BaseModel):
        model_config = ConfigDict(frozen=True)
        players: tuple[PlayerSportingRecord, ...]
        nested: Excluded

    roster = slot.players[:3]
    values = [strange, Excluded(players=roster, label="x"), Serialized(players=roster),
              Computed(players=roster), Holder(players=roster, nested=Excluded(players=roster, label="y"))]
    assert records._plan(Excluded) is None and records._plan(Serialized) is None
    assert records._plan(Computed) is None
    assert records._plan(Holder) == ((("players", PlayerSportingRecord),), {})
    with global_replay_projection_scope():
        for value in values:
            assert records.model_bytes(value) == _original(value)
            assert records.model_bytes_and_core(value) == (_original(value), _original_core(value))
        assert records.records_array_bytes(strange.players) is None
        assert records.records_array_bytes(list(roster)) is None


def test_unencodable_text_and_non_finite_values_fail_or_encode_exactly_as_before(checkpoint):
    from beta_engine.domain import canonical_records as records
    from beta_engine.domain.tournaments.calendar_global_slots import (
        GlobalSlot,
        global_replay_projection_scope,
    )

    _, actual = checkpoint
    slot = next(e for e in actual.events if type(e) is GlobalSlot)
    surrogate = slot.players[0].model_copy(update={"player_id": "x\ud800"})
    broken = slot.model_copy(update={"players": (surrogate,) + slot.players[1:]})
    with pytest.raises(UnicodeEncodeError):
        _original(broken)
    with global_replay_projection_scope():
        with pytest.raises(UnicodeEncodeError):
            records.model_bytes(broken)
        with pytest.raises((UnicodeEncodeError, ValueError)):
            records.model_bytes_and_core(broken)
        # The failure is not remembered: the unchanged slot still encodes.
        assert records.model_bytes(slot) == _original(slot)


def test_record_memo_is_bounded_and_eviction_keeps_results_exact(checkpoint, monkeypatch):
    from beta_engine.domain import canonical_records as records
    from beta_engine.domain.tournaments.calendar_global_slots import (
        GlobalSlot,
        global_replay_projection_scope,
    )

    _, actual = checkpoint
    slots = [e for e in actual.events if type(e) is GlobalSlot]
    monkeypatch.setattr(records, "MAX_RECORD_BYTES", 4096)
    monkeypatch.setattr(records, "MAX_RECORD_IDENTITIES", 3)
    with global_replay_projection_scope():
        for _ in range(2):
            for slot in slots:
                assert records.model_bytes_and_core(slot) == (_original(slot), _original_core(slot))
                memo = records._record_memo()
                assert len(memo["ids"]) <= 3
                assert memo["bytes"] <= 4096 or len(memo["values"]) == 1


def test_validated_slot_text_is_shared_only_for_identical_text_inside_a_replay(checkpoint):
    from pydantic import ValidationError

    from beta_engine.domain.tournaments import calendar_global_slots as slots

    _, actual = checkpoint
    slot = next(e for e in actual.events if type(e) is slots.GlobalSlot)
    slot = slots.GlobalSlot.model_validate_json(slot.model_copy(update={"accepted": ()}).model_dump_json())
    text = slot.model_dump_json()
    other = slot.model_copy(update={"number": slot.number + 1}).model_dump_json()
    assert slots._validated_slot_json(text) is not slots._validated_slot_json(text)
    with slots.global_replay_projection_scope():
        first = slots._validated_slot_json(text)
        assert first == slot and slots._validated_slot_json(text) is first
        assert slots._validated_slot_json(other) != first
        for _ in range(2):  # errors are re-raised, never remembered
            with pytest.raises(ValidationError):
                slots._validated_slot_json(text[:-1] + ',"extra":1}')
        for index in range(slots.MAX_VALIDATED_SLOT_TEXTS + 2):
            slots._validated_slot_json(slot.model_copy(update={"number": 100 + index}).model_dump_json())
        assert len(slots._replay_projections.get()["validated_slot_texts"]) == slots.MAX_VALIDATED_SLOT_TEXTS


def test_terminal_players_and_tournaments_are_memoized_per_object_only(checkpoint):
    from beta_engine.domain.tournaments.calendar_global_slots import (
        global_replay_projection_scope,
    )

    _, actual = checkpoint
    players, tournaments = actual._terminal_players(), actual._tournaments()
    with global_replay_projection_scope():
        assert actual.players is actual.players and actual.players == players
        assert actual.tournaments is actual.tournaments and actual.tournaments == tournaments
        shorter = actual.model_copy(update={"events": actual.events[:-1]})
        assert shorter.players == shorter._terminal_players()
        assert shorter.tournaments == shorter._tournaments()
    assert actual.players == players and actual.tournaments == tournaments
