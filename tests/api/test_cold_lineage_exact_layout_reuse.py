"""A real cold Saved v2 lineage walk reuses exact-text layouts and overlaps digests.

Real SQLite and the genuinely produced Saved v2 global-slot Run; nothing in the
validation is mocked. Observers count canonical verifications and compare the
candidate with the same read when the walk's layout memo and the background
digests are disabled. Tampering edits stored node bytes directly in SQLite.
"""

import hashlib
import json
import sqlite3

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

    def direct(text, framed=None):
        if type(text) is not str:
            raise TypeError("str required")
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        if framed is None:
            return lambda: digest
        framed_hex = hashlib.sha256(framed[0] + text.encode("utf-8") + framed[1]).hexdigest()
        return lambda: (digest, framed_hex)

    with monkeypatch.context() as patch:
        patch.setattr(canonical_text, "exact_text_layout_scope", nullcontext)
        patch.setattr(exact_text_digest, "framed_digest_scope", nullcontext)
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

    def observed(text, **options):
        threads.append(len(text))
        return original(text, **options)

    framed_hits = []
    known_framed = exact_text_digest.known_framed_sha256

    def observed_framed(*args):
        found = known_framed(*args)
        if found is not None:
            framed_hits.append(found)
        return found

    monkeypatch.setattr(exact_text_digest, "sha256_in_background", observed)
    monkeypatch.setattr(exact_text_digest, "known_framed_sha256", observed_framed)
    path, repository = cold(tmp_path, prepared_slots_v2, "candidate.db")
    rows = lineage(path)
    assert dump(read(repository)) == expected
    # Every historical revision's text was hashed in the background once in
    # the first pass; HEAD is not, it is validated last by the ordinary path.
    assert len(threads) >= len(rows) - 1 >= 11
    # Their content hashes came from that same pass: each validated ancestor's
    # stored content hash equals the reused frame digest.
    with sqlite3.connect(path) as connection:
        stored_hashes = {content_hash for (content_hash,) in connection.execute(
            "SELECT content_hash FROM branch_saved_revisions WHERE run_id='run'")}
    assert len(framed_hits) >= len(rows) - 2, (len(framed_hits), len(rows))
    assert set(framed_hits) <= stored_hashes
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
    def failing(text, framed=None):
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


def test_changed_ancestor_frame_cannot_reuse_hash_of_unchanged_payload(tmp_path, prepared_slots_v2):
    path, repository = cold(tmp_path, prepared_slots_v2, "changed-frame.db")
    read(repository)
    rows = lineage(path)
    ancestor = rows[-2][0]
    with sqlite3.connect(path) as connection:
        summary, stored = connection.execute(
            "SELECT change_summary_json, payload_json FROM branch_saved_revisions WHERE revision_id=?",
            (ancestor,),
        ).fetchone()
        changed = {**json.loads(summary), "changed_summary": True}
        connection.execute("UPDATE branch_saved_revisions SET change_summary_json=? WHERE revision_id=?",
                           (json.dumps(changed), ancestor))
        assert connection.execute("SELECT payload_json FROM branch_saved_revisions WHERE revision_id=?",
                                  (ancestor,)).fetchone() == (stored,)
    with pytest.raises(ValueError, match="content integrity"):
        read(repository)
