"""A real cold Saved v2 lineage walk reuses exact-text layouts and overlaps digests.

Real SQLite and the genuinely produced Saved v2 global-slot Run; nothing in the
validation is mocked. Observers count canonical verifications and compare the
candidate with the same read when the walk's layout memo and the background
digests are disabled. Tampering edits stored node bytes directly in SQLite.
"""

import hashlib
import json

import pytest

from beta_engine.api.deps import build_runtime
from beta_engine.infrastructure.db import canonical_text, exact_text_digest
from beta_engine.infrastructure.db import saved_v2_store as st
from tests.api.test_saved_v2_bounded_cold_lineage import _damage_node, cold, lineage, read

pytestmark = pytest.mark.smoke


def dump(value):
    return json.dumps(value.model_dump(mode="json") if hasattr(value, "model_dump") else value,
                      sort_keys=True, default=str)


class Counted:
    def __init__(self, monkeypatch):
        self.calls = 0
        original = canonical_text.verify_canonical_text

        def counted(text, reference=None):
            self.calls += 1
            return original(text, reference)

        monkeypatch.setattr(canonical_text, "verify_canonical_text", counted)


def reference_read(tmp_path, source, monkeypatch, name):
    """The same cold read without layout reuse and with ordinary hashing."""
    from contextlib import nullcontext

    def direct(text):
        if type(text) is not str:
            raise TypeError("str required")
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        return lambda: digest

    with monkeypatch.context() as patch:
        patch.setattr(canonical_text, "exact_text_layout_scope", nullcontext)
        patch.setattr(exact_text_digest, "sha256_in_background", direct)
        patch.setattr(canonical_text, "PROOFS", canonical_text.CanonicalTextProofs())
        counted = Counted(patch)
        _path, repository = cold(tmp_path, source, name)
        return dump(read(repository)), counted.calls


def test_cold_walk_equals_the_unshared_read_and_verifies_fewer_texts(tmp_path, prepared_slots_v2, monkeypatch):
    expected, unshared_calls = reference_read(tmp_path, prepared_slots_v2, monkeypatch, "reference.db")
    monkeypatch.setattr(canonical_text, "PROOFS", canonical_text.CanonicalTextProofs())
    counted = Counted(monkeypatch)
    threads = []
    original = exact_text_digest.sha256_in_background

    def observed(text):
        threads.append(len(text))
        return original(text)

    monkeypatch.setattr(exact_text_digest, "sha256_in_background", observed)
    path, repository = cold(tmp_path, prepared_slots_v2, "candidate.db")
    rows = lineage(path)
    assert dump(read(repository)) == expected
    # Every historical revision's text was hashed in the background once in
    # the first pass; HEAD is not, it is validated last by the ordinary path.
    assert len(threads) >= len(rows) - 1 >= 11
    assert counted.calls < unshared_calls, (counted.calls, unshared_calls)
    # A warm read in the same process is identical; a restart is identical.
    assert dump(read(repository)) == expected
    st.TEXT_DIGESTS.clear()
    assert dump(read(build_runtime(database_url=f"sqlite:///{path}").repository)) == expected
    assert lineage(path) == rows


@pytest.mark.parametrize("which", ["oldest", "middle", "newest_ancestor"])
@pytest.mark.parametrize("when", ["cold", "after_successful_read"])
def test_damaged_ancestor_still_fails_closed_with_layout_reuse(tmp_path, prepared_slots_v2, which, when):
    rows = lineage(prepared_slots_v2)
    target = {"oldest": rows[1], "middle": rows[len(rows) // 2], "newest_ancestor": rows[-2]}[which]
    path, repository = cold(tmp_path, prepared_slots_v2, f"damaged-{which}-{when}.db")
    if when == "after_successful_read":
        read(repository)
    _damage_node(path, target[2])
    with pytest.raises((ValueError, KeyError, TypeError)):
        read(repository)
    st.TEXT_DIGESTS.clear()
    with pytest.raises((ValueError, KeyError, TypeError)):
        read(build_runtime(database_url=f"sqlite:///{path}").repository)


def test_background_digest_failure_fails_the_read_closed(tmp_path, prepared_slots_v2, monkeypatch):
    def failing(text):
        def result():
            raise RuntimeError("digest worker failed")
        return result

    monkeypatch.setattr(exact_text_digest, "sha256_in_background", failing)
    path, repository = cold(tmp_path, prepared_slots_v2, "failing-digest.db")
    with pytest.raises(RuntimeError, match="digest worker failed"):
        read(repository)
    monkeypatch.undo()
    # Nothing was cached from the failed walk: the next read equals a fresh one.
    st.TEXT_DIGESTS.clear()
    expected = dump(read(build_runtime(database_url=f"sqlite:///{path}").repository))
    assert dump(read(repository)) == expected


def test_fully_proven_walk_skips_only_the_unread_checkpoint_value_hashes(tmp_path, prepared_slots_v2, monkeypatch):
    from contextlib import contextmanager

    from beta_engine.infrastructure.db import calendar_native_competition as competition

    # Reference: the same cold read collecting the optional value hashes.
    with monkeypatch.context() as patch:
        @contextmanager
        def collect():
            yield

        patch.setattr(competition, "checkpoint_value_hashes_unneeded", collect)
        _path, collecting = cold(tmp_path, prepared_slots_v2, "collecting.db")
        expected = dump(read(collecting))

    entered, replays = [], []
    scope = competition.checkpoint_value_hashes_unneeded
    replay = competition._verify_competition_payload

    @contextmanager
    def observed_scope():
        with scope():
            entered.append(True)
            yield

    def observed_replay(*args, **kwargs):
        replays.append(competition._checkpoint_value_hashes_unneeded.get())
        return replay(*args, **kwargs)

    monkeypatch.setattr(competition, "checkpoint_value_hashes_unneeded", observed_scope)
    monkeypatch.setattr(competition, "_verify_competition_payload", observed_replay)
    path, repository = cold(tmp_path, prepared_slots_v2, "skipping.db")
    assert dump(read(repository)) == expected
    assert entered and replays and replays[0] is True
    # Outside the cold walk nothing is skipped.
    assert competition._checkpoint_value_hashes_unneeded.get() is False
    st.TEXT_DIGESTS.clear()
    assert dump(read(build_runtime(database_url=f"sqlite:///{path}").repository)) == expected


def test_a_noncanonical_ancestor_keeps_collecting_the_value_hashes(tmp_path, prepared_slots_v2, monkeypatch):
    from beta_engine.infrastructure.db import calendar_native_competition as competition

    original = canonical_text.CanonicalTextProofs.prove
    refused = {}

    def prove(self, text, *, scope, **kwargs):
        # Report the oldest proven historical text as non-canonical (as a
        # legacy spelling would be); every gate then takes its ordinary path.
        if not refused and len(text) > 64 * 1024:
            refused["text"] = len(text)
        if refused.get("text") == len(text):
            return None
        return original(self, text, scope=scope, **kwargs)

    entered = []
    scope = competition.checkpoint_value_hashes_unneeded

    def observed_scope():
        entered.append(True)
        return scope()

    monkeypatch.setattr(canonical_text.CanonicalTextProofs, "prove", prove)
    monkeypatch.setattr(competition, "checkpoint_value_hashes_unneeded", observed_scope)
    _path, repository = cold(tmp_path, prepared_slots_v2, "legacy.db")
    read(repository)
    assert refused and entered == []
