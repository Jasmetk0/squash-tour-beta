"""Scratch-only corruption and exact read contracts for both physical layouts."""
import json
import sqlite3

import pytest

from .store import EMPTY, Conflict, Store, encode, sha

FIRST = b'{"match_id":"one","extra":1.00}'
SECOND = b'{"match_id":"two","text":"latin"}'
RAW = b'{"accepted":[' + FIRST + b',' + SECOND + b'],"unknown":true}'
KEY = sha(RAW)
OTHER = b' { "field" : 10e-1 } '


@pytest.mark.parametrize("segment", [0, 16, 64, 256])
@pytest.mark.parametrize("width", [0, 1, 2, 4, 8])
def test_reopen(tmp_path, segment, width):
    inputs = {KEY: RAW, sha(OTHER): OTHER}
    with Store(tmp_path, width=width, segment_mib=segment) as s:
        pin = s.put("save", EMPTY, inputs)
        assert s.put("save", EMPTY, inputs) == pin
        with pytest.raises(Conflict):
            s.put("save", EMPTY, {KEY: RAW})
        with pytest.raises(Conflict):
            s.put("next", EMPTY, inputs)
    with Store(tmp_path, width=width, segment_mib=segment) as s:
        with pytest.raises(ValueError):
            s.get(KEY)
        with pytest.raises(ValueError):
            s.verify(EMPTY)
        assert s.verify(pin) == 2 and not s.orphans()
        assert set(s) == set(inputs)
        assert s.detail(KEY, "two") == SECOND
        assert s.get(KEY) == RAW
        assert s.read_range(KEY, 30, 20) == RAW[30:50]
        assert s.read_range(KEY, len(RAW), 0) == b""
        with pytest.raises(ValueError):
            s.read_range(KEY, len(RAW), 1)
        with pytest.raises(KeyError):
            s.detail(KEY, "foreign")
        new = s.put("next", pin, {sha(OTHER): OTHER})
        assert new != pin and s.verify(new) == 2
        assert s.put("save", EMPTY, inputs) == pin
        assert s.head() == new


@pytest.mark.parametrize("damage", ["range", "swap", "digest", "duplicate", "delete", "ledger"])
def test_corrupt_manifest(tmp_path, damage):
    with Store(tmp_path) as s:
        pin = s.put("save", EMPTY, {KEY: RAW})
        layout = json.loads(s.db.execute("SELECT layout FROM manifests").fetchone()[0])
        groups = layout[4]
        if damage == "range":
            groups[0][1][0][1] = 2**64
        if damage == "swap":
            groups.reverse()
        if damage == "digest":
            groups[0][0][0] = sha(b"bad")
        if damage == "duplicate":
            groups[1][1][0][0] = "one"
        if damage == "delete":
            groups.pop()
        s.db.execute("UPDATE manifests SET layout=?", (encode(layout),))
        if damage == "ledger":
            s.db.execute("UPDATE commits SET parent='foreign'")
        with pytest.raises(ValueError):
            s.verify(pin)


def test_partial_is_not_complete(tmp_path):
    with Store(tmp_path) as s:
        pin = s.put("first", EMPTY, {KEY: RAW})
        second = s._layout(KEY)[3][1][0]
        s.db.execute("UPDATE frames SET body=zeroblob(length(body)) WHERE id=?", (second[2],))
        assert s.detail(KEY, "one") == FIRST
        with pytest.raises(ValueError, match="packed checksum"):
            s.detail(KEY, "two")
        with pytest.raises(ValueError):
            s.verify(pin)


@pytest.mark.parametrize("missing", [True, False])
def test_pack_loss(tmp_path, missing):
    with Store(tmp_path, segment_mib=16) as s:
        pin = s.put("save", EMPTY, {KEY: RAW})
        path, = tmp_path.glob("*.pack")
        if missing:
            path.unlink()
        else:
            with path.open("rb+") as f:
                f.truncate(3)
        with pytest.raises((OSError, ValueError)):
            s.verify(pin)


def test_bad_input_and_rollback(tmp_path):
    with Store(tmp_path) as s:
        with pytest.raises(ValueError):
            s.put("save", EMPTY, {KEY: b"bad"})
        assert s.verify(EMPTY) == 0
        pin = s.put("save", EMPTY, {KEY: RAW})
        with pytest.raises(sqlite3.IntegrityError):
            s.db.execute("INSERT INTO manifests SELECT * FROM manifests")
        assert s.verify(pin) == 1
