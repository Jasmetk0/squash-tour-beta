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
from beta_engine.infrastructure.db import canonical_span_resume, canonical_text, canonical_text_layout, exact_text_digest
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



# --- Resumed SHA-256 of large spans whose prefix is byte-identical


def history_text(events, *, body="r", tail="t", root="root"):
    return canonical_json({"content": {"checkpoint": {"state": {
        "competition_root": root * 40,
        "events": [{"week": i, "body": body * 50} for i in range(events)],
        "schema_version": tail}}}, "run": {"run_id": "run"}})


STATE = ("content", "checkpoint", "state")


def plain(proof, path):
    node = canonical_text._layout_at(proof.layout, path)
    return canonical_text._span_digest(proof, node)


@pytest.fixture
def small_steps(monkeypatch):
    monkeypatch.setattr(canonical_text_layout, "LAYOUT_THRESHOLD", 1)
    monkeypatch.setattr(canonical_span_resume, "RESUMABLE_SPAN_CHARACTERS", 64)
    monkeypatch.setattr(canonical_span_resume, "_SPAN_STATE_STEP", 97)
    hashed = []
    original = canonical_text.hashlib.sha256

    class Counting:
        def __init__(self, data=b""):
            self._state = original(data)
            hashed.append(len(data))

        def update(self, data):
            hashed.append(len(data))
            self._state.update(data)

        def copy(self):
            clone = Counting.__new__(Counting)
            clone._state = self._state.copy()
            return clone

        def hexdigest(self):
            return self._state.hexdigest()

    monkeypatch.setattr(canonical_text.hashlib, "sha256", Counting)
    yield hashed
    monkeypatch.setattr(canonical_text.hashlib, "sha256", original)


def test_appended_history_resumes_and_equals_the_plain_digest(small_steps):
    texts = [history_text(n) for n in range(3, 9)]
    with canonical_text.operation_proof_scope():
        for index, text in enumerate(texts):
            proof = verify_canonical_text(text)
            small_steps.clear()
            resumed = span_canonical_hash(proof, STATE)
            hashed_bytes = sum(small_steps)
            assert resumed == plain(proof, STATE) == hashlib.sha256(
                span(proof, STATE).encode()).hexdigest()
            if index:
                # Only the bytes after the longest shared saved state are hashed.
                assert hashed_bytes < len(span(proof, STATE)) // 2, (hashed_bytes, len(span(proof, STATE)))


@pytest.mark.parametrize("change", [
    lambda n: history_text(n, root="ROOT"),            # differs at the start
    lambda n: history_text(n, body="s"),                # differs in every event
    lambda n: history_text(n - 1),                      # shorter than the record
    lambda n: history_text(n).replace('"week":2,', '"week":7,', 1),  # one middle byte
])
def test_any_changed_prefix_byte_still_gives_the_exact_digest(small_steps, change):
    with canonical_text.operation_proof_scope():
        first = verify_canonical_text(history_text(8))
        span_canonical_hash(first, STATE)
        changed = verify_canonical_text(change(8))
        assert changed is not None
        assert span_canonical_hash(changed, STATE) == hashlib.sha256(
            span(changed, STATE).encode()).hexdigest()


@pytest.mark.parametrize("suffix", ["é", "x\\u"])
def test_escape_after_a_shared_prefix_is_still_detected(small_steps, suffix):
    with canonical_text.operation_proof_scope():
        first = verify_canonical_text(history_text(8))
        assert span_canonical_hash(first, STATE) is not None
        text = history_text(8, tail="v" + suffix)
        proof = verify_canonical_text(text)
        assert "\\u" in span(proof, STATE)
        assert span_canonical_hash(proof, STATE) is None == plain(proof, STATE) is None
        # The record was dropped: the next clean span hashes on its own.
        again = verify_canonical_text(history_text(9))
        assert span_canonical_hash(again, STATE) == plain(again, STATE)


def test_escape_split_across_the_shared_boundary_is_detected(small_steps):
    # "\\" + "x" versus "\\" + "u": the first differing byte moves across
    # every saved-state boundary, including the one right after the backslash.
    def text(pad, letter):
        return canonical_json({"content": {"checkpoint": {"state": {
            "a": "q" * pad + "\\" + letter + "x" * 400}}}})

    boundary_cases = 0
    for pad in range(0, 220):
        with canonical_text.operation_proof_scope():
            first = verify_canonical_text(text(pad, "x"))
            assert span_canonical_hash(first, STATE) is not None
            proof = verify_canonical_text(text(pad, "u"))
            node = canonical_text._layout_at(proof.layout, STATE)
            differing = proof.text.index("\\u") + 1 - node.start
            boundary_cases += differing % canonical_span_resume._SPAN_STATE_STEP == 0
            assert span_canonical_hash(proof, STATE) is None
            assert plain(proof, STATE) is None
    assert boundary_cases >= 2


def test_no_states_outside_an_operation_or_across_paths(small_steps):
    first, second = verify_canonical_text(history_text(8)), verify_canonical_text(history_text(9))
    span_canonical_hash(first, STATE)
    small_steps.clear()
    assert span_canonical_hash(second, STATE) == plain(second, STATE)
    assert sum(small_steps) >= len(span(second, STATE))  # hashed in full
    with canonical_text.operation_proof_scope():
        span_canonical_hash(verify_canonical_text(history_text(8)), ("content", "checkpoint"))
        proof = verify_canonical_text(history_text(9))
        small_steps.clear()
        assert span_canonical_hash(proof, STATE) == plain(proof, STATE)
        assert sum(small_steps) >= len(span(proof, STATE))
    assert canonical_text._operation_proofs.get() is None


@pytest.mark.parametrize("chunk", [1, 3, 4096])
@pytest.mark.parametrize("text", ["", "a", "plain ascii " * 1000, "é日本🎾x" * 777])
def test_framed_background_digest_is_both_digests_of_the_same_characters(monkeypatch, chunk, text):
    monkeypatch.setattr(exact_text_digest, "_BACKGROUND_CHUNK_CHARACTERS", chunk)
    prefix, suffix = b'{"a":1,"payload":', b',"z":2}'
    digest, framed = sha256_in_background(text, framed=(prefix, suffix))()
    assert digest == sha(text)
    assert framed == hashlib.sha256(prefix + text.encode("utf-8") + suffix).hexdigest()


@pytest.mark.parametrize("framed", [("a", b""), (b"", "z"), [b"", b""], (b"",), (b"", b"", b"")])
def test_framed_background_digest_requires_two_byte_frames(framed):
    with pytest.raises(TypeError):
        sha256_in_background("text", framed=framed)


def test_framed_background_digest_raises_what_the_direct_encoding_raises(monkeypatch):
    monkeypatch.setattr(exact_text_digest, "_BACKGROUND_CHUNK_CHARACTERS", 3)
    with pytest.raises(UnicodeEncodeError):
        sha256_in_background("ok" * 10 + "\ud800", framed=(b"{", b"}"))()


def test_framed_digest_is_reused_only_inside_a_walk_for_the_same_text_digest_and_frame():
    text, prefix, suffix = "payload", b"{", b"}"
    value = hashlib.sha256(prefix + text.encode() + suffix).hexdigest()
    # Outside a walk nothing is remembered or found.
    assert exact_text_digest.remember_framed_sha256(sha(text), len(text), prefix, suffix, value) is False
    assert exact_text_digest.known_framed_sha256(sha(text), len(text), prefix, suffix) is None
    with exact_text_digest.framed_digest_scope():
        assert exact_text_digest.remember_framed_sha256(sha(text), len(text), prefix, suffix, value)
        assert exact_text_digest.known_framed_sha256(sha(text), len(text), prefix, suffix) == value
        # A different text, length or frame byte misses.
        assert exact_text_digest.known_framed_sha256(sha("payloaD"), len(text), prefix, suffix) is None
        assert exact_text_digest.known_framed_sha256(sha(text), len(text) + 1, prefix, suffix) is None
        assert exact_text_digest.known_framed_sha256(sha(text), len(text), b"{ ", suffix) is None
        assert exact_text_digest.known_framed_sha256(sha(text), len(text), prefix, b" }") is None
        # No digest, a hex string or a short digest never forms a key.
        assert exact_text_digest.known_framed_sha256(None, len(text), prefix, suffix) is None
        assert exact_text_digest.known_framed_sha256(sha(text).hex(), len(text), prefix, suffix) is None
        assert exact_text_digest.remember_framed_sha256(sha(text)[:31], len(text), prefix, suffix, value) is False
        # The first recorded value for a key is kept.
        assert exact_text_digest.remember_framed_sha256(sha(text), len(text), prefix, suffix, "0" * 64) is False
        assert exact_text_digest.known_framed_sha256(sha(text), len(text), prefix, suffix) == value
        with exact_text_digest.framed_digest_scope():  # nested: the same walk memo
            assert exact_text_digest.known_framed_sha256(sha(text), len(text), prefix, suffix) == value
    assert exact_text_digest.known_framed_sha256(sha(text), len(text), prefix, suffix) is None


def test_framed_digest_memo_is_bounded_in_entries_and_frame_bytes(monkeypatch):
    monkeypatch.setattr(exact_text_digest, "MAX_FRAMED_DIGESTS", 3)
    monkeypatch.setattr(exact_text_digest, "MAX_FRAMED_DIGEST_FRAME_BYTES", 10)
    with exact_text_digest.framed_digest_scope():
        stored = [exact_text_digest.remember_framed_sha256(sha(str(i)), 1, b"{", b"}", "h")
                  for i in range(5)]
        assert stored == [True, True, True, False, False]
        memo = exact_text_digest._framed_digests.get()
        assert len(memo["entries"]) == 3 and memo["frame_bytes"] == 6
    with exact_text_digest.framed_digest_scope():
        assert exact_text_digest.remember_framed_sha256(sha("a"), 1, b"x" * 6, b"y" * 5, "h") is False
        assert exact_text_digest.remember_framed_sha256(sha("a"), 1, b"x" * 5, b"y" * 5, "h") is True
        assert exact_text_digest._framed_digests.get()["frame_bytes"] == 10
