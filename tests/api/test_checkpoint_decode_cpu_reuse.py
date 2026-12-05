"""Strict checkpoint decode: faster part encoding and prefix-hash reuse stay exact.

Component tests on a genuinely produced v13 checkpoint (real HTTP/SQLite global
slots and MatchEngine via ``prepared_slots``). Everything is compared with the
ordinary full canonical hash / the original ``json.dumps`` strict-input path
computed outside the optimisation.
"""

import json

import pytest

from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import command, execute, inspect
from tests.api.test_saved_revision_history_api import ApiServer

pytestmark = pytest.mark.smoke


@pytest.fixture
def raw_checkpoint(tmp_path, prepared_slots):
    from beta_engine.infrastructure.db.models import CalendarPlayerSportingCheckpointModel

    path = tmp_path / "decode-cpu-reuse.db"
    copy_database(prepared_slots, path)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        execute(server, command(inspect(server), "next-match", name="decode-cpu-first-result"))
        with server.app.state.runtime.repository._session_factory() as session:
            raw = session.get(CalendarPlayerSportingCheckpointModel, ("run", "branch")).payload_json
    assert len(json.loads(raw)["events"]) >= 2
    # The server above legitimately remembered prefix states while executing.
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    with slots._PART_PREFIX_LOCK:
        slots._PART_PREFIX_STATES.clear()
    return raw


def _full(value):
    from beta_engine.domain.run_packages import canonical_hash

    return canonical_hash(value.model_dump(mode="json"))


@pytest.fixture(autouse=True)
def _clean_memo():
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    with slots._PART_PREFIX_LOCK:
        slots._PART_PREFIX_STATES.clear()
    yield
    with slots._PART_PREFIX_LOCK:
        slots._PART_PREFIX_STATES.clear()


def _decode(body):
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json

    return parse_checkpoint_json(None, _decoded=body, _json_decoded=True)


class _CountEventEncodings:
    """Counts the canonical (sorted-key) encodings the incremental hash performs."""

    def __init__(self, monkeypatch):
        self.calls = 0
        original = json.dumps

        def counted(value, *args, **kwargs):
            if kwargs.get("sort_keys"):
                self.calls += 1
            return original(value, *args, **kwargs)

        monkeypatch.setattr(json, "dumps", counted)


# ---------------------------------------------------------------- part encoding


def _typed(value):
    if isinstance(value, dict):
        return {k: _typed(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_typed(v) for v in value]
    return (type(value).__name__, repr(value))


@pytest.mark.parametrize("value", [
    {"a": [1, 2.5, -0.0, 1e-05, 1e16, 5e-324, 2**70, True, None, "é😀\n\"\\"], "b": {"c": 0.1}},
    {"nan": float("nan"), "inf": float("inf"), "ninf": float("-inf")},
    {"deep": [[[[{"x": 1.0}]]]], "empty": {}, "list": []},
])
def test_to_json_text_parses_to_the_same_typed_value_as_json_dumps(value):
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import _json_part_text

    assert repr(_typed(json.loads(_json_part_text(value)))) == repr(_typed(json.loads(json.dumps(value))))


def test_a_value_the_fast_encoder_cannot_write_takes_the_original_path():
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import _json_part_text

    surrogate = {"name": "\ud800"}
    assert _json_part_text(surrogate) == json.dumps(surrogate)


def test_decoded_json_parse_equals_the_original_json_dumps_parse(raw_checkpoint, monkeypatch):
    from beta_engine.infrastructure.db import calendar_sporting_checkpoint as storage

    fast = storage.parse_checkpoint_json(raw_checkpoint)
    body = json.loads(raw_checkpoint)
    assert storage.parse_checkpoint_json(None, _decoded=body, _json_decoded=True) == fast
    monkeypatch.setattr(storage, "_json_part_text", json.dumps)
    original = storage.parse_checkpoint_json(raw_checkpoint)
    assert fast == original
    assert _full(fast) == _full(original) == _full(storage.parse_checkpoint_json(None, _decoded=body))


def test_a_body_not_declared_json_decoded_never_uses_the_fast_encoder(raw_checkpoint, monkeypatch):
    from beta_engine.infrastructure.db import calendar_sporting_checkpoint as storage

    def forbidden(part):
        raise AssertionError("fast encoder used for an undeclared body")

    monkeypatch.setattr(storage, "_json_part_text", forbidden)
    assert storage.parse_checkpoint_json(None, _decoded=json.loads(raw_checkpoint)).events


# ------------------------------------------------------------ prefix hash reuse


def test_a_second_decode_of_the_same_bytes_skips_every_event_encoding(raw_checkpoint, monkeypatch):
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    body = json.loads(raw_checkpoint)
    counts = []
    for _ in range(2):
        with slots.global_replay_projection_scope():
            counter = _CountEventEncodings(monkeypatch)
            decoded = _decode(body)
            assert decoded.fingerprint == _full(decoded)
            counts.append(counter.calls)
        monkeypatch.undo()
    assert counts[0] - counts[1] == len(body["events"])


def test_an_appended_event_encodes_only_the_new_event_and_matches_the_full_hash(raw_checkpoint, monkeypatch):
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    body = json.loads(raw_checkpoint)
    events = len(body["events"])

    def encodings(prefix_known):
        with slots._PART_PREFIX_LOCK:
            slots._PART_PREFIX_STATES.clear()
        if prefix_known:
            with slots.global_replay_projection_scope():
                assert _decode({**body, "events": body["events"][:-1]}).fingerprint
        counter = _CountEventEncodings(monkeypatch)
        with slots.global_replay_projection_scope():
            successor = _decode(body)
            assert successor.fingerprint == _full(successor)
        monkeypatch.undo()
        return counter.calls

    # With the previous history remembered, only the appended event is encoded.
    assert encodings(False) - encodings(True) == events - 1


def test_reuse_is_bound_to_event_bytes_scope_and_event_order(raw_checkpoint):
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    body = json.loads(raw_checkpoint)
    with slots.global_replay_projection_scope():
        assert _decode(body).fingerprint == _full(_decode(body))
    # Same decoded parts under another Run/Branch identity: other chain key.
    with slots.global_replay_projection_scope():
        original = _decode(body)
        moved = original.model_copy(update={"run_id": "other-run", "branch_id": "other-branch"})
        assert moved.fingerprint == _full(moved) != original.fingerprint
    # Truncated and reordered histories hash to their own full canonical hash.
    with slots.global_replay_projection_scope():
        original = _decode(body)
        assert original.fingerprint == _full(original)
        truncated = original.model_copy(update={"events": original.events[:-1]})
        assert truncated.fingerprint == _full(truncated)
        swapped = original.model_copy(update={"events": tuple(reversed(original.events))})
        assert swapped.fingerprint == _full(swapped)
    # A part never decoded from known bytes (no provenance) is hashed in full.
    with slots.global_replay_projection_scope():
        original = _decode(body)
        copied = original.model_copy(update={"events": tuple(e.model_copy() for e in original.events)})
        assert copied.fingerprint == _full(copied) == original.fingerprint


def test_outside_a_replay_scope_nothing_is_remembered(raw_checkpoint):
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    decoded = _decode(json.loads(raw_checkpoint))
    assert decoded.fingerprint == _full(decoded)
    assert not slots._PART_PREFIX_STATES


def test_a_chain_resumed_from_the_memo_still_serves_later_truncation_and_appends(raw_checkpoint):
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    body = json.loads(raw_checkpoint)
    with slots.global_replay_projection_scope():
        assert _decode(body).fingerprint
    with slots.global_replay_projection_scope():
        resumed = _decode(body)
        assert resumed.fingerprint == _full(resumed)
        for count in range(len(resumed.events), -1, -1):
            shorter = resumed.model_copy(update={"events": resumed.events[:count]})
            assert shorter.fingerprint == _full(shorter), count
        again = resumed.model_copy(update={"events": resumed.events})
        assert again.fingerprint == _full(resumed)


def test_remembered_prefix_states_are_bounded(raw_checkpoint, monkeypatch):
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    monkeypatch.setattr(slots, "MAX_PART_PREFIX_STATES", 2)
    body = json.loads(raw_checkpoint)
    with slots.global_replay_projection_scope():
        assert _decode(body).fingerprint
    assert 0 < len(slots._PART_PREFIX_STATES) <= 2


# ------------------------------------------------- validated-part sharing (per operation)


def _proven_saved_body(raw_checkpoint):
    """A Saved-like canonical text of the checkpoint plus its proof and decoded value."""
    from beta_engine.infrastructure.db.canonical_text import verify_canonical_text
    from beta_engine.domain.run_revisions import canonical_json

    body = json.loads(raw_checkpoint)
    path = ("content", "calendar_player_sporting_checkpoint", "state")
    payload = {"content": {"calendar_player_sporting_checkpoint": {"state": body, "fingerprint": "x"}}}
    text = canonical_json(payload)
    proof = verify_canonical_text(text)
    assert proof is not None
    decoded = json.loads(text)
    return proof, path, decoded["content"]["calendar_player_sporting_checkpoint"]["state"]


def _reorder(value):
    """Same JSON value with reversed key order (as a live row would be written)."""
    if isinstance(value, dict):
        return {k: _reorder(value[k]) for k in reversed(list(value))}
    if isinstance(value, list):
        return [_reorder(v) for v in value]
    return value


def test_live_row_parts_equal_to_proven_saved_parts_share_the_validated_model(raw_checkpoint, monkeypatch):
    from beta_engine.domain.tournaments import calendar_global_slots as slots
    from beta_engine.infrastructure.db import calendar_sporting_checkpoint as storage

    proof, path, saved_body = _proven_saved_body(raw_checkpoint)
    live_body = _reorder(json.loads(raw_checkpoint))
    with slots.global_replay_projection_scope():
        saved = storage.parse_checkpoint_json(None, _decoded=saved_body, _json_decoded=True,
                                              _canonical_proof=(proof, path))
        assert slots.reusable_decoded_part()
        validated = []
        original = storage._json_part_text
        monkeypatch.setattr(storage, "_json_part_text", lambda part: validated.append(1) or original(part))
        live = storage.parse_checkpoint_json(None, _decoded=live_body, _json_decoded=True)
        assert validated == []  # every part came from the retained, already validated models
        assert live == saved and live.fingerprint == saved.fingerprint == _full(saved)
        assert all(a is b for a, b in zip(live.events, saved.events)) and live.competition_root is saved.competition_root


def test_a_changed_live_part_is_validated_on_its_own_and_never_shares(raw_checkpoint, monkeypatch):
    from beta_engine.domain.tournaments import calendar_global_slots as slots
    from beta_engine.infrastructure.db import calendar_sporting_checkpoint as storage

    proof, path, saved_body = _proven_saved_body(raw_checkpoint)
    live_body = _reorder(json.loads(raw_checkpoint))
    # Appending nothing, but removing the last event: it validates identically
    # and shares the rest; a part with different content must not be shared.
    live_body["events"] = live_body["events"][:-1]
    with slots.global_replay_projection_scope():
        saved = storage.parse_checkpoint_json(None, _decoded=saved_body, _json_decoded=True,
                                              _canonical_proof=(proof, path))
        shorter = storage.parse_checkpoint_json(None, _decoded=live_body, _json_decoded=True)
        assert shorter.events == saved.events[:-1] and shorter.fingerprint == _full(shorter)
        # Foreign canonical value: nothing registered for it, strict validation runs and rejects.
        broken = _reorder(json.loads(raw_checkpoint))
        broken["events"][0]["schema_version"] = "unknown"
        with pytest.raises((TypeError, ValueError)):
            storage.parse_checkpoint_json(None, _decoded=broken, _json_decoded=True)


def test_without_a_proof_or_scope_nothing_is_retained_or_reused(raw_checkpoint):
    from beta_engine.domain.tournaments import calendar_global_slots as slots
    from beta_engine.infrastructure.db import calendar_sporting_checkpoint as storage

    body = json.loads(raw_checkpoint)
    with slots.global_replay_projection_scope():
        storage.parse_checkpoint_json(None, _decoded=body, _json_decoded=True)  # no proof
        assert slots.reusable_decoded_part() is None
    proof, path, saved_body = _proven_saved_body(raw_checkpoint)
    storage.parse_checkpoint_json(None, _decoded=saved_body, _json_decoded=True, _canonical_proof=(proof, path))
    assert slots.reusable_decoded_part() is None  # no scope: no retention
    with slots.global_replay_projection_scope():
        assert slots.reusable_decoded_part() is None  # fresh scope starts empty
