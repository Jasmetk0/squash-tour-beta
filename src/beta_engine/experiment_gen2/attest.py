"""EXPERIMENT Gen II-L3 (K-17, UNAPPROVED proposal): keyed attestation of a verified HEAD.

Cold open of a Saved HEAD runs the production semantic fold
(``verify_competition_payload``), which re-derives every historical match. Its
cost grows with the history (K-5/K-7). This module lets a runtime skip that
fold for a HEAD that a holder of a local secret key has already verified (full
fold at open) or produced itself (a Save of steps computed from a verified
HEAD).

What it proves, and what it does not:

* The MAC is HMAC-SHA256 under a key stored OUTSIDE the ledger file
  (``G2_ATTEST_KEY`` names the key file). Whoever can rewrite the store but
  cannot read the key cannot produce a valid attestation for any other root.
* The root it binds is not trusted from the row: the lineage loader re-hashes
  every byte of the HEAD (fresh reader) and recomputes the root first. The
  attestation only replaces the sporting re-derivation, never the byte check.
* Anyone who can read the key (the same OS user, a copied key file) CAN forge
  attestations. That is the trust-model change the owner must decide on; with
  no key configured nothing changes (full fold at every open).
* A missing, foreign or wrong attestation is not an error: the runtime falls
  back to the complete production fold.

Phase 7 (format v2) binds each attestation to WHAT verified it:

* ``validator_manifest()``: SHA-256 over the source of every ``beta_engine``
  module (rules, MatchEngine, validators, this runtime) plus the Python and
  pydantic versions. Any code or dependency change makes every earlier
  attestation unusable: the next open re-verifies (one complete fold), which
  is the migration path. Nothing is ever migrated or re-signed in place.
* ``verifier``: which re-derivation produced it (``production-fold`` or a
  Gen II-L4 ``l4-stream`` / ``l4-full`` fold); recorded and reported.
* Rows of format v1 (table ``g2_attest``) are ignored.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os

ATTEST_FORMAT = "g2.attest.v2"
TABLE = """CREATE TABLE IF NOT EXISTS g2_attest2 (
    run_id TEXT NOT NULL, pointer_id TEXT NOT NULL, revision_id TEXT NOT NULL,
    root TEXT NOT NULL, manifest TEXT NOT NULL, verifier TEXT NOT NULL, mac TEXT NOT NULL,
    PRIMARY KEY (run_id, pointer_id, revision_id))"""
_MANIFEST = []


def validator_manifest():
    """Code + runtime identity of everything that decides validity (cached per process)."""
    if not _MANIFEST:
        import platform
        from pathlib import Path

        import pydantic
        import pydantic_core

        package = Path(__file__).resolve().parents[1]
        digest = hashlib.sha256()
        for path in sorted(package.rglob("*.py")):
            digest.update(str(path.relative_to(package)).encode() + b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
        digest.update(json.dumps([platform.python_implementation(), platform.python_version(),
                                  pydantic.VERSION, pydantic_core.__version__]).encode())
        _MANIFEST.append(os.environ.get("G2_ATTEST_MANIFEST_OVERRIDE") or digest.hexdigest())
    return _MANIFEST[0]


def attest_key():
    """The local secret key, or None when attestation is not configured."""
    path = os.environ.get("G2_ATTEST_KEY")
    if not path:
        return None
    with open(path, "rb") as handle:
        key = handle.read()
    if len(key) < 32:
        raise ValueError("G2_ATTEST_KEY must name a file of at least 32 random bytes")
    return key


def _mac(key, run_id, pointer_id, branch_id, revision_id, root, manifest, verifier):
    message = json.dumps([ATTEST_FORMAT, run_id, pointer_id, branch_id, revision_id, root, manifest, verifier],
                         separators=(",", ":")).encode()
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def attested_by(db, key, *, run_id, pointer_id, branch_id, revision_id, root):
    """The verifier label of a valid attestation for this exact HEAD and code, else None."""
    if key is None:
        return None
    db.execute(TABLE)
    row = db.execute("SELECT root, manifest, verifier, mac FROM g2_attest2 "
                     "WHERE run_id=? AND pointer_id=? AND revision_id=?",
                     (run_id, pointer_id, revision_id)).fetchone()
    if row is None or row[0] != root or row[1] != validator_manifest():
        return None
    expected = _mac(key, run_id, pointer_id, branch_id, revision_id, root, row[1], row[2])
    return row[2] if hmac.compare_digest(row[3], expected) else None


def is_attested(db, key, **identity):
    return attested_by(db, key, **identity) is not None


def write_attestation(db, key, *, run_id, pointer_id, branch_id, revision_id, root, verifier="production-fold"):
    """Caller holds the write transaction (or autocommit for a standalone write)."""
    db.execute(TABLE)
    manifest = validator_manifest()
    db.execute("INSERT OR REPLACE INTO g2_attest2 VALUES (?,?,?,?,?,?,?)",
               (run_id, pointer_id, revision_id, root, manifest, verifier,
                _mac(key, run_id, pointer_id, branch_id, revision_id, root, manifest, verifier)))
