"""Gen II-L5: the exact production checkpoint fingerprint without the history in RAM.

``GlobalCompetitionCheckpoint.fingerprint`` is ``canonical_hash`` of the whole
checkpoint, ``{"branch_id":…,"competition_root":…,"events":[e1,…,en],"run_id":…,
"schema_version":…}``. It is not only an identity: the weekly development rolls
use it as their seed (``develop_and_recover``: ``source = checkpoint.fingerprint``)
and every slot match command id is ``canonical_hash({"slot": <it>, …})``. A
fingerprint over a different encoding (K-21 for the Tour) would therefore change
sporting results, so L5 keeps this one byte-exact (K-24).

Production already extends a remembered SHA-256 state by one appended event
(``appended_checkpoint_fingerprint``). ``hashlib`` cannot export that state, so a
cold open had to re-encode every event. Here the state after the closed events
is the raw OpenSSL ``SHA256_CTX`` (C speed), stored in the closed-history summary:

* warm step: the state is extended by window events only (memoised per object);
* closing: the state after the last closed event becomes the new base;
* cold open: the base is read, never re-hashed (a stored fact like the other
  K-23 summary facts; the K-20 audit re-derives it from the closed segments).

The raw context is platform specific (OpenSSL ABI, endianness); its identity
string is checked and a foreign one is refused rather than guessed.
"""

from __future__ import annotations

import base64
import ctypes
import ctypes.util
import json
from pathlib import Path
import sys

CTX_BYTES = 112  # sizeof(SHA256_CTX): h[8], Nl, Nh, data[16], num, md_len (all 32-bit)
STATE_KIND = f"openssl.sha256_ctx.v1.{sys.byteorder}"

_lib = None


def _crypto_path():
    if sys.platform != "win32":
        return ctypes.util.find_library("crypto")
    # Standard 64-bit CPython installers ship the OpenSSL 3 runtime with
    # their own DLLs. Never resolve a bare DLL from the Run or current folder.
    # The portable application carries the same library in its own runtime folder.
    bundled = getattr(sys, "_MEIPASS", None) if getattr(sys, "frozen", False) else None
    folder = Path(bundled).resolve() if bundled else Path(sys.base_prefix).resolve() / "DLLs"
    library = folder / "libcrypto-3.dll"
    if library.is_file() and library.resolve().parent == folder:
        return str(library)
    return None


def _crypto():
    global _lib
    if _lib is None:
        name = _crypto_path()
        if not name:
            raise RuntimeError("Gen II-L5 K-24 needs libcrypto for an exportable SHA-256 state")
        lib = ctypes.CDLL(name)
        lib.SHA256_Init.argtypes = [ctypes.c_void_p]
        lib.SHA256_Update.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
        lib.SHA256_Final.argtypes = [ctypes.c_char_p, ctypes.c_void_p]
        _lib = lib
    return _lib


class Sha256State:
    """A SHA-256 running state whose bytes can be saved and resumed."""

    __slots__ = ("ctx",)

    def __init__(self, raw: bytes | None = None):
        if raw is None:
            self.ctx = ctypes.create_string_buffer(CTX_BYTES)
            _crypto().SHA256_Init(self.ctx)
        else:
            if len(raw) != CTX_BYTES:
                raise ValueError("SHA-256 state has a foreign size")
            self.ctx = ctypes.create_string_buffer(raw, CTX_BYTES)

    def update(self, data: bytes) -> Sha256State:
        _crypto().SHA256_Update(self.ctx, data, len(data))
        return self

    def copy(self) -> Sha256State:
        return Sha256State(self.ctx.raw)

    def hexdigest(self) -> str:
        work = ctypes.create_string_buffer(self.ctx.raw, CTX_BYTES)
        out = ctypes.create_string_buffer(32)
        _crypto().SHA256_Final(out, work)
        return out.raw.hex()

    def raw(self) -> bytes:
        return self.ctx.raw


def canonical_bytes(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def checkpoint_prefix(cp) -> bytes:
    """Canonical bytes of the checkpoint before its first event (production field order)."""
    body = cp.model_dump(mode="json", exclude={"events"})
    if set(body) != {"schema_version", "run_id", "branch_id", "competition_root"}:
        raise ValueError("Checkpoint shape is not the appendable production shape")
    before = [canonical_bytes(k) + b":" + canonical_bytes(body[k]) for k in sorted(body) if k < "events"]
    return b"{" + b",".join(before) + (b"," if before else b"") + b'"events":['


def checkpoint_suffix(cp) -> bytes:
    return (b"]," + canonical_bytes("run_id") + b":" + canonical_bytes(cp.run_id) + b","
            + canonical_bytes("schema_version") + b":" + canonical_bytes(cp.schema_version) + b"}")


def utf8(text: str | bytes) -> bytes:
    """A native slot already has immutable UTF-8 bytes."""
    return text if type(text) is bytes else text.encode()


class CheckpointHash:
    """Production checkpoint fingerprint = closed-prefix state + window events."""

    def __init__(self, base: Sha256State, closed: int, text_of):
        self.base, self.closed, self.text_of = base, closed, text_of
        self.chain: list = []  # [(event, state after it)] for the current window prefix

    @classmethod
    def start(cls, cp, text_of):
        return cls(Sha256State().update(checkpoint_prefix(cp)), 0, text_of)

    def keep(self, events):
        """Forget the states behind the leading objects that ``events`` shares."""
        chain = self.chain
        keep = 0
        while keep < len(chain) and keep < len(events) and chain[keep][0] is events[keep]:
            keep += 1
        del chain[keep:]
        return keep

    def extend(self, events, *, encode=None):
        """Continue the state over ``events``; unchanged leading objects are kept."""
        chain = self.chain
        keep = self.keep(events)
        state = chain[-1][1] if chain else self.base
        for event in events[keep:]:
            separator = b"," if self.closed + len(chain) else b""
            data = utf8(self.text_of(event)) if encode is None else encode(event)
            state = state.copy().update(separator).update(data)
            chain.append((event, state))
        return state

    def fingerprint(self, cp, *, encode=None) -> str:
        return self.extend(cp.events, encode=encode).copy().update(checkpoint_suffix(cp)).hexdigest()

    def close(self, events, count):
        """The first ``count`` window events became closed history."""
        if not count:
            return
        state = self.extend(events[:count])
        self.base, self.closed = state, self.closed + count
        self.chain = []

    def to_json(self):
        return {"kind": STATE_KIND, "closed": self.closed,
                "state": base64.b64encode(self.base.raw()).decode()}

    @classmethod
    def from_json(cls, data, text_of):
        if data.get("kind") != STATE_KIND:
            raise ValueError("Checkpoint hash state has a foreign encoding")
        raw = base64.b64decode(data["state"], validate=True)
        if len(raw) != CTX_BYTES:
            raise ValueError("SHA-256 state has a foreign size")
        # Only the standard, byte-aligned SHA256_CTX shape may reach OpenSSL.
        partial = int.from_bytes(raw[104:108], sys.byteorder)
        size = int.from_bytes(raw[108:112], sys.byteorder)
        bits = int.from_bytes(raw[32:36], sys.byteorder)
        if size != 32 or bits % 8 or partial != (bits // 8) % 64:
            raise ValueError("Invalid checkpoint SHA-256 state")
        return cls(Sha256State(raw), int(data["closed"]), text_of)
