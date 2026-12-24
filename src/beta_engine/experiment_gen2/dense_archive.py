"""Opt-in: store large texts denser. No text, digest, root or header changes.

zlib only finds a repetition within the last 32 KiB. A sporting week holds four
complete player lists and a match slot repeats long parts at a far greater
distance, so xz with a larger window stores the same text in much less space.
The digest of a blob is over its text, not over the stored body, and every
reader already accepts both bodies (see ``compact_cold`` in ``l5store.py``).
Where ``SQUASH_GEN2_COLUMN_BODIES`` is on as well, a text that ``column_body.py``
can lay out is stored that way and not packed here.

``SQUASH_GEN2_DENSE_ARCHIVE=1`` does two things while a career is played:

* A sporting week is written as fast xz at once. That is quicker than zlib here.
* Any other large text is saved with zlib as before. A thread then packs it
  again. Right after a later Save has been committed, the finished bodies replace
  the stored ones in a small transaction of their own, so they can never make a
  Save fail. The packing uses another core. With ``WAITING`` texts or ``HELD``
  bytes in line further texts just keep their zlib body.

A packed body is only offered after it was unpacked again and gave exactly the
original text. A stopped process, a failed packing or a failed replacement leaves
the valid zlib body. ``tools/compact_gen2_history.py`` packs whatever is left.
"""

import hashlib
import lzma
import os
import queue
import sqlite3
import threading

from beta_engine.experiment_gen2.ledger import G2ConflictError

FLAG = "SQUASH_GEN2_DENSE_ARCHIVE"
SMALLEST = 1 << 16
WAITING = 4
HELD = 1 << 27  # bytes of text; a longer single text is still taken when nothing else waits
_CHUNK = 1 << 20
WEEK = b'{"advance":{'
_WINDOW = 1 << 24
_FAST = [{"id": lzma.FILTER_LZMA2, "preset": 0, "dict_size": _WINDOW}]
# Nearly the size of preset 6 for match slots in less than half of its time.
_DENSE = [{"id": lzma.FILTER_LZMA2, "preset": 4, "dict_size": _WINDOW, "lc": 4, "lp": 0, "pb": 0,
           "mode": lzma.MODE_NORMAL, "mf": lzma.MF_HC4, "nice_len": 64, "depth": 8}]


class _Stopped(Exception):
    pass


def _pack(raw, filters, stopped=None):
    # The digest of the text authenticates a body, so xz needs no checksum of its own.
    packer = lzma.LZMACompressor(format=lzma.FORMAT_XZ, check=lzma.CHECK_NONE, filters=filters)
    parts, view = [], memoryview(raw)
    for start in range(0, len(raw), _CHUNK):
        if stopped is not None and stopped.is_set():
            raise _Stopped
        parts.append(packer.compress(view[start:start + _CHUNK]))
    parts.append(packer.flush())
    return b"".join(parts)


def dense_body(raw, digest, stopped=None):
    """The dense body of ``raw``, or None if it does not give back exactly this text."""
    body = _pack(raw, _DENSE, stopped)
    if hashlib.sha256(lzma.decompress(body, format=lzma.FORMAT_XZ)).hexdigest() != digest:
        return None
    return body


def week_body(raw):
    return _pack(raw, _FAST) if raw.startswith(WEEK) else None


class DenseArchive:
    """Packs texts of one open store on a thread of its own. Only the owner thread writes."""

    def __init__(self):
        self._todo, self._done = queue.Queue(WAITING), queue.SimpleQueue()
        self._thread, self._stopped = None, threading.Event()
        self._held, self._lock = 0, threading.Lock()
        self.skipped = self.replaced = self.failed = 0

    def _started(self):
        if self._thread is None and not self._stopped.is_set():
            thread = threading.Thread(target=self._work, daemon=True, name="g2-dense-archive")
            try:
                thread.start()
            except RuntimeError:  # no more threads: this store goes on with zlib alone
                self._stopped.set()
            else:
                self._thread = thread
        return self._thread is not None

    def offer(self, digest, raw, size):
        if len(raw) < SMALLEST:
            return
        with self._lock:
            fits = not self._held or self._held + len(raw) <= HELD
            if fits:
                self._held += len(raw)
        if fits and self._started():
            try:
                self._todo.put_nowait((digest, raw, size))
                return
            except queue.Full:
                pass
        if fits:
            self._release(raw)
        self.skipped += 1

    def _release(self, raw):
        with self._lock:
            self._held -= len(raw)

    def _work(self):
        while (item := self._todo.get()) is not None:
            digest, raw, size = item
            try:
                body = dense_body(raw, digest, self._stopped)
            except Exception:  # the stored zlib body stays valid
                body = None
            if body is None:
                self.failed += 1
            elif len(body) < size:
                self._done.put((body, digest))
            self._release(raw)
            item = raw = body = None

    def replace(self, store):
        """Store finished bodies after a committed Save. A failure here only loses the saving."""
        if self._done.empty():
            return
        db, count = store.db, 0
        bodies = []
        while not self._done.empty():
            bodies.append(self._done.get_nowait())
        try:
            db.execute("BEGIN IMMEDIATE")
            store.assert_same_file()
            for body, digest in bodies:
                count += db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body, digest)).rowcount
            db.execute("COMMIT")
            self.replaced += count
        except (sqlite3.Error, G2ConflictError):
            self.failed += len(bodies)
        finally:
            if db.in_transaction:
                db.execute("ROLLBACK")

    def close(self):
        """End the thread. The text in work is given up and what waits is dropped."""
        self._stopped.set()
        if self._thread is None:
            return
        while True:
            try:
                self._release(self._todo.get_nowait()[1])
            except queue.Empty:
                break
        self._todo.put(None)
        self._thread.join()
        self._thread = None


def dense_archive():
    return DenseArchive() if os.environ.get(FLAG) == "1" else None
