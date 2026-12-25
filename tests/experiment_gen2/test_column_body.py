"""Texts laid out by columns: exactly the same texts, digests and roots, with and without the module."""

import base64
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import random
import sqlite3
import struct
import subprocess
import sys
import zlib

import pytest

from beta_engine.experiment_gen2 import column_body
from beta_engine.experiment_gen2.column_body import MAGIC, DamagedColumns
from beta_engine.experiment_gen2.l5store import G2IntegrityError, L5Store, _authenticated_bytes
from tests.experiment_gen2.test_gen2_hybrid_handoff import _copy, _execute, _migrate

# Tests of the compiled module run in gen2-hybrid-platform.yml, where none may be skipped.
NATIVE = column_body.native_columns()
compiled = pytest.mark.skipif(NATIVE is None, reason="needs the compiled module")


def _dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


def _hash(value):
    return hashlib.sha256(str(value).encode()).hexdigest()


def _match(source, number):
    chain = [_hash((number, i)) for i in range(4)]
    return {"id": f"match-{number}", "name": 'Příliš "žluťoučký" \\ kůň\n\u2028', "value": source.random(),
            "chain": chain, "events": [{"previous": a, "own": b, "n": i} for i, (a, b) in enumerate(zip(chain, chain[1:]))],
            "player": {"id": number % 7, "attributes": {str(k): (number % 7) * k / 3 for k in range(12)}}}


def _slot(seed=1, count=400):
    source = random.Random(seed)
    matches = [_match(source, i) for i in range(count)]
    return _dump({"accepted": matches, "again": matches, "empty": [{}, [], "", None, True, -0.0, 1e-7, 12345678901234567890]})


SLOT = _slot()


@pytest.fixture(scope="module")
def career(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        patch.delenv(column_body.FLAG, raising=False)
        return _migrate(tmp_path_factory.mktemp("career"))


# A body as the first version wrote it. Careers hold such bodies, so it must stay readable for ever.
STORED = base64.b64decode(
    "RzJDMYQFAAAAAAAAwAAAAAAAAACVAgAAAAAAAF/s62b/yG842VJ4bG1pbHnC28I53U6RtGcp1zon+1fpG61rjPlxMfzquFQ+gfd1cZX7sdNrN2"
    "7plK0c8XaZxGRrhrJz/zT84Z1rgE7/Wj9XR62k6qIvHUnAHlLdt4dbS9RzXjomXhbu4D9ZcYubXQMBnAfYtsUfkNo6Zm7sE6s1TgdAhWK+24tg"
    "zgXB3s/jrRa3IjCWfeAfZAt+Rym0n85LInd31N0fxhxviE9IZB0CtNEh0/0yjLCLVTH8rNq/inicY2FSSkxOTi0oSU1R4lJKzS0oqVTiYlPKBP"
    "HyEnNTgVRZYk4piM4vzwOSBUWpZZn5pcUgZk5iZWqREhcTRHlxdmZOjhIXgzizPyMDEDA7MoBoKI87DERyQagFjBA6iNuPASwMxCwM3P6syCod"
    "GVjhPBEU7ZJQShRM6cLsw0qhOALK8/MAAgZWRgMuQy4jLmMuEy6lgKMzD6/NyTy6UCFG6ei+nNKjS/NLj/RmH94boxQD8vYAyxvoGQCxoYmRha"
    "k5EgkUQxMxBwqhqwIpQ1VkaMLFBgwIJhAABQIEs4EA0BYudGwEh3mlOTlYiZKi0lSshK5hqq6BOTCQiWEwAgETMwMAtsufwQ=="
)


def _stored_text():
    return _dump({"accepted": [
        {"id": i, "name": 'Příliš "žluťoučký"\n', "value": i / 7, "own": _hash(i), "previous": _hash(i - 1),
         "player": {"id": i % 2, "skill": [0.1, 2, None, True, -1e-7, 3]}} for i in range(5)], "empty": [{}, []]})


@pytest.mark.pr_critical
def test_a_stored_body_stays_readable_without_the_module(monkeypatch):
    text = _stored_text()
    monkeypatch.setattr(column_body, "native_columns", lambda: None)
    digest = hashlib.sha256(text).hexdigest()
    assert _authenticated_bytes(digest, STORED) == text
    for damaged in (STORED[:-1], STORED + b"0", STORED[:40] + b"\0" + STORED[41:]):
        with pytest.raises(G2IntegrityError):
            _authenticated_bytes(digest, damaged)


@compiled
def test_the_module_reads_the_stored_body():
    assert column_body.column_text(STORED, 1 << 31) == _stored_text()


def _split(body):
    size, hashed, _ = struct.unpack_from("<QQQ", body, 4)
    return body[28:28 + hashed], zlib.decompress(body[28 + hashed:]), size


def _random_value(source, depth=0):
    kind = source.randrange(9 if depth < 6 else 6)
    if kind == 0:
        return source.choice([None, True, False, 0, -1, 10**30, 1.5, -2.5e-300, 0.1])
    if kind == 1:
        return "".join(source.choice('aé\\"\n\t{}[],:漢😀\x7f') for _ in range(source.randrange(12)))
    if kind == 2:
        return _hash(source.randrange(6))
    if kind == 3:  # almost a hash
        return source.choice([_hash(1).upper(), _hash(1)[:-1], _hash(1) + "0", "g" * 64, "0" * 64])
    if kind == 4:
        return {}
    if kind == 5:
        return []
    if kind == 6:
        return [_random_value(source, depth + 1) for _ in range(source.randrange(9))]
    names = source.choice([("a", "b"), ("b", "a"), ("a",), ("", '"', "\n"), tuple("abcdefg")])
    return {name: _random_value(source, depth + 1) for name in names}


@compiled
def test_every_text_comes_back_with_and_without_the_module(monkeypatch):
    monkeypatch.setattr(column_body, "SMALLEST", 0)
    source = random.Random(20261224)
    texts = [SLOT, _dump(5), _dump("x"), _dump([]), _dump({}), _dump(_hash(1)), _dump([_hash(1)] * 3), _dump([int("1" * 66), int("1" * 64)])]
    nested = {"a": [[1, 2], [[3]], {"a": [[], [4, 5, 6]]}]}  # lists that share a column with lists inside them
    texts += [_dump(nested)] + [_dump([value := _random_value(source), _random_value(source), value]) for _ in range(1500)]
    for text in texts:
        body = column_body.column_body(NATIVE, text)
        assert body.startswith(MAGIC) and column_body.column_text(body, 1 << 31) == text
        assert column_body._read(*_split(body)) == text
    body = column_body.column_body(NATIVE, SLOT)
    assert column_body.column_body(NATIVE, SLOT) == body  # nothing depends on addresses or time
    assert len(body) < len(zlib.compress(SLOT, 6)) / 2
    monkeypatch.setattr(column_body, "native_columns", lambda: None)
    assert column_body.column_text(body, 1 << 31) == SLOT


@compiled
def test_another_text_keeps_its_ordinary_body(monkeypatch):
    monkeypatch.setattr(column_body, "SMALLEST", 0)
    deep = b"[" * 200 + b"]" * 200
    for text in (b"", b" 1", b"{}{}", b'{"a": 1}', b'{"a":1,}', b"[1,]", b'"open', b'"tab\t"', b'{"a"', b"{1:2}", b"[1", b"-",
                 b"plain text", b'"\\', deep, b'{"a":1}\n'):
        body = column_body.column_body(NATIVE, text)
        # A lone word is a value to this layout, which is harmless: it comes back unchanged.
        assert body is None or column_body.column_text(body, 1 << 31) == text
    assert column_body.column_body(NATIVE, deep) is None
    assert column_body.column_body(NATIVE, b'{"a": 1}') is None
    with pytest.raises(TypeError):
        NATIVE.columns_encode("text")


@compiled
def test_damage_is_always_reported(monkeypatch):
    text, digest = _slot(2, 60), hashlib.sha256(_slot(2, 60)).hexdigest()
    monkeypatch.setattr(column_body, "SMALLEST", 0)
    body = column_body.column_body(NATIVE, text)
    assert _authenticated_bytes(digest, body) == text
    source = random.Random(5)
    damaged = [body[:cut] for cut in (4, 10, 27, 28, 40, len(body) // 2, len(body) - 1)] + [body + b"0"]
    for _ in range(400):
        copy = bytearray(body)
        copy[source.randrange(4, len(copy))] ^= 1 << source.randrange(8)
        damaged.append(bytes(copy))
    for change in damaged:
        with pytest.raises(G2IntegrityError):
            _authenticated_bytes(digest, change)
    # Behind the zlib checksum: both decoders refuse or give another text, and agree about it.
    hashes, streams, size = _split(body)
    refused = 0
    for _ in range(3000):
        copy = bytearray(streams)
        at = source.randrange(len(copy)) if source.random() < 0.5 else source.randrange(400)
        copy[at] = source.randrange(256)
        copy, answers = bytes(copy), []
        for decode in (NATIVE.columns_decode, column_body._read):
            try:
                answers.append(decode(hashes, copy, size))
            except ValueError:
                answers.append(None)
        assert answers[0] == answers[1]
        refused += answers[0] is None
    assert refused > 500


@compiled
def test_sizes_that_do_not_fit_are_refused_before_memory_is_used(monkeypatch):
    monkeypatch.setattr(column_body, "SMALLEST", 0)
    body = column_body.column_body(NATIVE, SLOT)
    hashes, streams, size = _split(body)
    for place, value in ((0, 1 << 40), (0, size + 1), (0, size - 1), (0, 0), (1, len(body)), (1, len(hashes) - 32),
                         (1, len(hashes) - 1), (2, 1 << 40), (2, len(streams) - 1), (2, len(streams) + 1)):
        sizes = [size, len(hashes), len(streams)]
        sizes[place] = value
        with pytest.raises(DamagedColumns):
            column_body.column_text(MAGIC + struct.pack("<QQQ", *sizes) + body[28:], 1 << 31)
    with pytest.raises(DamagedColumns):
        column_body.column_text(body, len(SLOT) - 1)
    # Counts of things that take no space: neither decoder may build them first.
    for crafted in (b"\xff\xff\xff\x7f" + b"\0" * 64, b"\0\xff\xff\xff\x7f" + b"\0" * 64, b"\x02\0\0\x01\x03O\1\0\0\0\0\0"):
        for decode in (NATIVE.columns_decode, column_body._read):
            with pytest.raises(ValueError):
                decode(b"", crafted, 2)
    for wrong in (-1, 1 << 32):
        with pytest.raises(ValueError):
            NATIVE.columns_decode(hashes, streams, wrong)


def _store(path, monkeypatch, mode="1", create=True):
    monkeypatch.setenv(column_body.FLAG, mode)
    return L5Store(path, create=create)


def _body(store, digest):
    return store.db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()[0]


@pytest.mark.pr_critical
def test_off_by_default_and_without_the_module(tmp_path, monkeypatch):
    monkeypatch.delenv(column_body.FLAG, raising=False)
    with closing(L5Store(tmp_path / "off.sqlite", create=True)) as store:
        assert store.columns is None
        assert _body(store, store.put_blob(SLOT.decode())) == zlib.compress(SLOT, 6)
    monkeypatch.setattr(column_body, "native_columns", lambda: None)
    with closing(_store(tmp_path / "none.sqlite", monkeypatch)) as store:
        assert store.columns is None
        assert _body(store, store.put_blob(SLOT.decode())) == zlib.compress(SLOT, 6)


@compiled
def test_too_little_memory_keeps_zlib_and_a_finished_health_report(tmp_path, monkeypatch):
    from beta_engine.experiment_gen2 import l5_storage_health_blobs as health

    def full(*_):
        raise MemoryError

    class Native:
        columns_encode = staticmethod(full)

    monkeypatch.setattr(column_body, "native_columns", lambda: Native)
    with closing(_store(tmp_path / "full.sqlite", monkeypatch)) as store:
        assert _body(store, store.put_blob(SLOT.decode())) == zlib.compress(SLOT, 6)
    monkeypatch.setattr(health, "column_text", full)
    codec, text, error = health.inflate_blob("0" * 64, column_body.column_body(NATIVE, SLOT))
    assert (codec, text) == ("columns", None) and "hold" in error


@compiled
def test_store_reads_both_bodies_and_reports_them(tmp_path, monkeypatch):
    from beta_engine.experiment_gen2.l5_storage_health_blobs import inflate_blob

    text = SLOT.decode()
    path = tmp_path / "career.sqlite"
    with closing(_store(path, monkeypatch)) as store:
        slot, small = store.put_blob(text), store.put_blob("small")
        assert slot == hashlib.sha256(SLOT).hexdigest()
        assert _body(store, slot)[:4] == MAGIC and _body(store, small) == zlib.compress(b"small", 6)
        with closing(store.fresh_reader()) as reader:
            assert reader.columns is None and reader.get_blob(slot) == text
    with closing(_store(path, monkeypatch, "0", create=False)) as plain:
        assert plain.get_blobs([slot, small]) == {slot: text, small: "small"}
        assert list(plain.iter_utf8_bytes([slot])) == [(slot, SLOT)]
        assert inflate_blob(slot, _body(plain, slot)) == ("columns", text, None)
        # The older xz packing leaves a body alone that is already shorter.
        assert plain.compact_cold([slot])["recompressed"] == 0 and plain.get_blob(slot) == text
        damaged = bytearray(_body(plain, slot))
        damaged[len(damaged) // 2] ^= 1
        plain.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (bytes(damaged), slot))
        with pytest.raises(G2IntegrityError):
            plain.get_blob(slot)
        codec, _, error = inflate_blob(slot, bytes(damaged))
        assert codec == "columns" and error


@compiled
def test_a_real_career_saves_restores_and_audits_the_same(career, tmp_path):
    proofs = []
    for mode in ("0", "1"):
        target = tmp_path / f"{mode}.sqlite"
        _copy(career, target)
        env = {**os.environ, column_body.FLAG: mode, "PYTHONPATH": os.pathsep.join(filter(None, sys.path))}
        for action in ("play", "without-module"):
            result = subprocess.run([sys.executable, str(Path(__file__).resolve()), str(target), action],
                                    capture_output=True, text=True, timeout=180, env=env)
            assert result.returncode == 0, (result.stderr, result.stdout)
            proof = json.loads(result.stdout.splitlines()[-1])
            assert (proof.pop("columns") > 0) == (mode == "1")
            proofs.append(proof)
    assert proofs[:2] == proofs[2:]


def _main(path, action):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    column_body.SMALLEST = 1  # this small career has no long texts
    if action == "without-module":  # another computer, where the module was never built
        column_body.native_columns = lambda: None
    with closing(L5Store(path, run_id="run")) as store:
        with closing(L5Runtime.open(store, "run", "branch")) as rt:
            opening = rt.head_id
            if action == "play":
                _execute(rt, "step-0")
                rt.save("first")
                _execute(rt, "step-1")
                rt.save("second")
            roots = [rt.head_root]
            if action == "play":
                rt.restore(opening, "back")
                roots.append(rt.head_root)
        audit = replay_audit(store, "run", "branch", from_anchor=False)
        columns = sum(row[0][:4] == MAGIC for row in store.db.execute("SELECT body FROM l5_blobs"))
    print(json.dumps({"roots": roots, "audit": audit, "columns": columns}))


@compiled
def test_compaction_tool_keeps_every_value(career, tmp_path, monkeypatch):
    from tools import compact_gen2_history as tool

    monkeypatch.delenv(column_body.FLAG, raising=False)
    monkeypatch.setattr(tool, "COLUMN_SMALLEST", 1)
    monkeypatch.setattr(column_body, "SMALLEST", 1)
    packed = tmp_path / "packed.sqlite"
    _copy(career, packed)

    def content(path):
        with closing(sqlite3.connect(path)) as con:
            return ({digest: _authenticated_bytes(digest, body)
                     for digest, body in con.execute("SELECT digest, body FROM l5_blobs")},
                    [con.execute(f"SELECT * FROM {name} ORDER BY 1, 2").fetchall()
                     for name in ("l5_meta", "l5_revisions", "l5_branches", "l5_index")])

    before = content(packed)
    first = tool.compact(packed, threads=2, vacuum=True, columns=True)
    assert first["replaced"] > 0 and first["bytes_after"] < first["bytes_before"]
    assert content(packed) == before == content(career)
    assert tool.compact(packed, columns=True)["replaced"] == 0
    monkeypatch.setattr(tool, "native_columns", lambda: None)
    with pytest.raises(SystemExit, match="compiled module"):
        tool.compact(packed, columns=True)


if __name__ == "__main__":
    _main(*sys.argv[1:])
