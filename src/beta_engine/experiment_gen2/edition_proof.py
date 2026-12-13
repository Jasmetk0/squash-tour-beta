"""Opt-in local proof of a fully replayed, fully projected L5 Saved head.

The key is never read from the Run. Whoever controls the separate private key
can manufacture a proof. This experiment is for one trusted local operator,
never for import, distribution, Save authorization or replay verification.
"""

from __future__ import annotations

from contextlib import closing, contextmanager, ExitStack
from dataclasses import dataclass
import hmac
import json
import os
from pathlib import Path
import stat

from beta_engine.experiment_gen2.edition_inspection import EditionInspection
from beta_engine.experiment_gen2.edition_source import binding, snapshot, stamp
from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

_DOMAIN = b"Squash Engine / Gen II / closed Edition display / v1\0"
_LIMIT = 64 * 1024 * 1024
_HMAC_SIZE = 32


def _private_bytes(path, maximum):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(path, flags), "rb") as stream:
        item = os.fstat(stream.fileno())
        if not stat.S_ISREG(item.st_mode) or item.st_nlink != 1 or item.st_uid != os.geteuid():
            raise G2IntegrityError("Expected a private owner-controlled file")
        if item.st_mode & 0o077 or item.st_size > maximum:
            raise G2IntegrityError("Unsafe mode or size for local Edition proof file")
        raw = stream.read(maximum + 1)
        if len(raw) != item.st_size:
            raise G2ConflictError("Local Edition proof changed during read")
        return raw


def _validate_location(path, database):
    # The operator chooses both paths. Run contents never supply a filename.
    parent = path.parent.resolve(strict=True)
    if parent.is_relative_to(Path(database).parent.resolve()):
        raise G2IntegrityError("Keep the Edition proof and secret outside the Run directory")
    folder = parent.stat()
    if folder.st_uid != os.geteuid() or folder.st_mode & 0o077:
        raise G2IntegrityError("Use a private directory owned by the operator")


def _encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def _project(runtime):
    blank = {"edition_evidence": {}, "contributions": {}}
    return EditionInspection().attach(runtime, blank)


def _identity(runtime):
    return (
        runtime.tour_fingerprint, runtime.cp_fp, runtime.state.week.ordinal,
        runtime.state.rankings[-1].fingerprint,
        tuple(runtime.closed[name].root for name in ("tour.editions", "tour.results", "cp.events")),
    )


def _certify(store, run, branch):
    with snapshot(store), closing(L5Runtime.open(store, run, branch, semantic=True)) as runtime:
        if store.db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise G2IntegrityError("SQLite integrity check failed")
        replay = replay_audit(store, run, branch, from_anchor=False, anchor=False)
        if replay["head"] != runtime.head_id or replay["anchor"] != "not-used":
            raise G2IntegrityError("Replay did not reach the selected Saved head from migration")
        audit_checkpoint(store, run, runtime.head_id, runtime.head_root)
        result = {"source": binding(runtime, certify=True), "audit": replay, "closed": _project(runtime)}
        runtime._check_head()
    return result


@dataclass(frozen=True)
class LocalProof:
    key: Path
    proof: Path

    def _secret(self, store):
        if os.name != "posix":
            raise G2IntegrityError("Local Edition proofs currently require POSIX file permissions")
        _validate_location(self.key, store.path)
        _validate_location(self.proof, store.path)
        secret = _private_bytes(self.key, _HMAC_SIZE)
        if len(secret) != _HMAC_SIZE:
            raise G2IntegrityError("Supply a separately generated 32-byte local secret")
        return secret

    def issue(self, store, run, branch):
        """Generate a new detached proof only after independent, complete validation."""
        secret = self._secret(store)
        result = _certify(store, run, branch)
        payload = _encode(result)
        if len(payload) > _LIMIT:
            raise G2IntegrityError("Edition display exceeds the local proof size limit")
        tag = hmac.digest(secret, _DOMAIN + payload, "sha256")
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW
        with os.fdopen(os.open(self.proof, flags, 0o600), "wb") as stream:
            stream.write(tag)
            stream.write(payload)
        return result["audit"]

    def _read(self, store):
        secret = self._secret(store)
        raw = _private_bytes(self.proof, _LIMIT + _HMAC_SIZE)
        payload = raw[_HMAC_SIZE:]
        if not hmac.compare_digest(raw[:_HMAC_SIZE], hmac.digest(secret, _DOMAIN + payload, "sha256")):
            raise G2IntegrityError("Edition proof authentication failed")
        return json.loads(payload)

    def stamps(self):
        try:
            return stamp(self.key), stamp(self.proof)
        except OSError as exc:
            raise G2ConflictError("Required local Edition proof file is unavailable") from exc

    @contextmanager
    def open(self, store, run, branch):
        """Read the proof and open this runtime inside the same SQLite snapshot."""
        with ExitStack() as stack:
            with snapshot(store) as generation:
                files = self.stamps()
                document = self._read(store)
                runtime = stack.enter_context(closing(L5Runtime.open(store, run, branch, semantic=True)))
                if binding(runtime) != document["source"] or files != self.stamps():
                    raise G2IntegrityError("Edition proof does not match the code, source or Saved head")
                runtime._check_head()
                reader = _VerifiedView(runtime, self, files, generation, document["closed"])
                del document
            yield runtime, reader


class _VerifiedView:
    """A detached byte string for one exact head. Never propagate it through Save."""

    def __init__(self, runtime, proof, files, generation, closed):
        self.runtime, self.proof, self.files = runtime, proof, files
        self.generation, self.head = generation, (runtime.head_id, runtime.head_root)
        self.directory = runtime.closed
        self.identity = _identity(runtime)
        self.payload = _encode(closed)
        self.strict = EditionInspection()

    def attach(self, runtime, view):
        if runtime is not self.runtime:
            raise G2ConflictError("Edition proof belongs to another runtime")
        if runtime.pending or runtime.closed is not self.directory or (runtime.head_id, runtime.head_root) != self.head:
            self.payload = self.directory = None
        if self.payload is None:
            return self.strict.attach(runtime, view)
        with snapshot(runtime.store) as current:
            runtime._check_head()
            if current != self.generation or self.files != self.proof.stamps():
                raise G2ConflictError("Edition proof invalidated by an external change")
            if _identity(runtime) != self.identity:
                raise G2IntegrityError("Edition proof no longer matches the loaded sporting state")
            return self._combine(view)

    def _combine(self, view):
        closed = json.loads(self.payload)
        if closed["edition_evidence"].keys() & view["edition_evidence"].keys():
            raise G2IntegrityError("Edition is present in both closed and live history")
        closed["edition_evidence"].update(view["edition_evidence"])
        for player, results in view["contributions"].items():
            closed["contributions"].setdefault(player, []).extend(results)
        return {**view, **closed}
