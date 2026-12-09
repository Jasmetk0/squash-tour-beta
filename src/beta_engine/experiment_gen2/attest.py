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
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os

ATTEST_FORMAT = "g2.attest.v1"
TABLE = """CREATE TABLE IF NOT EXISTS g2_attest (
    run_id TEXT NOT NULL, pointer_id TEXT NOT NULL, revision_id TEXT NOT NULL,
    root TEXT NOT NULL, mac TEXT NOT NULL,
    PRIMARY KEY (run_id, pointer_id, revision_id))"""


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


def _mac(key, run_id, pointer_id, branch_id, revision_id, root):
    message = json.dumps([ATTEST_FORMAT, run_id, pointer_id, branch_id, revision_id, root],
                         separators=(",", ":")).encode()
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def is_attested(db, key, *, run_id, pointer_id, branch_id, revision_id, root):
    if key is None:
        return False
    db.execute(TABLE)
    row = db.execute("SELECT root, mac FROM g2_attest WHERE run_id=? AND pointer_id=? AND revision_id=?",
                     (run_id, pointer_id, revision_id)).fetchone()
    if row is None or row[0] != root:
        return False
    return hmac.compare_digest(row[1], _mac(key, run_id, pointer_id, branch_id, revision_id, root))


def write_attestation(db, key, *, run_id, pointer_id, branch_id, revision_id, root):
    """Caller holds the write transaction (or autocommit for a standalone write)."""
    db.execute(TABLE)
    db.execute("INSERT OR REPLACE INTO g2_attest VALUES (?,?,?,?,?)",
               (run_id, pointer_id, revision_id, root,
                _mac(key, run_id, pointer_id, branch_id, revision_id, root)))
