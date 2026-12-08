"""Exact-text layout reuse inside one cold lineage walk; pure component tests.

A remembered layout may be reused only for the same scope, the same length,
the same SHA-256 of the actual characters and the same SHA-256 of the actual
reference characters, and only inside ``exact_text_layout_scope``. It must give
exactly the proof a fresh verification gives, and never turn a changed,
non-canonical or foreign text into a pass.
"""

import hashlib

import pytest

from beta_engine.domain.run_revisions import canonical_json
from beta_engine.infrastructure.db import canonical_text, exact_text_digest
from beta_engine.infrastructure.db.canonical_text import (
    CanonicalTextProofs,
    bind_exact_text_sha256,
    exact_text_layout_scope,
    span,
    span_canonical_hash,
    verify_canonical_text,
)
from beta_engine.infrastructure.db.exact_text_digest import sha256_in_background

pytestmark = pytest.mark.pr_critical


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).digest()


def doc(events, *, note="n"):
    return canonical_json({
        "content": {
            "calendar_player_sporting_checkpoint": {
                "fingerprint": "f" * 64,
                "state": {"events": [{"week": i, "body": "r" * 20000, "n": [i, i * 1.5]}
                                     for i in range(events)], "schema_version": "v"},
            },
            "small": {"note": note},
        },
        "run": {"run_id": "run"},
    })


PATHS = [("content",), ("content", "calendar_player_sporting_checkpoint", "state"),
         ("content", "small"), ("run",)]


def same_proof(left, right):
    assert left.text == right.text
    for path in PATHS:
        assert span(left, path) == span(right, path)
        assert span_canonical_hash(left, path) == span_canonical_hash(right, path)


@pytest.fixture
def counted(monkeypatch):
    # Real lineage texts exceed the bounded process cache: only the operation
    # scope (identity) and the walk's layout memo can avoid a verification.
    monkeypatch.setattr(canonical_text, "MAX_REFERENCE_CHARACTERS", 32)
    calls = []
    original = canonical_text.verify_canonical_text
    monkeypatch.setattr(canonical_text, "verify_canonical_text",
                        lambda text, reference=None: calls.append(text) or original(text, reference))
    return calls


def copy(text):
    duplicate = "".join(list(text))
    assert duplicate == text and duplicate is not text
    return duplicate


def walk_twice(proofs, texts):
    """Pass 1 proves and binds digests oldest first; pass 2 proves equal copies."""
    first = []
    for text in texts:
        proof = proofs.prove(text, scope="run")
        bind_exact_text_sha256(proof, sha(text), scope="run")
        first.append(proof)
    second = []
    for text in texts:
        duplicate = copy(text)
        second.append(proofs.prove(duplicate, scope="run", _text_sha256=sha(duplicate)))
    return first, second


def test_second_pass_reuses_the_layout_and_equals_fresh_verification(counted):
    texts = [doc(n) for n in range(1, 5)]
    proofs = CanonicalTextProofs()
    with canonical_text.operation_proof_scope(), exact_text_layout_scope():
        first, second = walk_twice(proofs, texts)
        # The second pass starts against the newest reference (the last text
        # of the first pass), a key never seen; that one text is verified,
        # every later one matches the first pass's (text, reference) pair.
        assert len(counted) == len(texts) + 1
        for text, proof in zip(texts, second):
            assert proof is not None and proof.sha256 == sha(text)
            same_proof(proof, verify_canonical_text(text))
    for text in texts:
        same_proof(verify_canonical_text(text), first[texts.index(text)])


def test_without_the_scope_every_text_is_verified(counted):
    texts = [doc(n) for n in range(1, 4)]
    proofs = CanonicalTextProofs()
    with canonical_text.operation_proof_scope():
        _first, second = walk_twice(proofs, texts)
    assert all(proof is not None for proof in second)
    assert len(counted) == 2 * len(texts)


def test_changed_characters_are_verified_and_rejected_when_not_canonical(counted):
    texts = [doc(n) for n in range(1, 4)]
    proofs = CanonicalTextProofs()
    with canonical_text.operation_proof_scope(), exact_text_layout_scope():
        walk_twice(proofs, texts)
        before = len(counted)
        # Same length, different characters: a different digest, verified.
        flipped = texts[-1].replace('"note":"n"', '"note":"m"')
        assert len(flipped) == len(texts[-1])
        proof = proofs.prove(flipped, scope="run", _text_sha256=sha(flipped))
        assert proof is not None and proof.text == flipped and len(counted) == before + 1
        same_proof(proof, verify_canonical_text(flipped))
        # Non-canonical spellings are rejected exactly as without the memo.
        for changed in (texts[-1].replace(":", ": ", 1), texts[-1] + " ",
                        texts[-1].replace('"week":1}', '"week":01}')):
            assert proofs.prove(changed, scope="run", _text_sha256=sha(changed)) is None
            assert proofs.prove(changed, scope="run", _text_sha256=sha(changed),
                                _known_layout_only=True) is None
        # Another scope never reuses a layout of this one.
        other = copy(texts[0])
        counted.clear()
        assert proofs.prove(other, scope="other", _text_sha256=sha(other)) is not None
        assert len(counted) == 1


def test_a_different_reference_is_a_different_key(counted):
    texts = [doc(n) for n in range(1, 4)]
    proofs = CanonicalTextProofs()
    with canonical_text.operation_proof_scope(), exact_text_layout_scope():
        walk_twice(proofs, texts)
        # A new newest reference for the scope (different characters).
        newest = doc(9, note="other")
        bind_exact_text_sha256(proofs.prove(newest, scope="run"), sha(newest), scope="run")
        counted.clear()
        duplicate = copy(texts[1])
        proof = proofs.prove(duplicate, scope="run", _text_sha256=sha(duplicate))
        assert proof is not None and len(counted) == 1
        same_proof(proof, verify_canonical_text(texts[1]))


def test_reference_without_a_bound_digest_is_never_keyed(counted):
    texts = [doc(n) for n in range(1, 3)]
    proofs = CanonicalTextProofs()
    with canonical_text.operation_proof_scope(), exact_text_layout_scope():
        for text in texts:
            proofs.prove(text, scope="run")  # no digest bound to any proof
        counted.clear()
        duplicate = copy(texts[1])
        assert proofs.prove(duplicate, scope="run", _text_sha256=sha(duplicate),
                            _known_layout_only=True) is None
        assert counted == []
        assert proofs.prove(duplicate, scope="run", _text_sha256=sha(duplicate)) is not None
        assert len(counted) == 1


@pytest.mark.parametrize("digest", [None, b"", b"x" * 31, "a" * 64, bytearray(32)])
def test_malformed_digests_never_key_a_layout(counted, digest):
    text = doc(2)
    proofs = CanonicalTextProofs()
    with canonical_text.operation_proof_scope(), exact_text_layout_scope():
        proof = proofs.prove(text, scope="run")
        bind_exact_text_sha256(proof, digest, scope="run")
        assert proof.sha256 is None
        counted.clear()
        duplicate = copy(text)
        assert proofs.prove(duplicate, scope="run", _text_sha256=digest, _known_layout_only=True) in (
            None, proofs.lookup(duplicate))
        assert proofs.prove(duplicate, scope="run", _text_sha256=sha(duplicate),
                            _known_layout_only=True) is None


def test_collected_reference_is_not_remembered():
    proofs = CanonicalTextProofs()
    parent = doc(2)
    with exact_text_layout_scope():
        parent_proof = verify_canonical_text(parent)
        bind_exact_text_sha256(parent_proof, sha(parent), scope="run")
        child = doc(3)
        child_proof = verify_canonical_text(child, parent_proof)
        del parent_proof
        import gc
        gc.collect()
        assert child_proof.reference() is None
        bind_exact_text_sha256(child_proof, sha(child), scope="run")
        assert child_proof.sha256 == sha(child)
        assert canonical_text._exact_text_layouts.get() == {
            ("run", len(parent), sha(parent), None): canonical_text._exact_text_layouts.get()[
                ("run", len(parent), sha(parent), None)]}
    assert canonical_text._exact_text_layouts.get() is None
    assert proofs.prove(child, scope="run", _text_sha256=sha(child), _known_layout_only=True) is None


def test_nested_scopes_share_the_outermost_memo_and_end_with_it():
    with exact_text_layout_scope():
        outer = canonical_text._exact_text_layouts.get()
        with exact_text_layout_scope():
            assert canonical_text._exact_text_layouts.get() is outer
        assert canonical_text._exact_text_layouts.get() is outer
    assert canonical_text._exact_text_layouts.get() is None


@pytest.mark.parametrize("chunk", [1, 2, 3, 7, 4096])
@pytest.mark.parametrize("text", ["", "a", "plain ascii " * 1000, "é日本🎾x" * 777, "🎾" * 5])
def test_background_digest_equals_hashlib_at_every_chunk_boundary(monkeypatch, chunk, text):
    monkeypatch.setattr(exact_text_digest, "_BACKGROUND_CHUNK_CHARACTERS", chunk)
    assert sha256_in_background(text)() == sha(text)


def test_background_digest_raises_what_the_direct_encoding_raises(monkeypatch):
    monkeypatch.setattr(exact_text_digest, "_BACKGROUND_CHUNK_CHARACTERS", 3)
    text = "ok" * 10 + "\ud800" + "tail"
    with pytest.raises(UnicodeEncodeError):
        text.encode("utf-8")
    with pytest.raises(UnicodeEncodeError):
        sha256_in_background(text)()
    with pytest.raises(TypeError):
        sha256_in_background(b"bytes")


def test_remembered_physical_digest_requires_a_32_byte_digest_of_a_str():
    cache = {}
    for text, digest in (("a", b"x" * 31), (b"a", sha("a")), ("a", "0" * 64)):
        exact_text_digest.remember_physical_text_sha256(
            cache, run_id="run", revision_id="r", column="payload_json", text=text, digest=digest)
    assert cache == {}
    exact_text_digest.remember_physical_text_sha256(
        cache, run_id="run", revision_id="r", column="payload_json", text="a", digest=sha("a"))
    assert cache[exact_text_digest.DIGESTS][("run", "r", "payload_json")] == ("a", sha("a"))


# --- Range digests computed while the first pass proves (content frame, spans)


def ranges_of(text, jobs, escape_checked=(), chunk=None, monkeypatch=None):
    if chunk is not None:
        monkeypatch.setattr(exact_text_digest, "_BACKGROUND_CHUNK_CHARACTERS", chunk)
    hasher = exact_text_digest.BackgroundTextDigests(text)
    assert hasher.digest() == sha(text)
    hasher.start_ranges(jobs, escape_checked=escape_checked)
    return hasher.ranges()


@pytest.mark.parametrize("chunk", [1, 2, 5, 64, 1 << 20])
def test_range_digests_equal_hashlib_of_the_framed_slice(monkeypatch, chunk):
    text = doc(3)
    data = text.encode("ascii")
    jobs = [("whole", b"{\"a\":", 0, len(text), b"}"), ("empty", b"", 7, 7, b""),
            ("mid", b"", 13, 4099, b""), ("tail", b"p", len(text) - 9, len(text), b"s")]
    got = ranges_of(text, jobs, chunk=chunk, monkeypatch=monkeypatch)
    for key, prefix, start, end, suffix in jobs:
        assert got[key] == hashlib.sha256(prefix + data[start:end] + suffix).hexdigest()


@pytest.mark.parametrize("chunk", [1, 2, 3, 4, 1 << 20])
def test_escape_checked_ranges_decide_exactly_like_span_digest(monkeypatch, chunk):
    monkeypatch.setattr(canonical_text, "LAYOUT_THRESHOLD", 1)
    proof = verify_canonical_text(canonical_json({
        "a": {"x": "plain" * 50}, "b": {"y": "Müller"}, "c": {"z": "x\\u"}, "d": [1, 2]}))
    assert proof is not None
    paths = [("a",), ("b",), ("c",), ("d",)]
    jobs = canonical_text.span_digest_jobs(proof, paths)
    assert [path for path, _, _ in jobs] == paths
    got = ranges_of(proof.text, [(path, b"", start, end, b"") for path, start, end in jobs],
                    escape_checked=paths, chunk=chunk, monkeypatch=monkeypatch)
    for path, start, end in jobs:
        node = canonical_text._layout_at(proof.layout, path)
        assert got[path] == canonical_text._span_digest(proof, node), path
    assert got[("b",)] is None and got[("a",)] is not None
    # "\\u" spelled by an escaped backslash before u is also conservatively None.
    assert got[("c",)] is None


def test_non_ascii_text_keeps_only_whole_text_ranges():
    text = '{"a":"é"}'  # not canonical (ensure_ascii), but a valid str to hash
    got = ranges_of(text, [("whole", b"<", 0, len(text), b">"), ("part", b"", 0, 3, b"")])
    assert got == {"whole": hashlib.sha256(b"<" + text.encode("utf-8") + b">").hexdigest()}


def test_invalid_range_jobs_are_refused_and_errors_reach_the_caller():
    hasher = exact_text_digest.BackgroundTextDigests("abc")
    with pytest.raises(ValueError):
        hasher.start_ranges([("k", b"", 2, 9, b"")])
    with pytest.raises(ValueError):
        hasher.start_ranges([("k", "str-prefix", 0, 1, b"")])
    hasher.start_ranges([("k", b"", 0, 3, b"")])
    with pytest.raises(RuntimeError):
        hasher.start_ranges([("k", b"", 0, 3, b"")])
    assert hasher.ranges() == {"k": hashlib.sha256(b"abc").hexdigest()}
    assert hasher._chunks is None  # nothing retained once taken


def test_remembered_span_and_framed_digests_apply_only_to_the_same_bound_characters():
    texts = [doc(n) for n in range(1, 4)]
    path = ("content", "calendar_player_sporting_checkpoint", "state")
    with canonical_text.operation_proof_scope(), exact_text_layout_scope():
        proof = verify_canonical_text(texts[1])
        node = canonical_text._layout_at(proof.layout, path)
        expected = canonical_text._span_digest(proof, node)
        canonical_text.remember_exact_text_span_digests(sha(texts[1]), len(texts[1]), {path: expected})
        canonical_text.remember_framed_text_digest(sha(texts[1]), len(texts[1]), b"{", b"}", "f" * 64)
        fresh = verify_canonical_text(copy(texts[1]))
        assert canonical_text.framed_text_digest(fresh, b"{", b"}") is None  # no bound digest
        bind_exact_text_sha256(fresh, sha(texts[1]), scope="run")
        assert fresh.span_hashes == {path: expected}
        assert span_canonical_hash(fresh, path) == expected
        assert canonical_text.framed_text_digest(fresh, b"{", b"}") == "f" * 64
        assert canonical_text.framed_text_digest(fresh, b"{", b"},") is None
        other = verify_canonical_text(texts[2])
        bind_exact_text_sha256(other, sha(texts[2]), scope="run")
        assert other.span_hashes == {}
        assert canonical_text.framed_text_digest(other, b"{", b"}") is None
    outside = verify_canonical_text(texts[1])
    bind_exact_text_sha256(outside, sha(texts[1]), scope="run")
    assert outside.span_hashes == {} and canonical_text.framed_text_digest(outside, b"{", b"}") is None


def test_content_hash_frame_reproduces_the_canonical_envelope_encoding():
    from beta_engine.domain.run_revisions import saved_revision_hash_envelope
    from beta_engine.infrastructure.db.repositories import _saved_revision_content_hash_frame

    payload = {"content": {"x": [1, 2.5, "é"]}, "run": {"run_id": "run"}}
    for parent in (None, "parent"):
        metadata = dict(revision_id="r", run_id="run", branch_id="b", sequence=3,
                        parent_revision_id=parent, kind="tour_save", payload_schema_version="v9")
        summary = {"note": "ü", "n": 1}
        prefix, suffix = _saved_revision_content_hash_frame(change_summary=summary, **metadata)
        envelope = saved_revision_hash_envelope(payload=payload, change_summary=summary, **metadata)
        assert prefix + canonical_json(payload).encode("utf-8") + suffix == canonical_json(envelope).encode("utf-8")
