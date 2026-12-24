"""Opt-in: store large texts denser. No text, digest, root or header changes.

zlib only finds a repetition within the last 32 KiB. A sporting week holds four
complete player lists and a match slot repeats long parts at a far greater
distance, so xz with a larger window stores the same text in much less space.
The digest of a blob is over its text, not over the stored body, and every
reader already accepts both bodies (see ``compact_cold`` in ``l5store.py``).

``SQUASH_GEN2_DENSE_ARCHIVE=1`` does two things while a career is played:

* A sporting week is written as fast xz at once. That is quicker than zlib here.
* Any other large text is saved with zlib as before. A thread then packs it
  again, and a later Save replaces the stored body inside its own transaction.
  The packing uses another core. It never delays a Save: with ``WAITING``
  texts in line further ones just keep their zlib body.

A packed body is only offered after it was unpacked again and gave exactly the
original text. A stopped process, a failed packing or a rolled back Save leaves
the valid zlib body. ``tools/compact_gen2_history.py`` packs whatever is left.
"""

import hashlib
import lzma
import os
import queue
import threading

FLAG = "SQUASH_GEN2_DENSE_ARCHIVE"
SMALLEST = 1 << 16
WAITING = 4
WEEK = b'{"advance":{'
_WINDOW = 1 << 24
_FAST = [{"id": lzma.FILTER_LZMA2, "preset": 0, "dict_size": _WINDOW}]
# Nearly the size of preset 6 for match slots in less than half of its time.
_DENSE = [{"id": lzma.FILTER_LZMA2, "preset": 4, "dict_size": _WINDOW, "lc": 4, "lp": 0, "pb": 0,
           "mode": lzma.MODE_NORMAL, "mf": lzma.MF_HC4, "nice_len": 64, "depth": 8}]


def _pack(raw, filters):
    # The digest of the text authenticates a body, so xz needs no checksum of its own.
    return lzma.compress(raw, format=lzma.FORMAT_XZ, check=lzma.CHECK_NONE, filters=filters)


def dense_body(raw, digest):
    """The dense body of ``raw``, or None if it does not give back exactly this text."""
    body = _pack(raw, _DENSE)
    if hashlib.sha256(lzma.decompress(body, format=lzma.FORMAT_XZ)).hexdigest() != digest:
        return None
    return body


def week_body(raw):
    return _pack(raw, _FAST) if raw.startswith(WEEK) else None


class DenseArchive:
    """Packs texts of one open store on a thread of its own. Only the owner thread writes."""

    def __init__(self):
        self._todo, self._done = queue.Queue(WAITING), queue.SimpleQueue()
        self._thread = None
        self.skipped = self.replaced = self.failed = 0

    def offer(self, digest, raw, size):
        if len(raw) < SMALLEST:
            return
        if self._thread is None:
            self._thread = threading.Thread(target=self._work, daemon=True, name="g2-dense-archive")
            self._thread.start()
        try:
            self._todo.put_nowait((digest, raw, size))
        except queue.Full:
            self.skipped += 1

    def _work(self):
        while (item := self._todo.get()) is not None:
            digest, raw, size = item
            try:
                body = dense_body(raw, digest)
            except Exception:  # the stored zlib body stays valid
                body = None
            if body is None:
                self.failed += 1
            elif len(body) < size:
                self._done.put((body, digest))
            item = raw = body = None

    def replace(self, db):
        """Store finished bodies in the caller's transaction. A rollback only loses the saving."""
        while True:
            try:
                body, digest = self._done.get_nowait()
            except queue.Empty:
                return
            self.replaced += db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body, digest)).rowcount

    def close(self):
        """Let the thread end by itself after the text in work; what waits is dropped."""
        if self._thread is None:
            return
        while True:
            try:
                self._todo.get_nowait()
            except queue.Empty:
                break
        self._todo.put(None)
        self._thread.join()
        self._thread = None


def dense_archive():
    return DenseArchive() if os.environ.get(FLAG) == "1" else None
