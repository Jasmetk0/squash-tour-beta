"""Feed authenticated L5 events to a checkpoint hash without materializing whole logs."""

import codecs
import hashlib
import lzma
import zlib
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from itertools import islice

from beta_engine.experiment_gen2 import l5_blocks, l5store
from beta_engine.experiment_gen2.l5_blocks import PackedStreamError, decoded_blocks
from beta_engine.experiment_gen2.ledger import G2IntegrityError

# Short input slices limit repeated copies of zlib's unconsumed_tail.
_INPUT_BYTES = l5_blocks.CHECKPOINT_INPUT_BYTES
# At most 24 MiB per batch, one per in-flight body plus the one being hashed.
_BATCH = 96


def _blocks(digest, body):
    """Worker side. Only the private hash copy may see provisional bytes."""
    view = memoryview(body)
    is_xz = body.startswith(l5store.XZ_MAGIC)
    supplied = 0

    def parts():
        nonlocal supplied
        for i in range(0, len(body), _INPUT_BYTES):
            supplied = i + _INPUT_BYTES
            yield view[i:supplied]

    check = hashlib.sha256()
    size = 0
    try:
        for chunk in decoded_blocks(parts(), is_xz=is_xz):
            size += len(chunk)
            if size > l5store.MAX_BODY_BYTES:
                raise PackedStreamError("L5 body limit exceeded")
            check.update(chunk)
            yield chunk
    except PackedStreamError as exc:
        raise G2IntegrityError(
            f"Blob {digest[:12]} is truncated or has trailing bytes"
        ) from exc
    except (zlib.error, lzma.LZMAError) as exc:
        if size + l5_blocks.BLOCK_BYTES >= l5store.MAX_BODY_BYTES and l5_blocks.limit_before_error(
            view[:supplied], is_xz=is_xz, limit=l5store.MAX_BODY_BYTES
        ):
            raise G2IntegrityError(
                f"Blob {digest[:12]} is truncated or has trailing bytes"
            ) from exc
        raise G2IntegrityError(f"Blob {digest[:12]} does not inflate") from exc
    if check.hexdigest() != digest:
        raise G2IntegrityError(f"Blob {digest[:12]} does not match its digest")


def _batch(stream):
    return tuple(islice(stream, _BATCH))


def _ahead(pool, stream, future):
    """The next bounded batch inflates while the consumer hashes this one."""
    while True:
        try:
            batch = future.result()
        finally:
            # A failed future owns its exception, whose traceback reaches this frame.
            future = None
        if len(batch) < _BATCH:
            yield from batch
            return
        future = pool.submit(_batch, stream)
        yield from batch


def _invalid_utf8(error, consumed):
    # The decoder may prepend an incomplete character from the previous block.
    # Report the absolute byte without rebuilding an unbounded bad input.
    offset = consumed - len(error.object) + error.start
    error.add_note(f"Invalid UTF-8 at byte {offset} of the uncompressed L5 event")
    return error.with_traceback(None)


def _append(store, pending, state, count):
    """Publish a new hash only after checking the entire event."""
    digest, packed, chunks = pending
    updated = state.copy()
    if count:
        updated.update(b",")
    utf8 = None
    invalid = None
    size = 0
    for chunk in chunks:
        size += len(chunk)
        updated.update(chunk)
        if invalid is None and (utf8 is not None or not chunk.isascii()):
            if utf8 is None:
                utf8 = codecs.getincrementaldecoder("utf-8")()
            try:
                utf8.decode(chunk)
            except UnicodeDecodeError as exc:
                # The original reader checks the envelope and digest before UTF-8.
                invalid = _invalid_utf8(exc, size)
    if packed is not None:
        store._note_proof(digest, packed)
    store.counters.blobs_read += 1
    store.counters.bytes_read += size
    if utf8 is not None and invalid is None:
        try:
            utf8.decode(b"", final=True)
        except UnicodeDecodeError as exc:
            invalid = _invalid_utf8(exc, size)
    if invalid is not None:
        try:
            raise invalid
        finally:
            # Break the traceback cycle here too, even with cyclic GC disabled.
            invalid = None
    return updated


def extend(store, digests, state, count):
    """Only the calling thread touches SQLite, the running hash or read receipts."""
    if type(store) is not l5store.L5Store:
        # A proxy or alternative store owns its own authenticated read contract.
        for _, raw in store.iter_utf8_bytes(digests):
            if count:
                state.update(b",")
            state.update(raw)
            count += 1
        return state, count

    with ThreadPoolExecutor(
        max_workers=l5store.READ_AHEAD, thread_name_prefix="g2-checkpoint"
    ) as pool:
        for pending in _ordered_reads(store, digests, pool):
            state = _append(store, pending, state, count)
            count += 1
    return state, count


def _ordered_reads(store, digests, pool):
    """Offer the oldest event first, including before a later source error."""
    waiting = deque()
    try:
        for digest in digests:
            body = store._read_blob_body(digest)
            packed = l5store.packed_digest(body) if store._notes_proofs() else None
            stream = _blocks(digest, body)
            waiting.append(
                (digest, packed, _ahead(pool, stream, pool.submit(_batch, stream)))
            )
            del body
            if len(waiting) == l5store.READ_AHEAD:
                yield waiting.popleft()
    except Exception:
        yield from waiting
        raise
    yield from waiting
