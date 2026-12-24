"""Exactness and parity tests for Gen II interning, canonical records, and L5 hashing."""

from __future__ import annotations

import hashlib
import json
from enum import IntEnum, StrEnum

import pytest
from pydantic import BaseModel, ConfigDict, PrivateAttr

from beta_engine.domain import canonical_records
from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.players.sporting import PlayerSportingRecord
from beta_engine.domain.replay_scope import replay_value_scope
from beta_engine.experiment_gen2.intern import StreamShare, share_values
from beta_engine.experiment_gen2.l5hash import CheckpointHash
from beta_engine.experiment_gen2.native_encoding import LocalWriter, active_writer

pytestmark = pytest.mark.pr_critical


class _NumKind(IntEnum):
    ONE = 1


class _TagKind(StrEnum):
    SPEED = "Speed"


class _FrozenBox(BaseModel):
    model_config = ConfigDict(frozen=True)
    value: object = None
    extra_flag: int = 0


class _FrozenPrivate(BaseModel):
    model_config = ConfigDict(frozen=True)
    pair: tuple[str, int]
    _secret: int = PrivateAttr(default=0)

    def __init__(self, *, pair: tuple[str, int], secret: int):
        super().__init__(pair=pair)
        self._secret = secret


class _FrozenExtra(BaseModel):
    model_config = ConfigDict(frozen=True, extra="allow")
    pair: tuple[str, int]


class _FrozenRoster(BaseModel):
    model_config = ConfigDict(frozen=True)
    label: str
    players: tuple[PlayerSportingRecord, ...]


class _TinyCheckpoint(BaseModel):
    model_config = ConfigDict(frozen=True)
    schema_version: str = "tiny_cp.v1"
    run_id: str = "r1"
    branch_id: str = "b1"
    competition_root: str = "root"
    events: tuple[str, ...] = ()


def _make_player(player_id: str, base_value: int) -> PlayerSportingRecord:
    attrs = tuple((name, base_value) for name in CANONICAL_PLAYER_ATTRIBUTES)
    return PlayerSportingRecord(
        player_id=player_id,
        attributes=attrs,
        potential_ovr=150,
        potential_identity=f"pot-{player_id}",
        potential_provenance="parity-test",
        development_timing="Standard",
        current_form=100,
        long_term_form_norm=100,
        match_sharpness=100,
        long_term_fatigue=0,
    )


def _reference_json_bytes(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def _expected_cp_digest(events: list[str]) -> str:
    prefix = b'{"branch_id":"b1","competition_root":"root","events":['
    suffix = b'],"run_id":"r1","schema_version":"tiny_cp.v1"}'
    h = hashlib.sha256(prefix)
    h.update(",".join(events).encode())
    h.update(suffix)
    return h.hexdigest()


def test_intern_preserves_signed_zero_bool_and_enum_distinctions():
    pos_zero = _FrozenBox(value=0.0)
    neg_zero = _FrozenBox(value=-0.0)
    int_pair = _FrozenBox(value=("Speed", 1))
    bool_pair = _FrozenBox(value=("Speed", True))
    int_enum_pair = _FrozenBox(value=("Speed", _NumKind.ONE))
    str_enum_pair = _FrozenBox(value=(_TagKind.SPEED, 1))
    share = StreamShare()
    boxes = [pos_zero, neg_zero, int_pair, bool_pair, int_enum_pair, str_enum_pair]
    for box in boxes:
        share.root(box)
    assert pos_zero.value == 0.0
    assert neg_zero.value == -0.0
    assert pos_zero.value.hex() != neg_zero.value.hex()
    assert type(int_pair.value[1]) is int
    assert type(bool_pair.value[1]) is bool
    assert type(int_enum_pair.value[1]) is _NumKind
    assert type(str_enum_pair.value[0]) is _TagKind
    assert len(share.state.str_int_pairs) == 1
    assert share.stats["canonical_values"] == len(share.state.table) + 1


def test_intern_respects_fields_set_mutable_private_extra_and_roots():
    unset = _FrozenBox()
    explicit = _FrozenBox(value=None)
    holder_a = _FrozenBox(value=unset)
    holder_b = _FrozenBox(value=explicit)
    mutable_a = _FrozenBox(value=[1, 2])
    mutable_b = _FrozenBox(value=[1, 2])
    priv_a = _FrozenBox(value=_FrozenPrivate(pair=("Speed", 80), secret=1))
    priv_b = _FrozenBox(value=_FrozenPrivate(pair=("Speed", 80), secret=2))
    extra_a = _FrozenBox(value=_FrozenExtra(pair=("Speed", 80), bonus="x"))
    extra_b = _FrozenBox(value=_FrozenExtra(pair=("Speed", 80), bonus="y"))
    pair_root_a = ("Speed", 80)
    pair_root_b = ("Speed", 80)
    roots = [holder_a, holder_b, mutable_a, mutable_b, priv_a, priv_b, extra_a, extra_b, pair_root_a, pair_root_b]
    share_values(roots)
    assert holder_a.value is not holder_b.value
    assert mutable_a.value is not mutable_b.value
    assert priv_a.value is not priv_b.value
    assert priv_a.value.pair is priv_b.value.pair
    assert extra_a.value is not extra_b.value
    assert extra_a.value.pair is extra_b.value.pair
    assert roots[8] is pair_root_a
    assert roots[9] is pair_root_b


def test_intern_shares_str_int_pairs_and_counts_aliased_tuple_once():
    shared_pair = ("Speed", 91)
    other_pair = tuple(item for item in shared_pair)
    assert shared_pair is not other_pair
    first = _FrozenBox(value=(shared_pair, shared_pair))
    second = _FrozenBox(value=other_pair)
    share = StreamShare()
    share.root(first)
    share.root(second)
    # first (1) + outer tuple (1) + shared_pair once (1) = 3 visits in root 1;
    # second (1) + other_pair (1) = 2 visits in root 2, shared with shared_pair.
    assert share.stats["visited"] == 5
    assert share.stats["shared"] == 1
    assert first.value[0] is first.value[1]
    assert second.value is shared_pair
    assert share.stats["canonical_values"] == len(share.state.table) + len(share.state.str_int_pairs)


def test_canonical_records_parity_and_type_prefix_cache():
    p1 = _make_player("p1", 75)
    p2 = _make_player("p2", 80)
    roster = _FrozenRoster(label="w01", players=(p1, p2))
    expected_roster = _reference_json_bytes(roster.model_dump(mode="json"))
    expected_array = _reference_json_bytes([p1.model_dump(mode="json"), p2.model_dump(mode="json")])
    with replay_value_scope():
        assert canonical_records.model_bytes(roster) == expected_roster
        raw, core = canonical_records.model_bytes_and_core(roster)
        assert raw == expected_roster
        assert len(core) == len(expected_roster)
        assert canonical_records.records_array_bytes((p1, p2)) == expected_array
        # Second call exercises cached _TYPE_PREFIX and memoized record bytes.
        assert canonical_records.model_bytes(roster) == expected_roster
    assert PlayerSportingRecord in canonical_records._TYPE_PREFIX
    expected_prefix = PlayerSportingRecord.__qualname__.encode() + b"\0"
    assert canonical_records._TYPE_PREFIX[PlayerSportingRecord] == expected_prefix


def test_join_object_unicode_cache_limit_and_scoped_writer(monkeypatch):
    monkeypatch.setattr(canonical_records, "_KEY_BYTES_CACHE", {})
    monkeypatch.setattr(canonical_records, "_KEY_BYTES_CACHE_LIMIT", 2)
    members = {"é": b"1", "a\n\"b": b"2", "z": b"3"}
    expected = b'{"a\\n\\"b":2,"z":3,"\xc3\xa9":1}'
    assert canonical_records.join_object(members) == expected
    assert len(canonical_records._KEY_BYTES_CACHE) == 2

    # Non-exact str subclass must not pollute _KEY_BYTES_CACHE.
    class _StrSub(str):
        pass

    sub_key = _StrSub("sub")
    assert canonical_records.join_object({sub_key: b"9"}) == b'{"sub":9}'
    assert len(canonical_records._KEY_BYTES_CACHE) == 2

    # Active scoped_writer must still be called for every key.
    stats: dict[str, int] = {}
    writer = LocalWriter(_reference_json_bytes, True, stats)
    with active_writer(writer):
        assert canonical_records.join_object(members) == expected
    assert stats["calls"] == len(members)
    assert stats["verified"] == len(members)


def test_l5hash_checkpoint_hash_parity_across_empty_single_multi_and_close():
    empty_cp = _TinyCheckpoint(events=())
    tracker = CheckpointHash.start(empty_cp, lambda ev: ev)
    assert tracker.fingerprint(empty_cp) == _expected_cp_digest([])

    events = [
        json.dumps({"i": 0, "p": "a"}, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
        json.dumps({"i": 1, "p": "čé" + ("x" * 4096)}, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
        json.dumps({"i": 2, "p": "tail"}, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
    ]
    assert tracker.fingerprint(_TinyCheckpoint(events=tuple(events[:1]))) == _expected_cp_digest(events[:1])
    assert tracker.fingerprint(_TinyCheckpoint(events=tuple(events[:2]))) == _expected_cp_digest(events[:2])
    tracker.close(events, 1)
    assert tracker.fingerprint(_TinyCheckpoint(events=tuple(events[1:]))) == _expected_cp_digest(events)
    tracker.close(events[1:], 2)
    assert tracker.fingerprint(_TinyCheckpoint(events=())) == _expected_cp_digest(events)
