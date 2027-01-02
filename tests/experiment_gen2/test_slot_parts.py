"""One match after the other: the same answer for a valid slot, and never an answer for an invalid one."""

import copy
import inspect
import json
import re
from types import SimpleNamespace

import pytest

from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
from beta_engine.experiment_gen2 import archive_workers, history_lookup, slot_parts
from beta_engine.experiment_gen2.edition_inspection import _directory
from beta_engine.experiment_gen2.runtime_l5 import _event_model
from tests.support.gen2_short_career import archive_of, career, path  # noqa: F401


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


@pytest.fixture
def slots(career):  # noqa: F811
    """Texts of real closed slots, those with a group and with the most matches among them."""
    texts = [career.store.get_blob(digest) for digest in _directory(career, "cp.events")]
    texts = [text for text in texts if text.startswith(history_lookup._ACCEPTED + history_lookup._MATCH_START)]
    owner = SimpleNamespace(run_id=career.run_id, branch_id=career.branch_id)
    return owner, texts


def parts(owner, text):
    return slot_parts.match_ids(owner, text, _event_model)


def whole(owner, text):
    try:
        return tuple(match.match_id for match in history_lookup._accepted(owner, text, _event_model))
    except Exception:
        return None


def test_every_real_slot_has_the_same_matches(slots):
    owner, texts = slots
    counts = set()
    for text in texts:
        found = parts(owner, text)
        assert found is not None and found == whole(owner, text)
        counts.add(len(found))
    assert max(counts) > 1
    assert parts(SimpleNamespace(run_id=owner.run_id, branch_id="another"), texts[0]) is None


def _changes(slot):
    """Single changes of the slot outside its matches, and of the first level of its matches."""
    def walk(value, path=()):
        yield path
        if isinstance(value, dict):
            for key in value:
                yield from walk(value[key], (*path, key))
        elif isinstance(value, list) and value:
            for index in {len(value) - 1}:
                yield from walk(value[index], (*path, index))

    rest = {key: value for key, value in slot.items() if key not in ("accepted", "players", "authorities")}
    yield from (path for path in walk(rest) if path)
    for field in ("players", "authorities"):
        yield from ((field, *path) for path in walk(slot[field][:1]) if len(path) in (1, 2))
    for index in range(len(slot["accepted"])):
        yield from (("accepted", index, key) for key in slot["accepted"][index])


def _changed(slot, path, new):
    slot = copy.deepcopy(slot)
    place = slot
    for step in path[:-1]:
        place = place[step]
    if new == "remove":
        del place[path[-1]]
    else:
        old = place[path[-1]]
        place[path[-1]] = (None if new == "null" else old[:-1] if isinstance(old, (list, str)) and old
                           else old + 1 if type(old) is int else "x")
    return slot


@pytest.mark.parametrize("new", ["remove", "null", "other"])
def test_a_changed_slot_is_never_valid_only_in_parts(slots, new):
    owner, texts = slots
    small = min((text for text in texts if len(json.loads(text)["accepted"]) > 1), key=len)
    slot, refused, valid = json.loads(small), 0, 0
    assert canonical(slot) == small
    for path_ in _changes(slot):
        text = canonical(_changed(slot, path_, new))
        found = parts(owner, text)
        if found is None:
            refused += 1
        else:
            valid += 1
            assert found == whole(owner, text), path_
    assert refused > 30


def test_the_checks_over_all_matches_are_kept(slots):
    owner, texts = slots
    small = min((text for text in texts if len(json.loads(text)["accepted"]) > 1), key=len)
    slot = json.loads(small)
    first, second = slot["accepted"][:2]
    wrong = {
        "twice": {**slot, "accepted": [first, first, *slot["accepted"][1:]]},
        "order": {**slot, "accepted": [second, first, *slot["accepted"][2:]]},
        "unscheduled": {**slot, "scheduled": [row for row in slot["scheduled"] if row["match_id"] != first["match_id"]]},
        "inherited": {**slot, "inherited_match_ids": [first["match_id"]]},
        "snapshot": {**slot, "source_health_fingerprint": "0" * 64},
    }
    for name, value in wrong.items():
        assert parts(owner, canonical(value)) is None, name
        assert whole(owner, canonical(value)) is None, name
    # A slot whose later matches are not played yet is valid, the same in both ways.
    fewer = canonical({**slot, "accepted": [second]})
    assert parts(owner, fewer) == whole(owner, fewer) == (second["match_id"],)


def test_a_cut_text_is_exactly_the_whole_text(slots):
    owner, texts = slots
    text = min((text for text in texts if len(json.loads(text)["accepted"]) > 1), key=len)
    cut, end = text.index("}," + history_lookup._MATCH_START) + 1, text.index(history_lookup._ACCEPTED_END)
    first = text[len(history_lookup._ACCEPTED):cut]
    broken = {
        "no comma": text[:cut] + text[cut + 1:], "comma at the end": text[:end] + "," + text[end:],
        "half a match": text[:cut - 1] + text[cut:], "text after": text + "x", "no end": text[:-1],
        "no authorities": text[:end], "between": text[:cut] + "," + text[cut:],
        "nested": text[:cut - 1] + ',"zz":[' + first + "]}" + text[cut:],
    }
    for name, value in broken.items():
        assert parts(owner, value) is None and whole(owner, value) is None, name
    # A repeated member replaces the first one, so these are not decided here.
    for value in ('"accepted":[]', '"accepted" : []', '"\\u0061ccepted":[]'):
        assert parts(owner, text[:-1] + "," + value + "}") is None


@pytest.mark.parametrize("depth", [150, 196, 197, 198, 199, 200, 201, 250])
def test_the_nesting_of_a_match_is_limited_as_in_its_slot(slots, depth):
    owner, texts = slots
    text = min((text for text in texts if len(json.loads(text)["accepted"]) > 1), key=len)
    deep = "[" * depth + "]" * depth
    start = len(history_lookup._ACCEPTED)
    # Neither a member that is repeated later nor an unknown one in the result is refused for itself.
    repeated = text[:start] + history_lookup._MATCH_START + deep + "," + text[start + 1:]
    unknown = text.replace('"result":{', '"result":{"zz":' + deep + ",", 1)
    for value in (repeated, unknown):
        assert parts(owner, value) == whole(owner, value)


def test_a_control_character_in_a_name_is_no_second_member(slots):
    owner, texts = slots
    slot = json.loads(min(texts, key=len))
    slot["authorities"][0]["edition"]["name"] += "\x01"
    text = canonical(slot)
    assert "\\u0001" in text and not slot_parts._SECOND.search(text[text.index(history_lookup._ACCEPTED_END):])
    assert parts(owner, text) == whole(owner, text)


def test_it_knows_what_the_slot_reads_of_a_match():
    source = inspect.getsource(GlobalSlot.canonical_evidence)
    used = set(re.findall(r"\bm\.(\w+)", source))
    assert used == set(slot_parts._IDENTITY)
    # Every other loop over the matches of the slot reads one of them as well.
    assert source.count("self.accepted") == 5


def test_the_readers_use_it_and_leave_an_undecided_slot_to_the_parent(career, slots, monkeypatch):  # noqa: F811
    source, digests = archive_of(career), _directory(career, "cp.events")
    expected = {digest: archive_workers.validated_event(source, career.store, digest) for digest in digests}
    decoded, original = [], history_lookup._accepted
    monkeypatch.setattr(history_lookup, "_accepted", lambda *args: decoded.append(args) or original(*args))
    for digest in digests:
        assert archive_workers.validated_event(source, career.store, digest) == expected[digest]
    assert len(decoded) == len(digests) - len(slots[1])  # only week boundaries and slots without a match
    # A slot not decided in parts is too large for the memory of a reader: its parent reads it.
    decoded.clear()
    monkeypatch.setattr(slot_parts, "match_ids", lambda *_: None)
    for digest in digests:
        if expected[digest][0]:
            assert archive_workers.validated_row(source, digest) is None
        else:
            assert archive_workers.validated_event(source, career.store, digest) == expected[digest]
    assert len(decoded) == sum(not match_ids for match_ids, _ in expected.values()) < len(digests)
